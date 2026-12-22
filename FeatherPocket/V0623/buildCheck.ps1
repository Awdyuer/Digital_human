. "$PSScriptRoot/env.ps1"
javac -encoding UTF-8 -source 8 -target 8 -classpath "$jar;build/app.jar" -d check/classes check/Check623.java
if($LASTEXITCODE){throw 'compile'}
jar.exe cf check/check.jar -C check/classes .
d8.bat --release --min-api 29 --lib $jar --classpath build/app.jar --output check/dex check/check.jar
aapt2 link -A check/assets -I $jar --manifest check/AndroidManifest.xml -o check/check.apk
jar.exe uf check/check.apk -C check/dex classes.dex
apksigner.bat sign --ks ../build/test.p12 --ks-pass pass:android --out check/tests.apk check/check.apk



