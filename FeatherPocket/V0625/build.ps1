. "$PSScriptRoot\env.ps1"
function Invoke-BuildStep { $c=$args[0]; $rest=@($args[1..($args.Count-1)]); & $c @rest; if($LASTEXITCODE){throw "$c failed"} }
if(!(Test-Path ../build/ort123/classes.jar)){
 if(!(Test-Path ../build/ort123.aar)){Invoke-BuildStep curl.exe -fL https://repo.maven.apache.org/maven2/com/microsoft/onnxruntime/onnxruntime-android/1.23.2/onnxruntime-android-1.23.2.aar -o ../build/ort123.aar}
 if((Get-FileHash ../build/ort123.aar).Hash -ne '82048D1F462218ADAE4BA76477089AB0BA76093D84F733540066DB1A8BA6B827'){throw 'ORT digest mismatch'}
 [System.IO.Compression.ZipFile]::ExtractToDirectory("$PWD\build\ort123.aar","$PWD\build\ort123")
}
if(!(Test-Path assets/lama256.onnx)){throw "Build assets/lama256.onnx using tools/lama.py"}
New-Item -Type Directory -Force build/classes,build/dex | Out-Null
Invoke-BuildStep javac -encoding UTF-8 -source 8 -target 8 -classpath "$jar;../build/ort123/classes.jar;../build/sherpa/classes.jar;../build/kotlin.jar" -d build/classes src/Host.java src/Motion.java src/LipGuide.java src/Render.java src/Main.java src/Speech.java src/Bilingual.java src/VoiceAudio.java src/Product.java src/Studio.java src/FineCut.java src/Writer.java src/Vision.java src/Captions.java src/DeepSeek.java src/Offer.java src/Styles.java src/VisualAI.java src/Focus.java src/Repair.java src/Lama.java src/BrushView.java src/Contours.java src/Instances.java src/Shop.java src/BoxView.java
Invoke-BuildStep jar.exe cf build/app.jar -C build/classes .
Invoke-BuildStep d8.bat --release --min-api 29 --lib $jar --output build/dex build/app.jar ../build/ort123/classes.jar ../build/sherpa/classes.jar ../build/kotlin.jar
if($env:POCKET_PRELINKED -ne "625"){
Invoke-BuildStep aapt2 compile --dir res -o build/res.zip
Invoke-BuildStep aapt2 link -I $jar --manifest AndroidManifest.xml -A assets -0 onnx -o build/base.apk build/res.zip
}else{Copy-Item build/resources.apk build/base.apk -Force}
Invoke-BuildStep ..\..\.offline\venv\Scripts\python.exe tools/pack.py
Invoke-BuildStep zipalign.exe -f -P 16 4 build/base.apk build/aligned.apk
if(!(Test-Path ../build/test.p12)){
 Invoke-BuildStep keytool -genkeypair -alias pocket -keyalg RSA -keysize 2048 -keystore ../build/test.p12 -storepass android -validity 10000 -dname CN=PocketTest
}
Invoke-BuildStep apksigner.bat sign --ks ../build/test.p12 --ks-pass pass:android --out build/DaihuoJingling-0.6.25.apk build/aligned.apk
Invoke-BuildStep apksigner.bat verify --verbose build/DaihuoJingling-0.6.25.apk
Invoke-BuildStep aapt.exe dump permissions build/DaihuoJingling-0.6.25.apk




# Keep ASCII paths for native Android SDK tools on Windows.
Copy-Item -LiteralPath build/DaihuoJingling-0.6.25.apk -Destination '带货精灵-0.6.25.apk' -Force
Copy-Item -LiteralPath build/DaihuoJingling-0.6.25.apk.idsig -Destination '带货精灵-0.6.25.apk.idsig' -Force



