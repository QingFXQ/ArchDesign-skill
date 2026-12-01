# 建筑效果图放大与重渲染方案

> 核对日期：2026-11-30。范围：Blender 建筑效果图的本地像素放大、神经网络超分、扩散式分块细化，以及从场景重新渲染。项目版本与运行速度会随软件、模型、驱动和硬件变化；本文只摘录官方项目当前文档能支持的能力，不据此断言某方案全球最佳、最快，或可在特定 Mac 上直接运行。

## 先区分四种做法

| 做法 | 图像内容如何变化 | 建筑图像适用场景 | 主要风险 |
|---|---|---|---|
| **普通重采样（Lanczos 等）** | 按周边像素插值，不做语义推断或生成新建筑构件。边缘像素会改变，锐化滤波也可能产生振铃。 | 需要保留窗洞数量、标牌字形、立面分格和构图关系的参考图；作为所有算法的形状参照。 | 不会恢复原图中不存在的真实细节；放大后仍可能显软或出现插值伪影。 |
| **机器学习超分（如 waifu2x、Real-ESRGAN、4x-UltraSharp）** | 模型根据训练先验重建高频细节；即使没有扩散步骤，也可能改变边缘、纹理和小型图案。 | 次要背景、植被、天空等对严格几何对应要求较低的区域；也可作为比较样本。 | 可能改写标牌笔画、窗框粗细、栏杆节奏、砖缝和重复窗格。不能标作“严格不改图”。 |
| **扩散式放大/细化（如 ComfyUI Ultimate SD Upscale）** | 将图像分块送入 image-to-image diffusion，再拼接和修补接缝；会按模型与提示词重绘内容。 | 仅用于允许创作性重绘的氛围效果图，并注明其为氛围研究图。 | 可能新增、删减或改变窗户、栏杆、文字、构件和材料纹样；较低 denoise 不等于像素保真。 |
| **从 Blender 场景高分辨率重渲染** | 由场景几何、材质、灯光与相机重新计算像素。 | 有源场景且需提高建筑边缘、招牌、窗格或细部可信度时，优先采用。 | 增加渲染耗时与内存/显存占用；若源模型、材质或相机有误，也会原样呈现这些问题。 |

