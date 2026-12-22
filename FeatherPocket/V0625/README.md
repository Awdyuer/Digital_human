# 带货精灵 V0.6.25 · 中英双语配音

在文字配音中分别选择中文和美式英语女声。中文沿用高音俏皮、清亮讲解。英文默认 Maple，可换 Sol。纯英文句子使用英文音色，中文句子中可以插入英文单词。换行、句号、问号或感叹号分隔句子。语言判断不翻译原稿，也不会克隆主播音色。独立安装包 cn.feather.pocket.lab625，覆盖旧版语音缓存时使用新资源目录。

语音、口型、字幕和视频合成均可离线运行，云端写稿仍需要联网。英文词汇由 Kokoro 词典与补充词条处理。词典外的英文按字母拼读，复杂数字、品牌或缩略语请先试听。支持 1 至 30 秒，默认语速 1.2 倍，商品视频保留 25、30、50 帧。

## 实现

tools/voices.py 从本机 Kokoro 多语言包生成精简资源。音色序号沿用 https://github.com/k2-fsa/sherpa-onnx/blob/master/scripts/kokoro/v1.1-zh/generate_voices_bin.py 。中文使用 11、17，英文使用 0、1。模型与发音表打入 APK。Bilingual.java 做分句、词表检查、数字展开及字幕分组，Speech.java 在同一次合成内切换音色，合并为单条配音。纯中文继续使用原来的合成路径。

## 验证

使用项目 Android SDK 运行 build.ps1、buildCheck.ps1，分别安装主包与 check/tests.apk。在独立的飞行模式模拟器执行以下命令。check/assets/earbuds.png 是 V0.6.24 从原始截图提取的耳机。

    adb shell am instrument -w cn.feather.test625/cn.feather.pocket.Check625 | Tee-Object test.log
    adb pull /sdcard/Android/data/cn.feather.pocket.lab625/files/language/. results/
    python verify.py

LanguageTest.java 可通过 javac 与 src/Bilingual.java 一起编译执行。index.html 依赖 results 下的试听文件和本地安装包。
