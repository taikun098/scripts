"""听见 App 音频链路离线自测（镜像 C++/Kotlin 里的同一套算法）

覆盖：
1. 16k 下两段双二次滤波器的稳定性与频响（人声带通是否合理）
2. 自动增益 + 动态压缩：小声输入能不能被抬到目标电平且不削波
3. VAD：静音/噪声应被拒，正常说话应放行
4. 幻觉过滤：重复串、括号注释、环境音词
运行：py -3 test_audio_pipeline.py
"""
import math
import random
import sys

SR = 16000


def biquad(x, b, a):
    z1 = z2 = 0.0
    out = []
    for v in x:
        y = b[0] * v + z1
        z1 = b[1] * v - a[1] * y + z2
        z2 = b[2] * v - a[2] * y
        out.append(y)
    return out


def human_band(x):
    x = biquad(x, [0.9699, -1.9398, 0.9699], [1.0, -1.9389, 0.9407])   # HP 110Hz
    x = biquad(x, [0.2703, 0.5405, 0.2703], [1.0, -0.0920, 0.1731])    # LP 3800Hz
    return x


def freq_response(b, a, f):
    # H(e^jw) = (b0 + b1 z^-1 + b2 z^-2) / (1 + a1 z^-1 + a2 z^-2)
    w = 2 * math.pi * f / SR
    z = complex(math.cos(-w), math.sin(-w))
    num = b[0] + b[1] * z + b[2] * z * z
    den = 1 + a[1] * z + a[2] * z * z
    return abs(num / den)


def rms(x):
    return math.sqrt(sum(v * v for v in x) / max(1, len(x)))


def analyze(x):
    frame = SR // 50
    fr = [rms(x[i:i + frame]) for i in range(0, len(x) - frame + 1, frame)]
    if not fr:
        return 0.0, 0.0, 0.0, 0.0
    peak = max(abs(v) for v in x)
    noise = sorted(fr)[int(len(fr) * 0.2)]
    th = max(noise * 3.0, 0.004)
    speech = sum(1 for v in fr if v > th)
    return speech / len(fr), speech * frame / SR, peak, rms(x)


def apply_gain(x, vad_rms, peak):
    if vad_rms < 0.0015 or peak <= 0:
        return x, 1.0
    target = 0.12
    gain = min(target / vad_rms, 30.0)
    gain = min(gain, 0.97 / peak)
    gain = max(gain, 1.0)
    if gain < 1.05:
        return x, 1.0
    return [max(-1.0, min(1.0, v * gain)) for v in x], gain


def compressor(x):
    hop = SR // 50
    target, env, gain, prev = 0.10, 0.0, 1.0, 1.0
    out = list(x)
    for i in range(0, len(out) - hop + 1, hop):
        fr = rms(out[i:i + hop])
        env = env + (fr - env) * (0.30 if fr > env else 0.10)
        if env < 1e-4:
            prev = gain
            continue
        want = (target / env) ** 0.55
        clamped = max(0.5, min(6.0, want))
        gain = gain + (clamped - gain) * 0.25
        for k in range(hop):
            g = prev + (gain - prev) * (k / hop)
            out[i + k] = max(-1.0, min(1.0, out[i + k] * g))
        prev = gain
    return out


DROPS = [":", "：", "、", ".", "。", ",", "，", ";", "；", "!", "！", "?", "？", '"', "'", "-", "—", " ", "\t"]


def repetition(t):
    core = ""
    i = 0
    while i < len(t):
        for d in DROPS:
            if t.startswith(d, i):
                i += len(d)
                break
        else:
            core += t[i]
            i += 1
    if not core:
        return True
    run = maxrun = 1
    for i in range(1, len(core)):
        if core[i] == core[i - 1]:
            run += 1
            maxrun = max(maxrun, run)
        else:
            run = 1
    if maxrun >= 5:
        return True
    for unit in range(1, 9):
        if unit * 4 > len(core):
            break
        if all(core[i] == core[i % unit] for i in range(unit, len(core))) and len(core) // unit >= 4:
            return True
    if len(core) >= 6 and len(set(core)) / len(core) < 0.25:
        return True
    return False


JUNK = ["字幕", "音樂", "音乐", "拍攝", "拍摄", "掌聲", "掌声", "笑聲", "笑声",
        "Applause", "Music", "BLANK_AUDIO", "字幕由", "译者", "請不吝點贊"]


