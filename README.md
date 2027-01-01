# 带货精灵 · Digital Human V0.6.25

[Android V0.6.25](FeatherPocket/V0625/README.md) 支持中英双语离线配音、口型合成、字幕和商品视频制作。

[Server 2.0 口型修复与升级说明](DesktopStudio/server/README.md) 提供侧脸贴合、快速闭唇和停顿防抖。组装需要已有的服务端运行包。

## 本地构建

准备 Windows、PowerShell 7、Git LFS、JDK 17、Android SDK 36（Build Tools 36.0.0）和 Python 3。在仓库根目录执行以下命令，下载模型、运行素材和构建依赖。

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

按本机路径调整 `FeatherPocket/V0625/env.ps1` 中的 JDK 和 Android SDK 设置，然后运行 `./FeatherPocket/V0625/build.ps1`。构建脚本会按需生成本地测试签名。正式分发需配置发布签名，并核对模型和素材许可。
