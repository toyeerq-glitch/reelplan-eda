# 换线尺 ReelPlan｜目标验收表

工具生态赛道 · #嘉立创EDA AI生态热身赛 · [原始立项目标](goals.md) · [1.1 视频](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html) · [核对台](https://toyeerq-glitch.github.io/reelplan-eda/desk/index.html)

## 1.1 增量验收 · 2026 年 12 月 29 日

仍沿用原有 G1–G4。以下是作者自测结果。读数来自专业版保存的工程副本。生产批量、机台、盘码、扫码及换网故障均属模拟。没有客户试用、产线收益或实物功能结论。

| 目标 | 可执行输入与操作 | 通过条件 | 结果及证据 |
|---|---|---|---|
| G1 取数 | `airlight`，定位 J1、U1 | 15 位号，37 脚，10 个网络。J1 有装配待核和原理图警告 | 通过 · [快照](../examples/desk/airlight.json) · [实操 00:17](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html?t=17.7) |
| G1 需求 | 切换必须板载、允许外置、否定语句 | 板载证据不足时阻断，外置继续索取清单，未知条件保留给人 | 通过 · [需求反例](../tests/test_desk_review.py) |
| G1 连接 | `mismatch` 模拟只改 C1.1 | 拆分、合并各 1 个，交叉对照 IPC 与原摘要，无原始文件写入 | 通过 · [端点方法](desk-netcheck.md) · [实操 01:36](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html?t=96) |
| G1 物料 | 模拟同一原始料号同时表示 10k 和 1k，另模拟手装 J1 漏列 BOM | 冲突双方均待核，手焊说明不能消除缺行 | 通过 · [物料反例](../tests/test_desk_material_guard.py) |
| G1 交付边界 | 「Type-C 充电，必须板载」且选择外置，另测锁料后跟「需要电源」 | 前者阻断，后者保留人工项 | 通过 · [语句反例](../tests/test_desk_need_guard.py) |
| G1 不完整资料 | 纯表导入删除 J1 行、基准网表为空、PCB 分组内含 Netlist Error | 手焊不可消除缺行，空网表或分组错误均阻断并暂停试算 | 通过 · [纯表与空网表](../tests/test_desk_partial.py) · [分组检查](../tests/test_desk_grouped_drc.py) |
| G1 异常分级 | 仅一份坏网表，或严重度 `critical` 的分组内仅有提示 | 拦截已提交的无效输入，缺失的一侧单列待问。子项提示不消除父级阻断 | 通过 · [输入区分](../tests/test_desk_partial.py) · [父子分级](../tests/test_desk_grouped_drc.py) |
| G2 用量和容量 | `indicator`、`sensor`、`change` | 前两例可排。A2 同坐标仅 R1 换料，4 槽不足，5 槽可重排 | 通过 · [双版输入](../examples/desk/) · [实操 01:15](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html?t=75.6) |
| G2 基准版 | 基准版尚有飞线，或新版新增手焊位号 | 基准版仍提示阻断。允许两版分别设置单列工序，不忽略无效位号 | 通过 · [分版测试](../tests/test_desk_baseline.py) |
| G3 历史追溯 | [两板旧单](../examples/desk/order.json)与前后版 | 定位工单 I 第 2 步第 3 槽，查到 I-01、I-02，只列 R1 改料，R2 未改 | 通过 · [逐位号和错配测试](../tests/test_desk_orders.py) |
| G3 最新轮次 | 两版表格一致，工单 I 最近一轮错料、漏扫或补扫 | 分别阻断、待核、恢复旧单记录。自选未绑定扫码拒收 | 通过 · [扫码反例](../tests/test_desk_order_guard.py) · [绑定实跑](../tests/test_desk_bridge.py) |
| G4 旧动作复验 | `change --slots 5` | 新方案可排，回放同参数下生成的基准动作报 `missing_part`。旧四槽机台保留原记录 | 通过 · [实操 01:25](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html?t=85) |
| 独立网页试算 | 2 版 × 7 种板数 × 4 种槽数 × 3 种扫码 | 168 组用量、容量、旧料覆盖、扫码与 Python 一致。六种视口检查摘要和交互，另核对下载内容 | 通过 · [试算](https://toyeerq-glitch.github.io/reelplan-eda/desk/try.html) · [对照脚本](../tools/check_lab.py) |
| 可选模型 | `tools/check_desk.py` | 3 份本地草稿的编号全覆盖，原记录重算一致，遗漏料号主题的失败样例仍被拒绝 | 通过 · [正反例](../evidence/desk/) · [范围与时长](desk.md#模型边界) |
| 旧版回归 | `tools/check_demo.py` 与 `tools/check_models.py` | 6 页重算、11 份向量重算均一致 | 通过 · [1.1 检索重测](models.md) |

[完整命令、返回值和限制](desk.md#可重跑的验收案例) · [审查记录](desk-review.md) · [三份工程复采](../evidence/desk/recapture-final.json)。239 项标准库回归测试含核对台 109 项。另有 [浏览器端到端测试](../tools/check_desk_ui.py)，可自行安装 Playwright 和 Chromium 后执行。云端 DeepSeek 的请求结构、拒绝路径以模拟传输测试，未计作云端实测。

**复验入口**　Python 3.10+ 运行 `python -X utf8 tools/check_all.py`，也可用 [Windows 启动文件](../verify-reelplan.cmd)。本轮在 Windows 的 Python 3.11 和 3.14 分别验收。网页交互额外使用 Playwright 和 Chromium，执行 `python tools/check_desk_ui.py` 及 `python tools/check_lab.py`，可用 `--browser` 指定本机 Chromium 可执行文件。

## 1.0 原交件验收记录

下文的版本、测试数和视频时间均指 [1.0.0 归档](https://github.com/toyeerq-glitch/reelplan-eda/tree/v1.0.0)，便于对照。重跑该版请使用对应标签。

工具生态赛道 · #嘉立创EDA AI生态热身赛 · 2026 年 12 月 28 日 · v1.0.0 · [核心提交 ff7c0a7](https://github.com/toyeerq-glitch/reelplan-eda/commit/ff7c0a7903760cbd9696b0e95d645cdac8e618a2)

[立项目标](goals.md) · [开发前验收基线](baseline.md) · [演示与复验](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html) · [模型记录](models.md)

**自测结论**　G1–G4 在下列输入与约束下均达到预期。两份自绘工程的 BOM 和贴片坐标由嘉立创 EDA 专业版实际导出。批量、机台、盘码和扫码记录均为模拟输入。其余案例为手工构造或程序生成，未在产线上测量工时、费用或良率。

## 视频与证据索引

| 目标 | 实操片段 | 直接体验 |
|---|---|---|
| G1 | [00:11 两份工程与 CLI 导出](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=11) · [01:21 单改 R1](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=81) | [改料后重新排程](https://toyeerq-glitch.github.io/reelplan-eda/demo/changed.html) |
| G2 | [00:46 预装盘复用](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=46) · [01:33 四单](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=93) · [01:47 同序少装一盘](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=107) | [宽盘](https://toyeerq-glitch.github.io/reelplan-eda/demo/gap.html) · [锁中槽](https://toyeerq-glitch.github.io/reelplan-eda/demo/middle.html) · [锁边槽](https://toyeerq-glitch.github.io/reelplan-eda/demo/edge.html) |
| G3 | [01:01 盘码回查](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=61) · [02:21 交接复查](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=141) | [双板](https://toyeerq-glitch.github.io/reelplan-eda/demo/boards.html) · [四工单](https://toyeerq-glitch.github.io/reelplan-eda/demo/four.html) |
| G4 | [02:35 独立回放与删项反例](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=155) | [命令和输出](../evidence/terminal.json#L763-L788) |
| 可选 | [02:56 手册建议的采纳与拒绝](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=176) | [三次查询实录](../evidence/guide.json) |

## 快速复验

在仓库根目录使用 Python 3.10 及以上版本，离线复验仅需标准库。每次选用新输出目录，后续命令沿用相同路径。

```console
python -X utf8 -m reelplan --version
python -X utf8 tools/walkthrough.py --out out/demo
```

预期显示 1.0.0，演示脚本退出码为 0，包含对预期失败的检查。打开 `out/demo/walkthrough.json` 和各案例的 `report.html`，对照[实录](../evidence/terminal.json#L678-L761)。下文逐条执行时，标出的非零退出码是相应负例的通过条件。

## G1　工程取数与逐位号核对

| 输入 | 通过标准 | 实测与直接证据 |
|---|---|---|
| [指示灯 RP-I、传感器转接板 RP-S](../hardware/README.md)，均为 A1 / STD / Top，各 10 板 | 原工程不变。逐位号对照[人工清单](../examples/boards/expected.json)中的料号、坐标、角度和手焊排除项 | [两套 BOM 和坐标表](../evidence/live-export.json#L4-L53)与仓库快照逐字节一致。I 应贴 5 个，排除 J1。S 应贴 4 个，排除 J1、J2。[合计应贴 9、排除 3、待核 0](../evidence/terminal.json#L68-L75) |
| RP-I 副本仅将 R1 从 `RP-R0603-1K` 改为 `RP-R0603-1K-ALT` | 仅 R1 需求变化，R2 和坐标不变，不合并同阻值料号 | [原料号的 20 件拆为两种各 10 件](../evidence/live-export.json#L233-L288)，BOM 从 4 行增至 5 行。5 种料放不进 4 槽，[退出码 3](../evidence/terminal.json#L198-L258) |
| 删料号列、留空料号、缺 R2 坐标、重复或冲突记录 | 给出原因，阻止排程 | [输入断言](../tests/test_ingest.py)均通过，重复位号的[命令行测试](../tests/test_workflow.py#L114-L123)退出码为 2，未生成计划 |
| 同板号、版次与配置，模拟拆单后改动 R1 坐标和角度 | 指向两单的同一位号和原始行号，阻止排程。相差整圈的角度可通过 | [两项拆单测试](../tests/test_ingest.py)通过，[冲突用例实测](../evidence/quality.json#L56) |

```console
python -X utf8 -m reelplan run examples/boards/batch.json --scans examples/boards/scans.json --require-all --oracle --out out/boards
python -X utf8 -B -m unittest discover -s tests -p test_eda.py -v
python -X utf8 -B -m unittest discover -s tests -p test_ingest.py -v
python -X utf8 -m reelplan run examples/boards/alt/batch.json --oracle --out out/changed
```

以上读取随附导出。要复现取数和改料操作，按[客户端实操步骤](eda.md)打开工程副本。实测为 Windows、专业版 4.1.140.8cc86230，板号、版次、配置由导出者指定。

## G2　联合安排工单顺序和槽位

单机、料量充足、工单可重排且不可拆分。各策略使用同一初态。计入首批，原位保留计 0 次，装入或移位每盘计 1 次，卸下另列，末尾不强制清空。各工单须恰好执行一次，锁槽不动、占位不重叠，小例的可行性和最少装入数须与独立穷举一致。

| 输入与预期 | 原序 | 单起点贪心 | 多起点贪心 | 联合 | 独立核验与实测 |
|---|---:|---:|---:|---:|---|
| [双板](../examples/boards/batch.json)先做 S 可复用预装盘 | 4 | 4 | 3 | 3 | [穷举最少 3 次](../evidence/live-export.json#L55-L84)，S → I，与多起点打平 |
| [四工单](../examples/four/batch.json)锁定 L，另需 AB、AC、BD、CE，A 至 E 至少各装一次 | 7 | 6 | 5 | 5 | [穷举 24 种顺序](../evidence/live-export.json#L85-L115)，R → P → Q → S 达到下界 5 |
| [相同顺序下预留双槽](../examples/gap.json)供 W 使用 | 6 | 6 | 6 | 5 | [多起点与联合均为 P → S → R → Q](../tests/test_solver.py#L179-L197)，首批 D 放槽 3 可保留，较放槽 2 少装一次 |
| [中槽锁定](../examples/middle.json)应无解，[边槽锁定](../examples/edge.json)应可行 | 无解 / 1 | 无解 / 1 | 无解 / 1 | 无解 / 1 | [前者退出码 3，后者为 0](../evidence/live-export.json#L149-L204)，W 占槽 2、3 只装一次 |

再查[隔单复用](../examples/idle.json)。AB → BC → AB 时，中间保留 A，预期原序与联合打平。[两者均装入 3 次、卸下 0 次](../tests/test_solver.py#L151-L163)，[测试通过](../evidence/quality.json#L101)。

```console
python -X utf8 -m reelplan run examples/idle.json --oracle --out out/idle
python -X utf8 -m reelplan run examples/gap.json --oracle --out out/gap
```

逐批查看 `actions.csv`、`comparison.json` 和 `oracle.json`。搜索预算耗尽时，按[状态断言](../tests/test_solver.py#L332-L352)区分已有可行解与未决，不能据此宣称最优或无解。

## G3　上料复核与追溯

输入[四轮模拟扫码](../examples/four/scans.json)。工单 Q 对应 LAB-Q / A1 / STD / Top，槽 1、2、3 应为 L、C、A。复验时核对 `checks.json` 的历史记录和[逐项断言](../tests/test_scan.py#L26-L92)。

| 输入 | 通过标准 | [实测结果](../evidence/terminal.json#L260-L375) |
|---|---|---|
| Q-01 槽 3 读到同封装 TR-B | 拦截，限于当前板的受影响位号 | `blocked`，定位 R1 (5.5, 6) mm、R2 (5.5, 12) mm |
| Q-02 对调槽 2、3 | 即使物料集合正确也应拦截 | `blocked`，两槽均报错，涉及 C1、R1、R2 |
| Q-03 漏扫槽 2 | 保持待核 | `pending`，C1 缺少扫码依据 |
| Q-04 纠正 | 保留前三轮，仅 Q 通过 | `passed`，R、P、S 未扫。要求全单覆盖时[退出码 1](../evidence/terminal.json#L477-L487) |
| 同一轮先写 `--read 3=TR-B`，另写 `--read 1=TR-L 2=TR-C 3=TR-A` | 保留全部读数，不能用末段覆盖错料 | [重复选项测试](../tests/test_workflow.py#L151-L169)拦截首轮，完整新一轮可通过。[实测](../evidence/quality.json#L137) |

```console
python -X utf8 -m reelplan run examples/four/batch.json --scans examples/four/scans.json --require-all --out out/cover
python -X utf8 -m reelplan verify out/cover
```

第二条返回 [`ok: true`](../evidence/terminal.json#L490-L537) 仅表明存档可复核，原结果仍为 `all_jobs_scanned_ok: false`。G1 双板例的[两单末轮均通过](../evidence/terminal.json#L112-L196)。本次记录未绑定计划摘要（`unbound`），只核对输入标识，未验证实物或控制设备。

## G4　独立回放与首处失败定位

先运行快速复验，再用[独立脚本](../reelplan/replay.py)从机台初态执行动作单。脚本不调用求解器，复核可行性和计数，最优性另由 G2 验证。

```console
python -X utf8 reelplan/replay.py out/demo/four/problem.json out/demo/four/plan.json
python -X utf8 reelplan/replay.py out/demo/four/problem.json out/demo/tampered/plan.json
python -X utf8 -B -m unittest discover -s tests -p test_replay.py -v
```

| 输入 | 通过标准 | 实测与直接证据 |
|---|---|---|
| 四工单原单 | 核对工单完整性、物料覆盖、锁槽及占位，独立重算 | [退出码 0](../evidence/terminal.json#L763-L774)，首批 2 次，后续 3 次，共装入 5 次，卸下 3 次 |
| 副本删去 Q 槽 2 的装入动作 | 拒绝并指出首个出错步骤、工单和缺料 | [退出码 1](../evidence/terminal.json#L775-L788)，第 3 步 Q，`missing_part`，缺 C |
| 伪改汇总、重复工单、移动锁定盘、占位冲突 | 均应拒绝，汇总错误须返回重算值 | [12 项回放测试](../tests/test_replay.py)[全部通过](../evidence/quality.json#L72-L83)，汇总错误报 `totals_mismatch` |

## 回归测试与两套独立核验

```console
python -X utf8 -B -m unittest discover -s tests -v
python -X utf8 -B tools/crosscheck.py --seed 0 --cases 3000
python -X utf8 -B tools/crosscheck.py --seed 20261228 --cases 100
python -X utf8 -B tools/bank_check.py --seed 92213 --cases 8000
```

- **回归测试**　在 [Python 3.14.4](../evidence/quality.json#L144) 和 [3.11.9](../evidence/quality.json#L288) 上分别运行第一条命令，同一套 130 项测试各通过 130 项。后三条实测使用 3.14.4。
- **3,100 例**　[枚举工单排列与相邻布局](../reelplan/oracle.py)，[两批实测](../evidence/quality.json#L293-L386)中联合方案与穷举一致，2,314 例最优、786 例无解。四种策略共 9,256 份可行计划通过回放。
- **8,000 例**　[另一套检查](../tools/bank_check.py)以完成工单集合和整机布局做动态规划。[实测](../evidence/quality.json#L387-L419)中 6,040 例最优且回放通过，1,960 例无解，与联合方案全部一致。
- **19,184 次删项**　对第二组可行计划的每个非空类别，分别从原单副本随机删除一项。装入 4,545 次、卸下 2,630 次、保留 5,969 次、步骤末布局 6,040 次。全部被拒绝且定位到正确步骤和工单。此数为删项试验次数，均来自生成的小例，不能推算真实产线的检出率。
