# 参考图驱动建模与局部视觉编辑

本工作流面向“给参考图/草图/局部标注，由 Agent 自主生成并微调可编辑建筑模型”的场景，复用 Blender 原生对象、射线投射与既有 `visual_effect_check.py`，不强制引入重型分割模型。

## 标准闭环

1. **放置参考底图**：用 `place-refs` 将前/侧/顶或透视参考图作为隐藏渲染的 Image Empty 放进 `Reference_Planes`，与场地坐标和主尺度对齐。
2. **剪影起形**：若已有清晰的前立面与侧立面剪影图，用 `silhouette-mass` 一次生成带 `VG_FIXED_GROUND` 与 `SubSurf`/`Solidify` 的可编辑基础屋面/体量网格，再结合 `blender_massing.py` 补全开洞与次体量。
3. **2D 草图反投影局部编辑**：将用户在固定视角图上标注的 2D 归一化坐标 `(u, v)` 或折线笔触通过 `sketch-edit` 反投影到目标网格表面，直接调用 `sculpt_core` 写入非破坏相对 Shape Key（可选绿色变更预览），冻结接地与已确认锚点。
4. **固定机位对比复核**：用 `render_study.py` 或 `blender_arch_viz.py` 在同机位出图，再调用 `compare` 同时检查轮廓 IoU 与双基线可见性（`visual_effect_check.py`）。轮廓仍偏离时仅针对局部区域迭代，不推翻已确认部分。

## 命令入口

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_reference_edit.py -- place-refs refs.json out.blend [--input base.blend]
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_reference_edit.py -- silhouette-mass front.png side.png out.blend --span-x 36 --span-y 22 --max-height 9
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_reference_edit.py -- sketch-edit input.blend sketch_edit.json out.blend --object GEO-Roof_Master [--preview]
python scripts/blender_reference_edit.py compare ref.png cand.png [--baseline-b base_b.png --roi roi.png --level medium]
```

## 约束与边界

- 剪影反推只负责快速生成可编辑初始壳体，无法自动确定背面、室内楼层或结构支点；主体落位后仍需按[原生制作](production.md)补齐实剖、净高与支承复核。
- `compare` 为纯 Python 离线工具，可在无 Blender 环境下直接运行；轮廓 IoU 和像素差仅作为视觉对照证据，不替代尺寸与规范检查。
