# 一键打包：在本机直接出 debug APK
param(
    [switch]$Release
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$env:JAVA_HOME   = 'D:\android-dev\jdk\jdk-17.0.2'
$env:ANDROID_HOME = 'D:\android-dev\sdk'
$env:ANDROID_SDK_ROOT = 'D:\android-dev\sdk'
$env:Path = "$env:JAVA_HOME\bin;D:\android-dev\sdk\platform-tools;$env:Path"

$gradle = 'D:\android-dev\tools\gradle-8.2\bin\gradle.bat'
if (-not (Test-Path $gradle)) { throw "找不到 Gradle：$gradle" }

if (-not (Test-Path "$root\local.properties")) {
    "sdk.dir=D:/android-dev/sdk" | Set-Content "$root\local.properties" -Encoding ASCII
}

if (-not (Test-Path "$root\app\src\main\cpp\whisper.cpp\CMakeLists.txt")) {
    Write-Host "[!] 未检测到 whisper.cpp，本次会编出 stub 版（能装不能真识别）" -ForegroundColor Yellow
}

$task = if ($Release) { ':app:assembleRelease' } else { ':app:assembleDebug' }
& $gradle -p $root $task --no-daemon --console=plain

$apk = if ($Release) {
    "$root\app\build\outputs\apk\release\app-release-unsigned.apk"
} else {
    "$root\app\build\outputs\apk\debug\app-debug.apk"
}

if (Test-Path $apk) {
    $size = [math]::Round((Get-Item $apk).Length / 1MB, 1)
    Write-Host "[√] APK: $apk ($size MB)" -ForegroundColor Green
} else {
    throw "编译失败，未找到 APK"
}
