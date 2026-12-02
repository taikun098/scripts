# 拉取 whisper.cpp 到 app/src/main/cpp/whisper.cpp（走本机代理 7897）
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$target = "$root\app\src\main\cpp\whisper.cpp"

if (Test-Path "$target\CMakeLists.txt") {
    Write-Host "[i] whisper.cpp 已存在：$target"
    return
}

if (Test-Path $target) { Remove-Item $target -Recurse -Force }

git -c http.proxy=http://127.0.0.1:7897 clone --depth 1 https://github.com/ggerganov/whisper.cpp $target

Write-Host "[√] 完成。模型放这里：" -ForegroundColor Green
Write-Host "    adb push ggml-base.bin /sdcard/Android/data/com.wjk.tingjian/files/models/"
Write-Host "    或者装好 App 后点「导入模型」选择 ggml-*.bin"