Blender 的输出设置允许直接提高渲染分辨率（X/Y 与 Percentage）；这保留了从场景重新计算图像的路径。Lanczos 示例用于建立传统重采样参照，普通重采样仍可能带来滤波伪影。[Blender 输出分辨率说明](https://docs.blender.org/manual/en/latest/render/output/properties/format.html) · [ImageMagick resize 选项](https://imagemagick.org/command-line-options/) · [ImageMagick resize/filter 说明](https://usage.imagemagick.org/resize/)

## 建议流程

1. **有可编辑场景：先重渲染。** 在 Blender 输出属性中设置目标像素尺寸并渲染；可先用较低 Percentage 确认构图、窗格、招牌和光照，再升到目标值。[Blender 手册](https://docs.blender.org/manual/en/latest/render/output/properties/format.html)
2. **只有成图且必须保留几何参照：先做 Lanczos 2×基准。** 输出到新文件；该基准用于看清形状和算法带来的变化，不意味着细节被恢复。
3. **再按需跑一个神经网络 SR 版本。** 将原图、Lanczos 版和 SR 版并排对比。waifu2x CLI 官方说明 `-n -1` 为不降噪、`-s 2` 为 2×；这只是该模型的降噪/倍率设置，并不是“不改图”开关。[waifu2x-ncnn-vulkan README](https://github.com/nihui/waifu2x-ncnn-vulkan)
4. **仅在允许重绘时尝试扩散式细化。** 保留输入与不经 diffusion 的 SR 版本；将扩散结果标成生成式细化，不用它校对或证明设计细节。
5. **原图永不覆盖。** 保留源 PNG、命令/节点图、模型名称与设置，便于复查结果。

## 可执行的对照命令

### Lanczos 2×基准（ImageMagick）

```bash
magick input.png -filter Lanczos -resize 200% lanczos-2x.png
```

ImageMagick 支持多种 resize 滤镜；滤镜会影响边缘过渡。对建筑图中的高反差直线、细窗框和招牌，需查看实际输出是否出现振铃、变软或字形变化。[官方命令选项](https://imagemagick.org/command-line-options/)

### waifu2x-ncnn-vulkan 2×对照

```bash
waifu2x-ncnn-vulkan -i input.png -o waifu2x-2x.png -n -1 -s 2
```

官方 CLI 支持 PNG 输入输出、降噪等级 `-1/0/1/2/3`、倍率 `1/2/4/8/16/32`，以及以 `-t` 调低 tile 大小以减少显存使用。`-n -1` 表示关闭降噪，不代表关闭神经网络重建或保证像素不变。实际设备是否可用需在目标机器上检查 release、驱动和一次小图运行；项目 README 提及 macOS 与 Apple Silicon/Vulkan，但这不是对每台设备、系统版本和驱动组合的实测承诺。[官方 README](https://github.com/nihui/waifu2x-ncnn-vulkan) · [官方 Releases](https://github.com/nihui/waifu2x-ncnn-vulkan/releases)

### Real-ESRGAN（已有其 Python 环境时）

```bash
python inference_realesrgan.py -n RealESRGAN_x4plus -i input.png -o results --outscale 4 --tile 256
```

此示例沿用官方 inference 脚本参数；官方说明 `--tile` 控制推理分块，`--outscale` 指最终尺寸。具体模型、依赖、设备后端和显存占用请按官方仓库与本机环境核实；本文没有做硬件基准测试。[Real-ESRGAN 官方仓库](https://github.com/xinntao/Real-ESRGAN) · [官方推理脚本](https://github.com/xinntao/Real-ESRGAN/blob/master/inference_realesrgan.py)

### ComfyUI Ultimate SD Upscale（可选生成式细化）

此节点会将大图分块执行 image-to-image diffusion。官方文档说明 denoise 会影响每块重绘程度；提高 denoise 会增加可重绘幅度。接缝与建筑边界应在输出中单独查看。请从插件自带示例 workflow 起步，固定 checkpoint、提示词、seed、tile 参数，并保存一份不经过该节点的基准图。[插件 README 与示例 workflow](https://github.com/ssitu/ComfyUI_UltimateSDUpscale) · [节点参数说明](https://github.com/ssitu/ComfyUI_UltimateSDUpscale)

## 建筑图像的比对办法

为同一张输入生成相同像素尺寸的 Lanczos、机器学习 SR、（可选）扩散结果；如果能打开 Blender 场景，也增加一张同构图的高分辨率重渲染。对比时同时保留整图和 100%/200% 裁切，至少查看：

- 轮廓、檐口、阳台板和竖向构件是否直且连续；
- 重复窗格、幕墙分格、栏杆数量与间距是否一致；
- 标牌文字是否逐笔一致、是否出现形似但错误的字；
- 玻璃边框、砖缝、铺装线是否新增/消失/断裂；
- 拼接边界、锐化光晕、局部纹理是否显得不连贯。

涉及设计表达或准确展示时，若模型输出改变上述关键特征，应退回普通重采样或回到场景重渲染。视觉更锐不等于建筑信息更可靠。

## Mac 与 Windows 的选型边界

- **普通重采样：** 可用 ImageMagick 建立滤镜基准；不依赖神经网络模型。
- **waifu2x-ncnn-vulkan：** 项目提供多平台 releases，并在 README 声称支持 Intel/AMD/NVIDIA/Apple Silicon GPU 与 Vulkan。该说明不是跨设备性能比较；查阅当前 release 后，在目标设备用代表性小图确认输出和运行情况。
- **chaiNNer：** 项目称其跨 Windows/macOS/Linux；README 声明 Apple Silicon 可用 PyTorch MPS，并说明只支持选定的 PyTorch 模型架构。应先确认所用模型属于支持架构并实际跑图，不能仅凭 UI 安装成功推断兼容。[官方 README](https://github.com/chaiNNer-org/chaiNNer)
- **ComfyUI Ultimate SD Upscale：** 依赖 ComfyUI、扩散模型、upscale model 与节点插件。该节点的分块设计降低单次处理尺寸要求，但不等于免硬件限制，也不等于 Mac 上已验证可运行。具体设备与后端请按当前官方项目文档和本地实跑确认。
- **4x-UltraSharp：** 常被社区 workflow 当作 upscale model 使用；它不是上述 ComfyUI 插件本身。若选用，需从其模型托管页核实权重、许可/来源，并在目标工作流中试载与比对，不把社区常用等同于官方保证。[模型托管页](https://huggingface.co/lokCX/4x-Ultrasharp)

## 本次依据的官方项目资料

- [Blender Manual：Output Properties / Format](https://docs.blender.org/manual/en/latest/render/output/properties/format.html) — 输出像素尺寸与渲染百分比。
- [ImageMagick：Command-line Options](https://imagemagick.org/command-line-options/) — resize/filter 参数。
- [waifu2x-ncnn-vulkan：README 与 Releases](https://github.com/nihui/waifu2x-ncnn-vulkan) — CLI 参数、输入输出格式、项目平台声明；不是独立硬件基准。
- [Real-ESRGAN：官方仓库与推理脚本](https://github.com/xinntao/Real-ESRGAN) — 模型名称、tile 与 outscale 参数。
- [chaiNNer：官方 README](https://github.com/chaiNNer-org/chaiNNer) — 项目平台声明、依赖框架与模型架构限制。
- [ComfyUI Ultimate SD Upscale：官方插件与节点文档](https://github.com/ssitu/ComfyUI_UltimateSDUpscale) — tiled image-to-image workflow 与节点参数。
- [4x-UltraSharp 模型托管页](https://huggingface.co/lokCX/4x-Ultrasharp) — 第三方模型文件来源核对；不视作 ComfyUI 或 chaiNNer 官方兼容承诺。

**范围限制：** 本文是方法与官方文档核对，不是本机兼容性测试或画质排行。没有建立跨设备速度数据，也没有比较固定版本在 Mac/Windows 上的性能；版本、权重托管、依赖要求和硬件支持声明可能变化，应在实际使用时查当前官方页面。
