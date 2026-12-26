# 小羽 Server 1.6 训练与复核

推理包包含两份新 ONNX 权重，不必在服务器上训练。训练机使用项目内已有的 RTX 4070 Laptop、PyTorch、FeatherTalk、ONNX 和 VGG19 缓存。推理机只用 CPU，不安装 PyTorch。以下命令在 DesktopStudio 执行。

```powershell
python -B server/training/prepare_hd.py
..\.offline\venv\Scripts\python.exe -B server/training/train_hd.py
..\.offline\venv\Scripts\python.exe -B server/training/refine_hd.py
..\.offline\venv\Scripts\python.exe -B server/training/heldout.py --sharp
..\.offline\venv\Scripts\python.exe -B server/training/extract_timing.py
python -B server/training/test_temporal.py
..\.offline\venv\Scripts\python.exe -B server/training/temporal.py
python -B server/prepare.py
python -B test_server16.py
```

训练读取 lab614/raw 的 M01 至 M20 原片、lab614/qc 的关键点和 HuBERT 特征，按 lab616/cuts.json 的时间校正和角色划分剪辑。原片为 768 × 1344、24 帧，口部样本按 25 Hz 选最近原始帧，存在相邻重复采样。训练集 4225 个采样点，M02 与 M14 共 598 个验证采样点，M04 与 M17 共 642 个留出采样点。各条视频仅属一个分组。为避免越过片段边界，排除窗口不全及参考帧不足的采样点，得到 3616、514、558 个有效起点。

第一阶段以 lab616/candidate.pth 为起点，将网络输入输出改为 192 × 192，冻结语音编码器，训练视觉编码解码、声画融合与唇部时序损失。三轮后按验证误差选权重。第二阶段用本机 .offline/torch-cache 的 vgg19-dcbb9e9d.pth 特征监督 520 步，偏向闭口参考帧。仅导出推理所需的口型网络，VGG 不参与运行。模型以固定输入形状导出，量化精度与训练机有关。重复实验时 GPU 浮点计算可能略有波动。

- review15/feathertalk_192-sharp.pth 是 V1.5 的最终训练权重。review15/sharp/feathertalk_192.onnx 是 V1.5 的正式 CPU 版本，review15/feathertalk_192.onnx 为未做第二阶段的实验权重。
- review15/kokoro_timing.onnx 是从 V1.4 自带 Kokoro 模型提取的时长预测分支，用同一语音和发音词典推断音素相对时长，以真实配音的有效区间约束。此分支不生成音频。
- review15/heldout-sharp.json 记录模型对照。V1.4 用 144 模型及原细化网络，V1.5 用 192 模型。在相同 192 目标坐标、参考帧和语音窗口下比较。像素指标不能代表听感、逐字对齐或商品展示的主观质量。
- 成片对照另外保存在 ServerV15-Samples。测试原声、数字、英文及未知词时，要检查实际音轨。没有可靠读音的短句依靠语音驱动和停顿曲线。

## V1.6 连续五帧微调

如果已有完整的 review15 训练缓存、feathertalk_192-sharp.pth 和 kokoro_timing.onnx，可直接从 test_temporal.py 开始。server/training/temporal.py 在训练机读取上一版缓存，复用 HuBERT 音频特征。每个窗口严格使用同一段落的五个相邻原始画面，剔除 24 帧素材转 25 Hz 时引入重复采样的窗口。每个目标帧使用前 10 至后 9 个采样点的特征，音频上下文不能越过片段边界。连续五帧共用一个同镜头、姿态接近的参考帧，训练时随机选择，验证和测试时固定。

实际训练有 2959 个可重叠窗口。验证集 100 组和测试集 109 组各自不重叠，分组以原片为单位。判别训练效果时，应在这批相同片段上比较两版权重。此前的单帧指标使用了不同的参考帧和样本，无法直接相比。

冻结视觉编码器、音频编码器与批归一化统计量，更新音画融合与解码层。计算唇部、内唇和边缘像素误差，以及相邻帧差值、连续三帧二阶差值相对原片的误差。额外关注左右嘴角区域。目标是贴近原片的运动，真实快速闭嘴也有监督信号。每个训练批次两组，每轮最后一个批次一组。按验证集综合误差选权重，最后一次性评估留出的 M04 和 M17。

输出保存在 review16/temporal 中。feathertalk_192-temporal.pth 用于继续训练，feathertalk_192.onnx 用于纯 CPU 推理，training.json 记录训练步数、验证与留出指标、ONNX 输出误差和 SHA-256。运行时 192 模型仍按一帧调用，无需加载训练工具或缓存五幅高清画面。720p 沿用 144 模型。

## 版本对照

用 python server/prepare.py --baseline 可以在未启动的 ServerV16 测试目录中装入 V1.5 口型权重，单测定位和形变。正式组装请在部署前运行不带此选项的 python server/prepare.py，并确认 assets/feathertalk_192.onnx 的校验值与 training.json 一致。切换权重需重新启动相应的服务实例，避免复用内存中已加载的模型。此过程不会写入 ServerV15。
