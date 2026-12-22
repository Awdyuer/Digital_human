# 带货精灵 V0.6.24 · 智能精细抠图

安装包使用独立包名 cn.feather.pocket.lab624。导入图片后默认自动处理。图像识别、修边、遮挡处理和视频导出均可本地完成。手动框选和关闭抠图仍可用。帧率保留 25、30、50 帧，每次打开默认 30 帧。

## 处理逻辑

保留 2048 长边定位输入。定位和实例分割完成后，FineCut 在识别区域中匹配不透明像素，取回选中商品的原始坐标。从 Android 图片 URI 仅读取原始局部，复用原来估计的遮罩，避免整张截图做像素分析。映射失败、原图过大或读取权限失效时保留已有结果或降级用定位图。高分辨率局部上限 230 万像素。保留 LaMa 修补图层与未经修补的图层供用户切换。

按品类区分内部洞和真实镂空。白底牙刷向检测框外追踪相连的彩色部分和刷毛亮度，折叠椅白底黑支架去边，太阳能板沿可见的蓝色单元格扩展。原图被广告遮住的部分无法保证真实还原。处理规则依赖前级分类，特殊配色、透明商品和复杂反光仍需核对。

## 复测

check/assets 中包含测试用商品图的第一张原始红鞋截图、历史商品截图 f43ba339 和 f4b03859、Shop.png、Toothbrush.png 及耳机配音。牙刷是白底商品原图。用相同图片字节、同一模拟器、飞行模式关闭 Wi-Fi，调用两版 Product.load 和 Main.setPhoto。测试从相册解码路径开始，无手动框选。新版可选用最后一张识别结果直接输出耳机视频。旧版需安装 V0623 的独立 APK 并保留其 build/app.jar。

    ./build.ps1
    ./buildCheck.ps1 -Old
    adb install -r check/tests.apk
    adb shell am instrument -w cn.feather.baseline624/cn.feather.pocket.Check624 | Tee-Object old.log
    adb pull /sdcard/Android/data/cn.feather.pocket.lab623/files/cuts/. results/old/
    ./buildCheck.ps1
    adb install -r build/DaihuoJingling-0.6.24.apk
    adb install -r check/tests.apk
    adb shell am instrument -w -e render yes cn.feather.test624/cn.feather.pocket.Check624 | Tee-Object new.log
    adb pull /sdcard/Android/data/cn.feather.pocket.lab624/files/cuts/. results/new/
    python compare.py
    python verify.py
    python qa.py

compare.py 构建本地 index.html。verify.py 检查遮罩、APK CRC 和视频帧时间，音轨对照 V0623/results/earbuds.mp4。qa.py 使用无头 Edge 和 Playwright 检查预览和缩放。透明度小于 128 的封闭连通域只用于检测内部异常，不能等同于人工标注的准确率。新旧 PNG 尺寸包括不同的透明边距。
