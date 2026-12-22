$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
if (!$env:ANDROID_HOME) {$env:ANDROID_HOME='F:\1Time_Management\.tools\android-sdk'}
$env:JAVA_HOME='F:\1Time_Management\.tools\dayflow-jdk17\jdk-17.0.21.1+2'
$env:ANDROID_USER_HOME="$PWD\..\build\android"
$env:ANDROID_AVD_HOME="$PWD\..\build\android\avd"
$env:Path="$env:JAVA_HOME\bin;$env:ANDROID_HOME\build-tools\36.0.0;$env:ANDROID_HOME\platform-tools;$env:ANDROID_HOME\emulator;$env:PATH"
$jar="$env:ANDROID_HOME\platforms\android-36\android.jar"
