# 复验换料动作和最少装入次数

从仓库根目录运行，使用 Python 3.10 以上的标准库。先看[数据接口](contract.md)和[手算基线](baseline.md)。回放回答“按这张动作单操作是否合规、算了几次”。穷举回答“同一初态下最少需要几次”。

## G4　单独回放

用边槽锁定例生成记录。已有需求和计划时，直接执行第二条命令。可将 [replay.py](../reelplan/replay.py) 单独复制到另一目录执行，它无需安装 ReelPlan。

```console
python -m reelplan run examples/edge.json --out out/edge --oracle
python reelplan/replay.py out/edge/problem.json out/edge/plan.json
```

此例首批给 W 装入一次，跨两槽，卸下零次。返回 JSON 中 `ok` 为 true，`code` 为 `ok`，`totals.loads` 为 1。退出码 0 表示动作和计数通过，1 表示需求或计划不合规，2 表示命令、文件或 JSON 读取失败。文件按 UTF-8 读取，允许 BOM，拒绝重复键和非有限数。

可在新文件上只删去 W 的装入动作，保留原来的快照和汇总。

```console
python -c "import json,pathlib; d=pathlib.Path('out/edge'); p=json.loads((d/'plan.json').read_text(encoding='utf-8')); p['steps'][0]['load'].clear(); (d/'missing.json').write_text(json.dumps(p),encoding='utf-8')"
python reelplan/replay.py out/edge/problem.json out/edge/missing.json
```

应在第 1 步工单 Z 返回 `missing_part`。若只将原计划的 `totals.loads` 改为 0，返回 `totals_mismatch`，重算结果仍为 1。更多反例见[回放测试](../tests/test_replay.py)。

| 检查顺序 | 依据 | 常见失败码 |
|---|---|---|
| 需求与初态 | 检查盘码、料号、正整数、唯一工单和预装位置 | `invalid_problem` |
| 工单与卸料 | 每单一次，按当前起始槽卸料，锁定盘不得卸下 | `duplicate_job`、`wrong_unload`、`locked` |
| 保留与装入 | 核实全部保留盘，检查起点、连续宽度、分区、锁槽和重复占位 | `keep_mismatch`、`cross_break`、`overlap`、`duplicate_part` |
| 工单完工 | 按实际操作查缺料，再核对完整快照 | `missing_part`、`after_mismatch` |
| 收尾 | 检查遗漏工单，逐项复算五个计数 | `missing_job`、`totals_mismatch` |

`step` 从 1 开始。缺工单时指向清单结束后的下一步，`job` 为按输入顺序首个仍未执行的工单。整份文件或汇总错误的 `step` 和 `job` 为空。中途失败时不提供全程计数。首批不计换料批次，后续即使只卸不装也计一个换料批次。预装盘原位保留计零次，同一步卸下再原位装入会被拒绝。

回放只接受 `feasible` 或 `optimal` 的可执行计划。有 `lower_bound` 时只检查其为非负整数且不超过重算成本。回放通过不能证明策略名称、最优性或下界的数学依据，也不能核实实物、库存和现场操作。

## G2　微型真值穷举

[oracle.py](../reelplan/oracle.py) 独立读取机台与工单，不调用排程器或回放器。

1. 每种可换料选择缺席或一个合法起点，锁定盘只能原位保留。遍历笛卡尔积，按实体槽号排除重叠，保留所有可行布局，包括暂时不用的料盘。若某单没有任何兼容布局，判不可行。
2. 遍历工单的全部排列。从预装状态开始，对每一单检查所有相邻布局对。一个布局是若干个“料号、起始槽”对的集合。由 X 到 Y，卸掉 X 中独有的项，再装入 Y 中独有的项。两布局均合法且包含全部锁定盘，这条转移必能执行，成本为 `len(Y - X)`。移位计一次，宽盘计一次。
3. 对给定顺序，到达同一步同一布局后，未来可选动作和成本只取决于该布局。故对每个布局保存到达它的最小前缀成本即可。每条转移都考察，末端不清空。在所有完整排列中取最小值，平局保留先遇到的顺序。

预算单位为位置组合数 `assignments` 加转移数 `transitions`。冲突组合也占一次预算。`layouts` 为无重叠布局数，`orders` 为查完的完整排列数。默认预算 2,000,000，规模上限为 12 槽、12 种料、7 张工单，最多保留 20,000 个布局。触及限制而未完成时返回 `unknown`，不把部分结果当成最优值或无解证据。非法输入抛出 `ValueError`。

手算 A 有 5 种可换料，每种有缺席或 3 个起点，共 1,024 组。锁槽和占位检查后剩 31 个合法布局。每单兼容 2 个布局，24 个排列各查 2 + 3 × 4 次转移，共 336 次。预算 1,359 返回未决，1,360 完整穷举，最少装入 5 次。另在[穷举测试](../tests/test_oracle.py)手列双槽物理状态，直接比较 196 种初态与约束、每种 49 组工单需求的所有两步路径。9,604 例中 1,828 可行、7,776 无解。

## 固定种子交叉测试

```console
python -m unittest discover -s tests -p test_replay.py -v
python -m unittest discover -s tests -p test_oracle.py -v
python -B tools/crosscheck.py --seed 20261228 --cases 100 --output out/check.json
python -B tools/crosscheck.py --seed 0 --cases 3000
```

[交叉工具](../tools/crosscheck.py) 每例将种子递增 1。三类输入交替生成，分别是全部使用单槽料、从合法布局中选取每单用料、直接抽取需求且允许无解。每例至多 4 工单、3 个可变槽、5 种可换料，另可有锁定盘。每策略预算 200,000，穷举预算 2,000,000。

工具逐份回放可执行动作单。联合排程的状态和成本须与穷举一致，其他策略若宣称最优也须匹配。下界不能高于穷举真值，原序及固定起点也要符合约定。微型集出现未决或不一致即报失败并列出种子。可用该种子加 `--cases 1` 单独复现。`--output` 保存输入、逐例结果、失败原因和失败方案，省略时只打印汇总及异常。

2026 年 12 月 28 日在 Python 3.14.4 下的开发实测如下。子进程计时含解释器启动和终端汇总，不含 `--output` 写盘。两组均无未决、无差异。耗时仅用于估算本机复验时间。

| 起始种子 | 样本 | 联合排程与穷举均为最优 | 均无解 | 四策略回放通过 | 耗时 |
|---|---:|---:|---:|---:|---:|
| 20261228 | 100 | 73 | 27 | 292 | 0.677 秒 |
| 0 | 3,000 | 2,241 | 759 | 8,964 | 24.620 秒 |

首组含 57 例多槽料、21 例分区、50 例起点限制、43 例锁定和 66 例可移动预装，类别可重叠。无解样本没有可执行计划，不计入回放通过数。随机样本仅核查这些输入，不能据此推断任意规模的最优性。
