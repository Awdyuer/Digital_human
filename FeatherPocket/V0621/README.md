# 带货精灵 V0.6.21

以 V0.6.20 的 25 Hz 动作时间轴为基础，保留 25、30 和 50 帧输出。选择商品后可切换「智能分镜与自动运镜」。未添加商品时沿用纯口播模式。关闭开关时沿用 V0.6.20 的展示逻辑。

## 画面流程

- Studio 根据口播句子和能量停顿选择细节插入点。音频导入没有正文时按时长和停顿定位。5 秒以内优先保留主播。
- 组合动作允许插入商品全景。单动作不替换用户选择的主播动作。特写和全景帧跳过口型模型。
- 每个主播镜头使用初始嘴部位置确定构图并缓慢推拉。使用透明商品图的底部轮廓估计接触阴影，椅子落地，小商品上台。刷头、鞋面、耳塞、灯面和椅架使用类别焦点，未知品类按清晰区域估算。
- 这是离线二维合成。遮挡、原图缺失、不同视角和反方向商品图仍需人工复核。文案与镜头是估算对齐。

## 本地验证

使用本仓库 Android SDK、JDK 和 FeatherPocket/build 下的依赖，在当前目录运行 build.ps1 和 buildCheck.ps1。安装 build/DaihuoJingling-0.6.21.apk 与 check/tests.apk，运行以下命令。

    adb shell am instrument -w cn.feather.test621/cn.feather.pocket.Check621
    adb pull /sdcard/Android/data/cn.feather.pocket.lab621/files/. results/
    python verify.py shoe earbuds chair solar brush

测试程序示范了五件商品的渲染，使用三张透明图和两张重新分割的原图。配音使用上一版红鞋 WAV 和本机 Kokoro。测试只写入应用外部私有目录。验证脚本使用 PyAV、OpenCV 与 NumPy，并对照上版红鞋成片（如有）。
