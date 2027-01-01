# 小羽 Server 2.0 训练与复核

## V2.0 多角度口型与面部贴合

服务端只使用 ONNX Runtime CPU。下面的命令供有原始视频、制作资产和本机训练环境的开发机复现。先准备下文 V1.8 的对齐帧、语音特征、256 权重、测量器和口腔细化模型，保留原始 V1.6 的 192 权重和时长模型。无需先发布 V1.8 服务。工作目录为 DesktopStudio。

```powershell
python -B server/training/geometry20.py
..\.offline\venv\Scripts\python.exe -B server/training/detector20.py
..\.offline\venv\Scripts\python.exe -B server/training/train20.py
..\.offline\venv\Scripts\python.exe -B server/training/train20.py --refine
python -B server/prepare.py
python -B server/training/test_geometry20.py
python -B server/training/test_mesh20.py
python -B server/training/test_detector20.py
python -B server/training/test_angles20.py
..\.offline\venv\Scripts\python.exe -B server/training/test_contact20.py
python -B test_server20.py
```

- 标注坐标以原版眼轴、嘴缝中心和脸宽为准。用精细关键点作标签，按原片分组，禁止跨镜头取连续帧。每个连续窗口长 11 帧，参考脸取自同一素材中不相邻的其他时刻。M02、M14 用于验证，M04、M17 用于测试。划分沿用原有项目，本次没有新拍素材。
- detector20 训练一个输入为 112 × 64 的局部估计器，用生成结果上的 40 个点计算唇峰、内唇和两侧嘴角。部署文件为 lip_points.onnx。它也用于损失和离线测量，因此还需对最终视频用独立全脸检测复核。
- train20 从原 256 检查点继续训练。冻结语音编码、初始视觉特征及批归一化统计量，左右镜像时交换嘴角标签。平衡侧转与正脸样本，比较区域像素、梯度、牙齿、连续帧速度和加速度、口型几何误差。训练期使用连续帧约束，服务端不运行 11 帧网络。
- 主训练和短时校准分别保存在 review20/training 和其 calibration 子目录。--refine 使用另外四个起始相位，更重视开口和运动误差，沿用主训练的验证评分。geometry20.accept_calibration 同时限制两组唇峰、嘴角、开口和关键点速度的退化。每次只依据验证集选轮次，选完再跑测试集。测试集已重复用于版本比较，不能当作新用户盲测。
- 可选的内唇实验用 `..\.offline\venv\Scripts\python.exe -B server/training/train20.py --contact`。从 calibration 中选定的权重继续训练，计算三处内唇间距、它们的逐帧变化及闭口附近的误差。单独存放在 contact 子目录。geometry20.accept_contact 同时检查正面、侧转、原有开口估算和内唇距离。验证未通过时不导出权重，继续使用前次已验证的模型。
- 内唇实验将 11 帧分为 6 帧和 5 帧两次解码，再合并计算整段速度、加速度和损失。每轮结束后，模型、优化器、采样器和随机数状态一并写入 contact/resume.pth。需要恢复同一次实验时在 --contact 后追加 --resume，必须沿用相同的训练素材和上游模型。
- 只重导出可追加 --export-only。组装时校验模型摘要及校准的上游检查点。若重新训练，由新建的空输出目录开始或归档原有 calibration，避免混入过期校准。跳过校准且无校准记录时使用主训练结果。--geometry-only 仅供消融实验，将新几何流程和旧 256 权重组装在 review20/geometry-only。
- 正式目录 ServerV20，预计算网格放在 review20/mesh，重新提取用 python -B server/prepare.py --rebuild。每条动作 240 帧，每帧 32 个带相对深度的点。先验证轨迹和形状，再用相同音轨、动作和画幅复测成片。测量表中几何误差按脸宽 220 像素归一化，像素亮度误差按 255 归一化。

## V1.8 训练与部署

生产包自带 CPU 所需的 ONNX 和轨迹，用户无需运行以下训练命令。开发机在 DesktopStudio 中工作。保留 V1.6 的 192 模型权重、FeatherTalk 声学模型、本地 VGG19 缓存、lab614 原片和语音特征、lab616 的分段、模板广场版 02、03、05、06、08、09、10 原片。系统 Python 负责解码和 MediaPipe 标注，项目的训练虚拟环境使用本地 NVIDIA GPU。

```powershell
python -B server/training/test_sequence18.py
python -B server/training/sequence18.py
..\.offline\venv\Scripts\python.exe -B server/training/align18.py
..\.offline\venv\Scripts\python.exe -B server/training/align18.py --assemble
..\.offline\venv\Scripts\python.exe -B server/training/meter18.py
..\.offline\venv\Scripts\python.exe -B server/training/train18.py
..\.offline\venv\Scripts\python.exe -B server/training/oral18.py --prepare
..\.offline\venv\Scripts\python.exe -B server/training/oral18.py --fit
..\.offline\venv\Scripts\python.exe -B server/training/oral18.py --fit --horizontal
python -B server/prepare.py
python -B test_server18.py
python -B server/training/heldout18.py
python -B server/training/clock18.py
python -B server/training/phase_audit18.py
```

