# 带货精灵 · Digital Human

当前安卓版本见 [FeatherPocket/V0618](FeatherPocket/V0618/README.md)。包含 18 个主播动作、6 套自动组合、本地中文配音、商品截图识别和口型合成。FeatherPocket 根目录保留早期 Android 实现。

## 本地构建

使用 Windows、PowerShell 7、Git LFS、JDK 17、Android SDK 36（Build Tools 36.0.0）和 Python 3。克隆后执行以下命令准备构建环境。

```powershell
git lfs install --local
git lfs pull
python -m venv .offline/venv
foreach ($name in 'ort123','sherpa') {
    $base = Join-Path $PWD "FeatherPocket/build/$name"
    if (!(Test-Path "$base/classes.jar")) {
        [System.IO.Compression.ZipFile]::ExtractToDirectory("$base.aar", $base)
    }
}
```

按本机路径调整 FeatherPocket/V0618/env.ps1 中的 JAVA_HOME 和 ANDROID_HOME，然后执行 `./FeatherPocket/V0618/build.ps1`。首次构建会在本地生成测试签名。正式分发需自行配置签名，并核对各模型和素材的许可。

构建所需的模型、语音和动作资源通过 Git LFS 保存。原始训练视频、训练缓存、本地签名、API 密钥和已构建的 APK 不随仓库发布。素材转换和迁移脚本依赖原工作站的历史文件，使用已打包的资源构建时可以跳过这些脚本。
