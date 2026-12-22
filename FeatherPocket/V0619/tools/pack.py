import zipfile,pathlib
with zipfile.ZipFile("build/base.apk","a",zipfile.ZIP_DEFLATED,compresslevel=3) as apk:
 apk.write("build/dex/classes.dex","classes.dex")
 for abi in ("arm64-v8a","x86_64"):
  for so in pathlib.Path("../build/ort123/jni",abi).glob("*.so"):
   apk.write(so,"lib/"+abi+"/"+so.name)
  apk.write("../build/sherpa/jni/"+abi+"/libsherpa-onnx-jni.so","lib/"+abi+"/libsherpa-onnx-jni.so")