1. sequence18.py 从原片逐帧提取浮点眼轴、牙齿周围的内唇轮廓和下颌信息。按眼轴旋正，在原始像素网格上裁片后缩小到 256。review18/training/native 用源文件摘要校验缓存。
2. align18.py 只对新增的七条近景估计音画偏移。用固定闭口参考的旧模型预测口型，比较每六秒内真实与预测的嘴部变化，并检查前后半段的偏移一致性。该方法用于筛查，不能给出逐音素的真实时间。M02、M14 固定作验证，M04、M17 固定作留出对照。所有新增素材仅用于训练。
3. 每一组九张连续画面来自同一段 24 帧原片，直接映射到最近的 50 Hz 声学中心，保留前后二十个特征的上下文，禁止跨段。参考帧和目标组间隔至少十张。训练按四种起始相位分组，三轮分别遍历前三组。验证和留出窗口彼此不重叠。
4. meter18.py 单独训练口型测量网络。它从模型输出裁取 96 × 56 的小块，估计归一化唇缝宽度、横向嘴宽和嘴角高度。测量结果和头部姿态驱动下半脸运动。屏幕上闭嘴锚点与原片开口中心是两个位置，测量网络的输入必须以预测的唇缝为中心。
5. train18.py 从连续五帧版权重出发，冻结图像编码器和语音编码器。监督信号含唇缘、内唇、嘴角、下半脸、连续图像的一阶和二阶差值，以及口腔内低色度高亮区域和该区域的亮度变化。后两项是牙齿可见性的近似，不能分辨每颗牙。按验证集综合误差选检查点，选好后才用相同参考帧和音频在 M04、M17 比较。192 版输出在同一 256 网格上计算误差。
6. oral18.py 使用同样的数据划分，只保留互不重叠的九帧窗口。在 128 × 72 的口腔区先学习还原人为模糊的同一画面，再结合解码结果和同时刻原片监督局部纹理。第二次微调限制横向明暗细节，保留原有颜色，并按连续帧亮度误差和牙齿亮区对比度选择权重。运行时仅使用 enamel.onnx，先检查开口、停顿及转头角度，三通道亮度修正相同，绝对改变量最多为 16 个灰度级。切勿将原始训练强度的单项评价当成最终视频指标。
7. 运行时每次预测一张图，按镜头保留连续的唇缝、嘴角和下颌状态。九帧用于训练，服务无需将九张 1080p 图片同时交给模型。检查 review18/training 下的 meter.json、training.json 和 enamel.json。组装程序校验三份 ONNX 文件的摘要并写入 ServerV18/assets。替换模型后需要重启对应的服务。
8. heldout18.py 固定参考脸和原有声学特征，对照 192 与 256 的原始开口曲线。clock18.py 用原始波形重新运行服务端语音编码、50 Hz 特征处理和下颌控制。正偏移表示预测更晚。在每段内分别检查全段和发声区间，后者剔除停顿和停顿边缘 40 毫秒。有些原片在无声段仍露齿微笑，产品要求此时闭唇，这会影响整段相关性。这两项检查均不代表逐音素人工标注或最终视频的质量。

9. phase_audit18.py 只作独立复核。它从模板广场版 01、04、07 原片提取缓存，检查这三条片源没有进入本轮训练、验证或留出对照。对每条原声固定参考脸和停顿时间，不添加文字提示，分别让模型预测延后 20 毫秒、保持原时间、提前 20 或 40 毫秒。结果存放在 review18/training/audit18.json。active 统计发声区间，r 是开口相关系数，mae 是把脸宽换算为 220 像素后的平均绝对误差。原片只有每秒 24 帧，不能把单条片的最佳偏移直接用于所有配音。

## 旧版依赖与训练记录

如果已具备 192 权重和 Kokoro 时长分支，跳过本节。以下命令在 DesktopStudio 执行。

```powershell
python -B server/training/prepare_hd.py
..\.offline\venv\Scripts\python.exe -B server/training/train_hd.py
..\.offline\venv\Scripts\python.exe -B server/training/refine_hd.py
..\.offline\venv\Scripts\python.exe -B server/training/heldout.py --sharp
..\.offline\venv\Scripts\python.exe -B server/training/extract_timing.py
python -B server/training/test_temporal.py
..\.offline\venv\Scripts\python.exe -B server/training/temporal.py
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

正式部署前运行不带选项的 python server/prepare.py。历史实验选项 --baseline 仅将轻量档的 192 权重替换为 V1.5，保留 1.8 的联动和 256 权重。组装目录始终为 ServerV18，服务运行时请勿更换权重。
