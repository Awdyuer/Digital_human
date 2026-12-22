. "$PSScriptRoot/../env.ps1"
javac -encoding UTF-8 -source 8 -target 8 -classpath "$jar;build/app.jar" -d build/testclasses tests/Probe.java
jar.exe cf build/probe.jar -C build/testclasses .
d8.bat --release --min-api 29 --lib $jar --classpath build/app.jar --output build/testdex build/probe.jar
aapt2 link -A tests/assets -I $jar --manifest tests/AndroidManifest.xml -o build/test.apk
jar.exe uf build/test.apk -C build/testdex classes.dex
apksigner.bat sign --ks build/test.p12 --ks-pass pass:android --out build/tests.apk build/test.apk
adb -s emulator-5554 install -r build/tests.apk
adb -s emulator-5554 shell am instrument -w cn.feather.test/cn.feather.pocket.Probe
adb -s emulator-5554 shell am instrument -w -e crop true cn.feather.test/cn.feather.pocket.Probe

