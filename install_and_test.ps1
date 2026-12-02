# 手机连上（USB 调试或 adb connect 无线）后，一键装包 + 推模型 + 启动 + 抓日志
param(
    [string]$Model = 'D:\android-dev\downloads\ggml-base.bin'
)

$ErrorActionPreference = 'Stop'
$adir = "$env:USERPROFILE\platform-tools\adb.exe"
$apk  = 'D:\android-dev\projects\tingjian\app\build\outputs\apk\debug\app-debug.apk'

& $adir devices
$devices = (& $adir devices) -split "`n" | Where-Object { $_ -match "`tdevice" }
if (-not $devices) { throw "没有检测到设备：先开 USB 调试，或 adb connect 手机IP:5555" }

Write-Host "[1/4] 安装 APK …"
& $adir install -r $apk

Write-Host "[2/4] 推模型（141MB，稍等）…"
& $adir shell mkdir -p /sdcard/Android/data/com.wjk.tingjian/files/models
& $adir push $Model /sdcard/Android/data/com.wjk.tingjian/files/models/ggml-base.bin

Write-Host "[3/4] 启动 App …"
& $adir shell am start -n com.wjk.tingjian/.MainActivity

Write-Host "[4/4] 抓 15 秒日志（含模型加载与转写耗时）…"
$job = Start-Job -ScriptBlock { param($a) & $a logcat -s TingJianJNI:V AndroidRuntime:E } -ArgumentList $adir
Start-Sleep -Seconds 15
Stop-Job $job; Receive-Job $job; Remove-Job $job
