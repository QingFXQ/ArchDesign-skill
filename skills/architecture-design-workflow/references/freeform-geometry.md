# 自由曲面：体量生成、建筑级雕刻与构件联动

先用参考图的轮廓、控制截面、支点和关键视角确定主控几何，再生成屋盖及派生构件；保留源模型、控制点和参数。曲线扫掠、截面放样、NURBS、网格与 Geometry Nodes 按几何及后续编辑需要选用，检查截面对应、扭转、自交、接缝和厚度。G0 仅指位置相接，G1 还要求切向一致，G2 还要求曲率连续；视觉平滑或共边不能单独证明后两者。

控制曲线、截面、晶格和基准锚点放在 `Master_Controls`，主体外壳放在 `Hero_Shell`，派生肋架和幕墙按需放在 `Derived_Structure`、`Derived_Facade`，布尔切割体放在 `Cutters`。控制体和切割体按用途隐藏渲染；有联动要求时让派生构件读取同一主曲线或主面。

## 可组合体量与形态批处理

`scripts/blender_massing.py` 将多个连续形态操作合并到单次 Blender 后台调用中，按米制世界坐标运行，支持组合：
- `non_ortho_extrude`（非正交平面挤出/收分/扭转/坡顶）、`multi_section_loft`（多截面放样）、`curve_sweep`（沿路径变截面扫掠）
- `freeform_roof`（自由屋面 + Lattice/SubSurf/Solidify 非破坏堆叠）、`earth_sheltered`（覆土/景观连续壳体）
- `control_mesh`（低面数控制笼 + 折痕属性）、`boolean`（中庭/庭院/入口开洞或体量并集）、`deform`（弯曲/扭转/收分/局部边界平滑）

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_massing.py -- ops.json output.blend [--input base.blend]
```

## 建筑级程序化雕刻

`scripts/sculpt_core.py`（纯 NumPy 核心）与 `scripts/blender_sculpt.py`（Blender 批处理与可选 GUI 辅助）支持世界坐标米制精度的 `grab`、`draw`、`inflate`、`smooth`（Taubin 保体积）、`flatten`、`pinch`、`crease`、`stroke` 及 `mask_region`/`mask_height`。默认关闭对称，避免破坏性重网格，优先写入相对 Shape Key 并严格冻结 `VG_FIXED_GROUND` 等锚点组：

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_sculpt.py -- input.blend sculpt_ops.json output.blend --object GEO-Roof_Master [--preview]
```

后台模式禁止直接调用 Blender GUI Sculpt Mode；需要交互式原生笔刷时，仅在实时 Blender 窗口中调用 `blender_sculpt.apply_gui_sculpt_stroke(...)`。

## 可复现的局部编辑与脊肋联动

`scripts/blender_freeform.py` 保留既有屋盖示例与有界抬升流程（一单位一米）：

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_freeform.py -- build OUTPUT [--span-x ... --span-y ...]
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_freeform.py -- edit INPUT OUTPUT LIFT_M [--object ... --target ... --fixed ... --no-preview]
```

修改另存新 `.blend`；目标组指定影响区域，冻结组优先，相对 Shape Key 保留可编辑改形。预览是单一彩色求值网格替身，仅标实际位移大于 5 mm 的面。干净版用 `--no-preview`，重跑从干净源文件开始。

## 形态与建筑构件自动联动

`scripts/blender_arch_linkage.py` 基于 Geometry Nodes 为主体形态生成自动更新的派生构件，并支持剥离 Solidify 后导出米制表面 OBJ 衔接 `surfacecraft_cli.py --auto-quads` 或 `layout_solvers.py` 的 PQ 分板：
- `roof_ribs`：沿屋面底面生成随形更新的多道肋架阵列
- `diagrid`：基于求值网格自动生成三角/正交网格壳体
- `surface_columns`：通过 GN Raycast 向上追踪屋面底面，屋盖升降时柱高自动更新
- `curtain_wall`：生成随形幕墙龙骨与分割玻璃板块
- `export_surface_obj`：导出单层米制屋面 OBJ 供 SurfaceCraft 拟合

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_arch_linkage.py -- input.blend linkage.json output.blend
```

## 双基线可见性检查

```text
python scripts/visual_effect_check.py BaselineA.png BaselineB.png Edited.png ROI.png --level medium
```

依赖 NumPy 和 Pillow；退出码 0 表示判定可见，2 表示其他判定。正式几何验证使用未着诊断色的图，并结合实际模型与截面判断。
