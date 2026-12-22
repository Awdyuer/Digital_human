# 带货精灵 V0.6.22 · 暖木直播间

在 App 中添加商品，开启「直播间 · 智能分镜与运镜」，并在视频帧率栏选择 50 帧。默认仍为 30 帧。关闭该选项可使用原始动作底片。离线合成使用本地模型和随包场景资源，云端写稿仍需主动选择。

## 场景

- studio.png 和 floor.png 为配套的空景，分别用于台面和全身展示。桌沿、地板边界和光源方向由这两张底图确定。
- 18 条动作各附 240 帧灰度遮罩。Motion 按原始时钟读取遮罩并沿用人物光流。Studio 在口型绘制后合成人物与商品，分别调整白平衡，用透明轮廓和底部支点近似投影。特写镜头同时缩放环境与商品。
- 自动组合中的折叠椅使用全身动作。选择单个近景动作会保留该镜头。比例由商品类别与镜头估算，尚不包含实物三维尺寸。
- 人物遮罩与当前底片绑定，替换底片后需重新校准和生成。mattes.py run 为开发期预处理，手机不需要 Python。

## 验证

使用项目现有 Android 构建环境运行 build.ps1 和 buildCheck.ps1，分别安装发行测试包与 check/tests.apk。在独立测试模拟器上执行以下命令。测试直接采用上一版的五张透明商品图及五个 WAV，输出到 App 的外部私有目录。

    adb shell am instrument -w cn.feather.test622/cn.feather.pocket.Check622 | Tee-Object test.log
    adb pull /sdcard/Android/data/cn.feather.pocket.lab622/files/. results/
    python verify_assets.py
    python verify.py chair shoe earbuds solar brush
    python gallery.py

对比页需要保留 V0621/results 下的同名样片。验证脚本使用 NumPy、OpenCV 和 PyAV。
