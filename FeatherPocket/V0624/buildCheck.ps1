param([switch]$Old)
. "$PSScriptRoot/env.ps1"
$app=if($Old){'../V0623/build/app.jar'}else{'build/app.jar'}
$manifest=if($Old){'check/old.xml'}else{'check/AndroidManifest.xml'}
javac -encoding UTF-8 -source 8 -target 8 -classpath "$jar;$app" -d check/classes check/Check624.java
if($LASTEXITCODE){throw 'compile'}
jar.exe cf check/check.jar -C check/classes .
d8.bat --release --min-api 29 --lib $jar --classpath $app --output check/dex check/check.jar
aapt2 link -A check/assets -I $jar --manifest $manifest -o check/check.apk
jar.exe uf check/check.apk -C check/dex classes.dex
apksigner.bat sign --ks ../build/test.p12 --ks-pass pass:android --out check/tests.apk check/check.apk



