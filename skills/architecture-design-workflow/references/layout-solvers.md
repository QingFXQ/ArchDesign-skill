# 公建方案与曲面分板求解

从项目平面或模型量取输入，按当前问题选用 `scripts/layout_solvers.py`。四项求解按需加载 SciPy，矢量分区另需 Shapely。坐标和长度用米，面积用平方米。以下示例从 Skill 根目录运行，输入项目尺寸后再用实际平面、剖面和构造复核结果。

```python
import sys

import numpy as np

sys.path.insert(0, "scripts")
from layout_solvers import (
    optimize_hotel_typical_floor,
    optimize_library_acoustic_daylight,
    planarize_pq_shapeop,
    solve_laguerre_power_diagram,
)
```

## 异形基地按面积分区

给出区块锚点和面积目标。优先传入真实场地外轮廓。有洞时可传 Shapely Polygon，只有格网时用样点方格的并集作为场地。面积目标合计等于输入场地面积。检查 `actual_areas` 和有符号的 `area_error`，用 `polygons[i].__geo_interface__` 传递可编辑矢量，保留洞与多片边界。

```python
site = [(0, 0), (10, 0), (10, 6), (5, 6), (5, 10), (0, 10)]
samples = [(x + .5, y + .5) for x in range(10) for y in range(10) if x < 5 or y < 6]
zones = solve_laguerre_power_diagram(
    samples, [(2, 2), (8, 3), (2, 8)], [33, 28, 19], 1.0, site_polygon=site,
)
```

## 酒店标准层排房

先在走道两侧确定可用连续面宽，遇到交通核、设备房或转角时断开为新段。按标准房和豪华房面宽模数、豪华房最小占比组合。返回每间房所在段和起止模数，`start_bay` 含起点，`end_bay` 为下一格。根据平面原点与走道方向放置房间，再核进深、采光和交通。

```python
hotel = optimize_hotel_typical_floor([12, 10], min_deluxe_ratio=0.25, module_m=1.8)
room_positions = hotel["rooms"]
```

## 图书馆采光与声学分区

将采光指标填入规则格网，挑空等排除格设为 `np.nan`。输入各功能格数、等级、采光上下限，也可用 `allowed_masks` 限定可用位置、`daylight_weights` 设置采光偏好。四邻域等级差上限默认为 1。数值等级由项目定义，检视分配图的连续性和实际声学构造。

```python
light = np.array([[3, 3, 3], [3, 0, 3], [3, 3, 3]])
library = optimize_library_acoustic_daylight(
    light, {"reading": 4, "buffer": 4, "stacks": 1},
    {"reading": 0, "buffer": 1, "stacks": 2},
    min_daylight={"reading": 3}, max_daylight={"stacks": 1},
)
```

## PQ 面板平板化

已有四边形分板时，输入原网格、需保持顺直的节点三元组和固定节点。迭代交替将每块面板投影到局部平面，并对共享节点做稀疏全局求解。用 `vertices` 和 `quads` 重建可编辑网格，对照 `quad_planarity_warp_mm`（顶点到拟合平面的最大距离）与 `max_deviation_mm`（对应原顶点的最大位移）。迭代收敛后仍按项目的分板和造型容差验收。[Shape-Up 局部投影与全局求解](https://diglib.eg.org/items/a4c90034-74dc-4bd9-82a9-79c7f77c9ab0)

```python
vertices = [[0, 0, 0], [1, 0, 0.10], [2, 0, 0],
            [0, 1, 0], [1, 1, -0.12], [2, 1, 0]]
panels = planarize_pq_shapeop(
    vertices, [[0, 1, 4, 3], [1, 2, 5, 4]],
    fair_triples=[(0, 1, 2), (3, 4, 5)], fixed_set=[0, 2, 3, 5],
)
```
