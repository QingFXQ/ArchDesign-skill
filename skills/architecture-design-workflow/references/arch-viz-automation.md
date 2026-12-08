# 建筑表现自动化与 AI 控制通道

`scripts/blender_arch_viz.py` 在单次 Blender 后台批处理中完成轻量化程序材质赋予、实例化配景散布、照明与机位预设、以及面向 AI 视觉增强的控制通道输出。控制变量对照实验仍沿用 `scripts/render_study.py`（见[视觉实验](visual-studies.md)）。

## 内置能力

- **程序化建筑 PBR 材质（零外部贴图依赖）**：`glass`、`fair_faced_concrete`、`metal_curtain_wall`、`stone`、`wood`、`water`、`landscape_ground`、`clay_white`。全部使用 Blender 4.x/5.x 兼容的基础程序节点（不使用已移除的 Musgrave 节点）。
- **轻量化实例化配景**：`tree`（低面数乔木）、`person`（1.72 m 建筑尺度人模）、`bench`（室外/中庭座椅），共用 Mesh 数据块以减少内存与导出体积，支持矩形避让区 `avoid_xy` 防止穿模进入主体建筑。
- **照明与自动构图机位**：照明支持 `day`、`dusk`、`night`、`overcast`、`clay_white`；机位支持 `exterior_eye`（1.65 m 人视）、`aerial_axon`（正交轴测）、`section_perspective`（非破坏近裁剪剖透视）、`interior_eye`（24 mm 室内广角），自动按目标包围盒取景。
- **AI 视觉增强通道（兼容 Blender 4.x / 5.x）**：
  - `beauty`：AgX 主视图
  - `depth`：近白远黑相机深度图（通过 View Layer `material_override` + `ShaderNodeCameraData` 在 `Raw` 色彩管理下直接输出，不依赖 5.0 已移除的 `scene.node_tree`）
  - `normal`：相机空间法线图（`WORLD -> CAMERA` 变换映射至 `[0, 1]`）
  - `lineart`：白底黑线，使用同机位深度与相机空间法线的 Sobel 边缘复用已有控制图。未请求输出的中间通道在生成后清理。

深度与法线使用黑色背景，避免表现用天空进入控制图。Blender 5.3.0 已验证四个通道。线稿用于视觉控制和轮廓检查，正式图纸按模型生成并复核比例、投影与可见线。

## 命令入口

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_arch_viz.py -- input.blend viz_config.json output_dir [--save-blend styled.blend]
```

输出图像可用于方案汇报，或将同机位的 `beauty`/`depth`/`normal`/`lineart` 交给下游 AI 渲染工具做风格化增强，同时保持建筑几何轮廓与透视严格受控。