def junk_segment(raw):
    t = "".join(raw.split())
    if not t:
        return True
    if len(t) >= 2 and ((t[0] == "(" and t[-1] == ")") or (t.startswith("（") and t.endswith("）"))):
        return True
    if any(k in t for k in JUNK):
        return True
    return repetition(t)


def synth_speech(seconds, level):
    """粗糙的类语音信号：110Hz 基频 + 谐波 + 包络起伏"""
    n = int(seconds * SR)
    out = []
    for i in range(n):
        t = i / SR
        env = 0.55 + 0.45 * math.sin(2 * math.pi * 1.7 * t)
        s = (math.sin(2 * math.pi * 110 * t) * 0.6 +
             math.sin(2 * math.pi * 220 * t) * 0.3 +
             math.sin(2 * math.pi * 660 * t) * 0.15 +
             random.uniform(-0.05, 0.05))
        out.append(s * env * level)
    return out


def noise(seconds, level):
    return [random.uniform(-level, level) for _ in range(int(seconds * SR))]


def main():
    ok = True

    # 1) 滤波器：通带内保留、低频和高频衰减、系数稳定
    hp, lp = [0.9699, -1.9398, 0.9699], [1.0, -1.9389, 0.9407]
    b, a = [0.2703, 0.5405, 0.2703], [1.0, -0.0920, 0.1731]
    g_50 = freq_response(hp, lp, 50) * freq_response(b, a, 50)
    g_300 = freq_response(hp, lp, 300) * freq_response(b, a, 300)
    g_1000 = freq_response(hp, lp, 1000) * freq_response(b, a, 1000)
    g_6000 = freq_response(hp, lp, 6000) * freq_response(b, a, 6000)
    print(f"[滤波] 50Hz={g_50:.3f} 300Hz={g_300:.3f} 1kHz={g_1000:.3f} 6kHz={g_6000:.3f}")
    if not (g_50 < 0.25 and g_300 > 0.8 and g_1000 > 0.9 and g_6000 < 0.3):
        ok = False
        print("  ✗ 频响不符合人声带通预期")

    # 2) 小声输入（RMS≈0.01）经过滤波+增益+压缩
    sig = synth_speech(4.0, 0.02)
    sig = human_band(sig)
    ratio, secs, peak, r = analyze(sig)
    print(f"[VAD原声] 占比={ratio:.2f} 语音={secs:.2f}s 峰值={peak:.3f} RMS={r:.4f}")
    if not (secs >= 0.35 and ratio >= 0.10):
        ok = False
        print("  ✗ 正常音量的人声被 VAD 误杀")

    g_sig, gain = apply_gain(sig, r, peak)
    c_sig = compressor(g_sig)
    print(f"[增益] {gain:.1f}x  RMS {r:.3f} -> {rms(g_sig):.3f} -> 压缩后 {rms(c_sig):.3f} 峰值 {max(abs(v) for v in c_sig):.3f}")
    if not (0.05 < rms(c_sig) < 0.35):
        ok = False
        print("  ✗ 压缩后电平不在合理区间")
    if max(abs(v) for v in c_sig) > 1.0:
        ok = False
        print("  ✗ 出现削波")

    # 3) 静音/纯噪声应被拒
    for label, s in [("纯静音", [0.0] * SR * 3), ("底噪", noise(3, 0.002)), ("空调噪", noise(3, 0.01))]:
        s = human_band(s)
        ratio, secs, peak, r = analyze(s)
        rejected = secs < 0.35 or ratio < 0.10 or r < 0.0012
        print(f"[VAD/{label}] 占比={ratio:.2f} 语音={secs:.2f}s RMS={r:.4f} -> {'拒绝' if rejected else '放行'}")
        if label == "纯静音" and not rejected:
            ok = False
            print("  ✗ 静音被放行，会导致乱编字")

    # 4) 幻觉过滤
    cases = [("词:词:词:词:词", True), ("啊啊啊啊啊", True), ("(音乐)", True),
             ("字幕由某某提供", True), ("今天天气不错，我们去公园散步吧。", False),
             ("你吃饭了吗？", False), ("好", False)]
    for text, expect_junk in cases:
        got = junk_segment(text)
        flag = "通过" if got == expect_junk else "不符预期"
        print(f"[过滤] {text!r} -> junk={got} ({flag})")
        if got != expect_junk:
            ok = False

    print("\n结果：", "全部通过" if ok else "存在失败项")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())


