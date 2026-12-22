# 带货精灵 V0.6.23 · 空间光影

在 App 中添加商品，开启「直播间 · 智能分镜与光影」，并在视频帧率栏选择 50 帧。默认仍为 30 帧。关闭该选项可使用原始动作底片。离线合成使用本地模型和随包场景资源，云端写稿仍需主动选择。

## 场景

- studio.png 和 floor.png 为配套的空景，分别用于台面和全身展示。桌沿、地板边界和光源方向由这两张底图确定。
- 18 条动作各附 240 帧灰度遮罩。Motion 按原始时钟读取遮罩并沿用人物光流。Studio 在口型绘制后合成人物与商品，分别调整白平衡，用透明轮廓和底部支点近似投影。特写镜头同时缩放环境与商品。
- 自动组合中的折叠椅使用全身动作。选择单个近景动作会保留该镜头。比例由商品类别与镜头估算，尚不包含实物三维尺寸。
- 人物遮罩与当前底片绑定，替换底片后需重新校准和生成。mattes.py run 为开发期预处理，手机不需要 Python。

## 空间光影

- 正面展示根据类别对透明商品做轻微透视收缩，鞋子用主轴校正朝向。基于下轮廓缓存两层接触阴影，折叠椅只在分离的支点局部加深。左上侧柔光和底部暖色补光随商品一起移动。
- 掌心讲解保留在桌后。向前递掌按插帧后原画中的肤色和手势区域提取手部，在商品上重绘前景并加随手移动的投影。其他动作保留后景层。只有第 14 号动作原始帧 36 至 165 之间启用手部遮挡，两端渐变。太阳能灯的卖点拆解组合开头自动采用这个动作。该算法针对小羽当前服装和底片，无法推断真实深度或抓握。
- 「直播间」开关控制整套合成。场景和手部处理无需联网。包名 cn.feather.pocket.lab623 可与上一版并存。

## 验证

使用项目现有 Android 构建环境运行 build.ps1 和 buildCheck.ps1，分别安装发行测试包与 check/tests.apk。在独立测试模拟器上执行以下命令。测试直接采用与上一版一致的五张透明商品图及五个 WAV，输出到 App 的外部私有目录。

    adb shell am instrument -w cn.feather.test623/cn.feather.pocket.Check623 | Tee-Object test.log
    adb pull /sdcard/Android/data/cn.feather.pocket.lab623/files/. results/
    python verify_assets.py
    python verify.py chair shoe earbuds solar brush
    python check_reach.py brush solar
    python compare.py chair shoe earbuds solar brush
    python gallery.py

对比页需要保留 V0622/results 下的同名样片。验证脚本使用 NumPy、OpenCV 和 PyAV。

可选运行 python browsercheck.py 测试对比页，依赖 Playwright 与本机 Edge。check_reach.py 检查这两条固定样片的静止与递掌阶段在桌面下方的变化像素数量，只适用于当前取景和时间轴。
