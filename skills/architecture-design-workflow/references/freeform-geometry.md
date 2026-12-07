# 自由曲面：控制、编辑与复核

先用参考图的轮廓、控制截面、支点和关键视角确定主控几何，再生成屋盖及派生构件；保留源模型、控制点和参数。曲线扫掠、截面放样、NURBS、网格与 Geometry Nodes 按几何及后续编辑需要选用，检查截面对应、扭转、自交、接缝和厚度。G0 仅指位置相接，G1 还要求切向一致，G2 还要求曲率连续；视觉平滑或共边不能单独证明后两者。

控制曲线、截面、晶格和基准锚点放在 `Master_Controls`，主体外壳放在 `Hero_Shell`，派生肋架和幕墙按需放在 `Derived_Structure`、`Derived_Facade`，布尔切割体放在 `Cutters`。控制体和切割体按用途隐藏渲染；有联动要求时让派生构件读取同一主曲线或主面。

## 可复现的局部编辑

`scripts/blender_freeform.py` 提供示例，场景单位约定为一单位一米：

```text
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_freeform.py -- build OUTPUT [--span-x ... --span-y ...]
blender --background --factory-startup --disable-autoexec --python-exit-code 2 --python scripts/blender_freeform.py -- edit INPUT OUTPUT LIFT_M [--object ... --target ... --fixed ... --no-preview]
```

修改另存新 `.blend`；目标组指定影响区域，冻结组优先，接地和锚点先测再固定；相对 Shape Key 保留可编辑的改形。预览是单一彩色求值网格替身，仅标实际位移大于 5 mm 的面，并隐藏原生对象以避免叠面；颜色表示局部位移，不是布尔差量。摘要分列控制顶点和可识别的求值冻结顶点；修改器未保留权重时，求值漂移留空，按对应位置另测。干净版用 `--no-preview`，重跑从干净源文件开始。以固定机位的 `render_study.py` 对照，并复核实际截面、锚点、悬挑和整体轮廓。

示例 5.3.0 实测 18 个控制顶点和 315 个求值接地顶点漂移均为 0 m；端点分别抬升 2 m、降低 1 m；求值网格 3234 顶点、3232 面，非流形、退化和翻转法线均为零。这是该样例的几何结果，不代表一般工程可靠性。固定视角中抬升和下降区域的绿、红色局部可辨，主面过渡连续；侧视可见独立 GN 示例脊肋与变形屋盖分离，它只演示方法，并非跟随屋盖的构造方案，应另行协调。不要把该肋误认作屋盖双层破面。

Blender 5.3.0 样例实测支持 Curve to Mesh 的 `Miter Scale` socket 和 `mod.properties.inputs`；`RibWidth` 从 0.45 改到 0.90 时，实际网格位移 0.225 m。其他版本先做小样验证。

## 双基线可见性检查

```text
python scripts/visual_effect_check.py BaselineA.png BaselineB.png Edited.png ROI.png --level medium
```

依赖 NumPy 和 Pillow；退出码 0 表示判定可见，2 表示其他判定。固定机位、投影与光照，ROI 应覆盖预期变化；正式几何验证使用未着诊断色的图，并结合实际模型与截面判断，像素变化不证明建筑或工程正确。
