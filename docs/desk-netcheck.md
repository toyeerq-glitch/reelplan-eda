# 复核引脚连接和改版差异

从[示例快照](../examples/desk/)重放即可，无需安装 EDA 客户端。到仓库根目录，使用 Python 3.10 或更高版本执行下列命令。

```shell
python -B -m unittest discover -s tests -p test_desk_netcheck.py -v
```

## 先看证据范围

| 快照 | 每份导出的器件引脚 | 有名网络 | IPC 另列的过孔 |
| --- | ---: | ---: | ---: |
| [Airlight555](../examples/desk/airlight.json) | 37 | 10 | 8 |
| [指示板 A1](../examples/desk/indicator.json) | 14 | 6 | 0 |
| [指示板 A2](../examples/desk/indicator-a2.json) | 14 | 6 | 0 |
| [传感板](../examples/desk/sensor.json) | 13 | 4 | 0 |

这四份快照各自的原理图、PCB 与 IPC-D-356A 引脚分组一致。IPC 文件和 PCB 网表由同一 PCB 导出，交叉核对可以发现导出内容差异，无法证明实际铜箔连通、设计意图正确或实板电测合格。物料、飞线和 DRC 另行核对。

```python
from reelplan.files import load_json
from reelplan.desk.netcheck import compare_nets, compare_revisions, compare_ipc_geometry

a = load_json("examples/desk/indicator.json")
b = load_json("examples/desk/indicator-a2.json")
print(compare_nets(a["schNet"], a["pcbNet"], a.get("ipc")))
print(compare_revisions(a["pcbNet"], b["pcbNet"]))
print(compare_ipc_geometry(a["ipc"], b["ipc"]))
```

## 怎样读结果

- `match` 表示受检数据一致。`review` 表示发现需要复查的差异。`unavailable` 表示缺少证据、数据损坏或格式不受支持。请先看状态，再读计数和差异列表。
- `compare_nets` 按位号和脚号的原始字符串定位，保留大小写和前导零。`sch_pcb_status` 表示原理图与 PCB 的核对状态。提供 IPC 原文后再比较 PCB 与 IPC，分项结果在 `ipc` 中，总状态优先报告不可用，其次为待复查。所有差异汇总在 `issues` 中。
- `compare_revisions` 用同一算法核对两版 PCB，端点证据分别标记为 `previous` 和 `current`。`renames` 只列完整成员相同的改名网络。即使网络名称互换，分组仍可一致，需要另核实信号命名和用途。
- 缺脚单列。空字符串表示该脚未分配网络，每个空脚单独处理。有名与空白之间的变化单列。空表、全部为空的网络、重复位号、无效脚号或缺失引脚映射会使该侧不可用。读取 JSON 时用 `load_json` 或 `parse_json` 拒绝重复键，已被其他解析器覆盖的键无法恢复。
- 只在双方都有的引脚中检查拆分和合并。每个改变的网络给出一对反例，`endpoints` 保留两侧赋值。原理图同网、PCB 分开记为 `net_split`，反向记为 `net_merge`。按端点排序后分组，若共有 N 个待处理引脚，时间复杂度为 O(N log N)，辅助空间为 O(N)。

例如，在 **内存副本** 中将 Airlight555 的 PCB 网络 C1.1 从 VLOAD 改成 GND，原理图中的 C1.1 与 C2.1 在 PCB 中分开，C1.1 与 C1.2 在 PCB 中合并。此例专门演示差异证据。测试还用逐对判断复核了 6,400 种四脚组合，并覆盖一万个引脚的单网拆分。

## 两版 IPC 引脚记录

`compare_ipc_geometry` 逐脚核对记录类型、钻径 D、中心坐标 X/Y、尺寸 X/Y、角度 R、A 和 S 代码。保留导出数字串和前导零，空白值记作 `None`，不换算长度或推测焊盘形状。`changes` 每项包含两版的字段值、原始记录和从 1 开始的行号，新增或缺失的引脚单列。正式指示板 A1 与 A2 的 14 个引脚受检字段一致。

解析范围限于样例所见的嘉立创 EDA 固定列 `317` 和 `327` 记录。文件需有版本声明与 `999` 结束记录，两版字段比较还要求都声明 `CUST 0`。缺脚号的 `VIA` 过孔单独计数。遇到重复器件脚、含义未确认的 `N/C`、列错位或不支持的记录类型时停止该项核对。字段顺序可参照 [KiCad 的 IPC-D-356 导出实现](https://docs.kicad.org/doxygen/export__d356_8cpp_source.html#l00391)，这里仅按已验证的嘉立创样例布局取值。

导出日期、时间、记录顺序和网络名不参与引脚字段比较。未比较过孔几何、走线、板框、铺铜或整板图形，不能据此判定两版全部几何相同。
