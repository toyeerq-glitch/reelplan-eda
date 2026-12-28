# 换线尺参考项目与复验依据

**同一批工单，生产顺序完全相同，为什么还能少装一盘？** 先看[三槽案例](../examples/gap.json)。多起点贪心和联合排程都选 P → S → R → Q。首批 P 需要 B、D，下一批 S 需要 D 和连续占两槽的 W。

| 策略 | P 完成后的槽 1、2、3 | 换到 S 时的操作 | 四单装入总数 |
|---|---|---|---:|
| 多起点贪心 | B、D、空 | 卸 B，挪 D 到槽 1，装 W | 6 |
| 联合排程 | B、空、D | 卸 B，D 留在槽 3，装 W | 5 |

差别来自首批 D 的落点。把 [24 种顺序逐一交给原序排槽器](../tests/test_solver.py)，最少仍需 6 次。[独立穷举](../reelplan/oracle.py)检查 83 个合法布局，得到 5 次，恰好等于五种料各装一次的下界。可在仓库根目录运行 `python -m reelplan run examples/gap.json --oracle --out out/gap`，对照 [逐槽推演](solver.md) 和输出的 `comparison.json`。

## 公开项目解决了哪些问题

以下对照依据 2026 年 12 月 28 日核阅的公开说明。装入次数均来自 ReelPlan 自身的同初态测试，未运行其他项目作性能排名。首批计入总数。原位保留计零次，新装或移位各计一次，卸下另列。

- **工程与选料（G1）**　[MakerPnP](https://github.com/MakerPnP/makerpnp/blob/590fc91a59b9ff3ff32dbd371d27c127ba40084f/README.md#variantbuildercli)能处理 EasyEDA Pro 装配变体并优先选用在机物料。[少换一盘](https://github.com/onlywan1/one-less-reel/blob/5696a8f634cf33d97d3ccea19f99cdaffc66ebb5/README.md)按换料费评估替换并派生工程。换线尺按 BOM 原料号排产。[指示灯板副本](../examples/boards/alt/difference.json)仅改 R1 的料号，坐标逐字节相同。两种 0603、1 kΩ 电阻各需 10 件，整板由四种料变五种，原四槽配置无解。
- **排程与槽位（G2）**　[ReelShift](https://github.com/KanadeK/reelshift/blob/a3ad60a568aa7f419a67ddfcaa82d003c4657219/README.md#known-limits)在固定工单顺序、每盘一槽的模型下最小化装入次数。换线尺沿用装入次数这一指标，另考虑重排、预装锁定、分区和连续占宽。[锁中槽](../examples/middle.json)时两个空槽不相邻，换成[锁边槽](../examples/edge.json)的初态后，双槽盘只需装一次。装入数不折算工时或费用。
- **上料复核（G3）**　OpenPnP 有[槽组配置](https://github.com/openpnp/openpnp/wiki/ReferenceSlotAutoFeeder#banks)和[标签识别](https://github.com/openpnp/openpnp/wiki/BlindsFeeder)。换线尺[按工单比对槽号与录入盘码](../examples/four/scans.json)。工单 Q 的第 3 槽应为 A，扫成 B 时定位到 LAB-Q 的 A1 版顶面 R1、R2。[复核测试](../tests/test_scan.py)逐一检查两个位号的坐标。对调 A、C 后料号齐全仍报错槽，漏扫待核，修正后仅 Q 通过。盘码相符无法证明实物装载正确。

## 工程导出和人工小样分开复验

[CLI Skill](https://github.com/easyeda/easyeda-cli-skill/tree/0bbcd31e0903db6b4ca2db35129d8a68fea27bb0) 与 [EPRJ3 Skill](https://github.com/easyeda/easyeda-eprj3-skill/tree/594be6ebd1febc3001fd3aa3787eba7ffbd37b47) 分别用于客户端操作和[示例工程生成](../hardware/README.md)。[导出脚本](../reelplan/eda_export.js)从工程副本读取 BOM 与贴片坐标。[双板工单](../examples/boards/batch.json)预装了电容和 10 kΩ 电阻。先做指示灯板需卸下这盘电阻，到传感器板再装回。先做传感器板可直接复用，总装入从 4 次降至 3 次。两板都有 R1，查料时须限定工单、板号、版次与装配配置。

人工小样用来隔离单一因素。评测思路参考 [skill-creator 的同题基线](https://github.com/anthropics/skills/blob/719bc4d770751e89b8937629f83a2f87bcdef070/skills/skill-creator/SKILL.md)和 [promptfoo-evals 的正反例断言](https://github.com/promptfoo/promptfoo/blob/15b41af8dd509410adedaa17012ab16168fdcf3a/.claude/skills/promptfoo-evals/SKILL.md)。

- [四板案例](../examples/four/batch.json)按原序、单起点贪心、多起点贪心和联合排程分别装入 7、6、5、5 次。[隔单复用](../examples/idle.json)四种策略均为 3 次。中间一单保留闲置的 A 即可，单看相邻需求会多算一次。
- [独立回放（G4）](verification.md)从预装状态重建每一步。边槽案例中，即使快照仍写着 W 已在机，删除装入动作也会在第一步报 `missing_part`。仅改汇总则报 `totals_mismatch`。回放核验动作和计数，最优性另查穷举或下界。

## 许可范围

本仓库 [MIT 许可](../LICENSE)覆盖原创代码与示例。外部工具及资料适用各自许可。ReelShift 采用[自定义 MITNC-1.0](https://github.com/KanadeK/reelshift/blob/a3ad60a568aa7f419a67ddfcaa82d003c4657219/LICENSE)，此处仅对照问题范围，未引入其代码或样例。嘉立创 EDA 客户端及两项官方 Skill 需单独获取，离线复验只用 Python 标准库。
