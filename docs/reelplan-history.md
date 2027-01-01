# 换线尺 ReelPlan · 历史版本

这里保留两次早期演示、操作说明与原始验收结果。返回 [EdgeDesk 主页](../README.md) 可查看新手 PCB 助教和三份教学工程。

**一台贴片机接连做几款板，先做哪一单？如果第三槽扫错一盘，哪些板、哪些位号要复查？**

换线尺从嘉立创 EDA 专业版的 BOM 与贴片坐标出发，保留原始料号，联合安排工单顺序和供料器槽位。交付给现场的是逐槽动作单、能点回原表的中文报告，以及能脱离排程器运行的回放脚本。

[免安装试算第 3 槽](https://toyeerq-glitch.github.io/reelplan-eda/desk/try.html)　·　[1.1 版 117 秒演示](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html)　·　[原版演示视频](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html)　·　[目标验收表](acceptance.md)　·　[两份 EDA 工程](../hardware/README.md)　·　[模型实测](models.md)　·　[复核 Skill](../skills/reelplan/SKILL.md)

工具生态赛道　#嘉立创EDA AI生态热身赛

[![观看演示视频。两块示例板、错料追溯、同序宽盘对照及删项回放](media/poster.jpg)](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html)

[00:11 从工程导出](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=11) · [01:01 同封装错料](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=61) · [01:21 只改 R1](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=81) · [01:47 同序少装一盘](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=107) · [02:35 独立回放](https://toyeerq-glitch.github.io/reelplan-eda/reelplan.html?t=155) · [视频文件](media/demo.mp4) · [中文字幕](media/demo.vtt)

## 1.1 工程核对台

**第 3 槽明明已经扫对，改完 R1 为什么还要查？** 原来 R1 和 R2 共用一盘。A2 只改了 R1，坐标表和 14 个引脚的网络分组都没变。按旧单备料，10 块板就会缺 10 颗新料。核对台从工程版本追到旧工单和每次扫码，分开列出换料的 R1 和保留原料的 R2。

[打开五份交互记录](https://toyeerq-glitch.github.io/reelplan-eda/desk/index.html)　·　[1 分 57 秒工程核对台演示](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html)　·　[完整复验与模型设置](desk.md)　·　[原版归档](https://github.com/toyeerq-glitch/reelplan-eda/releases/tag/v1.0.0)

[![工程核对台，读入 555 呼吸灯并检查 Type-C 交付要求](media/desk-poster.jpg)](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html)

**试一次。** 打开[第 3 槽试算](https://toyeerq-glitch.github.io/reelplan-eda/desk/try.html)，保持扫码 I-02，把板数改为 17，再把 4 槽改为 5 槽。你会看到机台容量够了，旧单仍然缺 17 颗新料。[两版原表和工单](../examples/desk/)在浏览器本地计算，输入和结果可下载。[168 组交叉检查](../tools/check_lab.py)覆盖改料、错扫、漏扫和不同板数。

在源码根目录使用 Python 3.10+。Windows 可双击 [start-desk.cmd](../start-desk.cmd)，也可运行下方第一行打开本机网页。第二行是命令行反例，**预期退出 3**。第三行重算同一份反例，**预期退出 0**。

```console
python -X utf8 -m reelplan.desk serve --picker
python -X utf8 -m reelplan.desk check --sample change --out out/desk-check
python -X utf8 -m reelplan.desk verify --sample change --report out/desk-check/review.json
```

| 角色 | 一分钟内可核实的问题 |
|---|---|
| 跟单 | [555 充电需求](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html?t=17.7) · 选择 J1，查看两张表第 8 行。要求必须板载和允许外置，会得到不同的追问。 |
| 工程 | [只改 R1](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html?t=54.4) · 比较版次、料号、连接分组、IPC 引脚字段。另有模拟 C1 换网的反例。 |
| 生产 | [第 3 槽的旧记录](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html?t=64.7) · 改成 5 槽可以重新排，旧动作单仍会报 `missing_part`。 |

材料来自嘉立创 EDA 专业版实际导出。机台、板数、扫码与模拟换网是示例输入。555 是报名练习的核对样本。免安装试算可改板数、槽数、版本和扫码轮次。导入自己的工程或起草追问要启动本机服务。无需模型即可核对。可选本机 DeepSeek 或自行配置云端密钥，只有匿名问题类别会提交给模型，**草稿不参与核对结论**。

## 先看同一顺序为什么能少装一盘

[在线切换两步](https://toyeerq-glitch.github.io/reelplan-eda/#experiment) 或 [查看四步完整报告](https://toyeerq-glitch.github.io/reelplan-eda/demo/gap.html)。三槽机初态全空。两种策略都选 P → S → R → Q。P 用 B、D，下一单 S 要保留 D，再装一只占两个相邻槽的宽盘 W。

| 策略 | P 完成后的槽 1、2、3 | S 完成后的槽 1、2、3 | 换到 S 时 | 四单总装入 |
|---|---|---|---|---:|
| 多起点贪心 | B　D　空 | D　W　W | 卸 B，把 D 挪到槽 1，装 W | 6 |
| 联合排程 | B　空　D | W　W　D | 卸 B，D 原位保留，装 W | **5** |

两个 W 表示同一只宽盘。首批计入，保留计零次，移位计一次装入，卸下另计。即便把 24 种工单顺序逐一交给原序排槽器，最少仍要 6 次。[独立穷举](../reelplan/oracle.py)允许改变槽位后得到 5 次。[逐槽推演与策略边界](solver.md)

## 安装与快速复验

1. [下载源码 ZIP](https://github.com/toyeerq-glitch/reelplan-eda/archive/refs/heads/main.zip) 并解压，或运行 `git clone https://github.com/toyeerq-glitch/reelplan-eda.git`。进入含 `reelplan/`、`tools/` 和 `examples/` 的根目录。
2. 安装 Python 3.10 或更新版本。离线演示只用标准库，无须账号、密钥、模型、EDA 客户端或实体设备。Windows 可将下方 `python` 换成 `py -3`。
3. 运行两条命令。请选择尚不存在的输出目录，重复演示时把 `out/demo` 换成新路径。

```console
python -X utf8 -m reelplan --version
python -X utf8 tools/walkthrough.py --out out/demo
```

当前主分支预期显示 `ReelPlan 1.1.0`。第二条命令退出 0，生成 `out/demo/walkthrough.json` 和五份可双击打开、可打印的离线报告。脚本也会检查应失败的案例，若负例意外通过，演示会报错。

**试着查一盘错料。** 打开 [双板报告](https://toyeerq-glitch.github.io/reelplan-eda/demo/boards.html) 或本地 `out/demo/boards/report.html`，点“上料复核” → “I-01” → “R1”。同为 0603，槽 3 应为 `R-1K` 却读到 `R-10K`。可以查到 RP-I / A1 / STD 顶面 R1、R2 的毫米坐标和 BOM、贴片表原始行。切到 I-02 可见更正结果，历史记录保留。RP-S 上同名的 R1 独立核对。

如果希望在其他目录运行命令，可选用虚拟环境执行 `python -m pip install .`，安装后运行 `reelplan --help`。示例、工程与复验脚本随源码分发。

## 单独运行案例

下列各行都能从仓库根目录独立运行。第 4、6、7 行故意提供反例，分别应返回 **3、3、1**。

```console
python -X utf8 -m reelplan run examples/boards/batch.json --oracle --scans examples/boards/scans.json --require-all --out out/boards
python -X utf8 -m reelplan run examples/four/batch.json --oracle --scans examples/four/scans.json --out out/four
python -X utf8 -m reelplan run examples/gap.json --oracle --out out/gap
python -X utf8 -m reelplan run examples/middle.json --oracle --out out/middle
python -X utf8 -m reelplan run examples/edge.json --oracle --out out/edge
python -X utf8 -m reelplan run examples/boards/alt/batch.json --oracle --out out/changed
python -X utf8 -m reelplan run examples/four/batch.json --scans examples/four/scans.json --require-all --out out/cover
```

| 输入与报告 | 预期结果 | 退出码 |
|---|---|---:|
| 1 · [双板](https://toyeerq-glitch.github.io/reelplan-eda/demo/boards.html) | 应贴 9 个位号，手焊排除 3 个。两单各 10 板。先做 S 再做 I，装入由 4 次降到 3 次，两单末轮标识都通过 | 0 |
| 2 · [四工单](https://toyeerq-glitch.github.io/reelplan-eda/demo/four.html) | 应贴 13 个，排除 R3。原序、单起点、多起点、联合分别装入 7、6、5、5 次。R → P → Q → S 达到下界。Q 四轮依次为错料、对调、漏扫、纠正 | 0 |
| 3 · [双槽宽盘](https://toyeerq-glitch.github.io/reelplan-eda/demo/gap.html) | 同序对照，三种基线均为 6，联合为 5 | 0 |
| 4 · [锁中槽](https://toyeerq-glitch.github.io/reelplan-eda/demo/middle.html) | 两头空位不相邻，已证不可行，无可执行动作单 | 3 |
| 5 · [锁边槽](https://toyeerq-glitch.github.io/reelplan-eda/demo/edge.html) | W 占槽 2、3，装入一次 | 0 |
| 6 · [仅改 R1](https://toyeerq-glitch.github.io/reelplan-eda/demo/changed.html) | 改用另一内部料号，阻值和坐标相同。原四槽机容不下五种料 | 3 |
| 7 · 全批交接 | 和第 2 行使用相同的扫码记录，仅 Q 末轮通过，R、P、S 未扫 | 1 |

`actions.csv` 给出逐槽动作，`comparison.json` 保留四种方案。`checks.json` 中的 `latest`、`unscanned` 与 `all_jobs_ok` 区分已扫工单与全批。现场录入应通过 `record` 绑定需求和计划摘要，复核时加 `--require-all --require-bound`。随附模拟数据未绑定，强制绑定应返回 2。[输入格式、复查命令和退出码](input.md)

## 动作单能否独立复验

先运行快速复验，再执行以下命令。

```console
python -X utf8 -m reelplan verify out/demo/four
python -X utf8 reelplan/replay.py out/demo/four/problem.json out/demo/four/plan.json
python -X utf8 reelplan/replay.py out/demo/four/problem.json out/demo/tampered/plan.json
```

- `verify` 复核记录、摘要、动作、扫码和报告。它退出 0 说明记录可复核。原始判定在返回的 `exit` 字段，未扫工单不会因此通过。
- [独立脚本](../reelplan/replay.py)只读取需求与动作单。原单装入 5 次、卸下 3 次。副本删除必要装料后应退出 1，在第 3 步工单 Q 报 `missing_part`，缺 C。回放核对可行性和计数，最优性另查下界和穷举。

## 复跑工程、测试和模型

**一键离线复验**　在 Windows 双击 [verify-reelplan.cmd](../verify-reelplan.cmd)，或执行 `python -X utf8 tools/check_all.py`。它会依次运行下方四组检查，失败时停在对应环节。验收使用随库工程导出和模型记录，不调用 EDA 或云端模型。浏览器实测另见[核对台用法](desk.md#从旧工单查到新料号)。

| 想核实的内容 | 入口与实测证据 |
|---|---|
| G1　从专业版提取制造表 | [CLI 实操和 R1 改料实验](eda.md) · [原始导出](../examples/boards/) · [导出与差异记录](../evidence/live-export.json) |
| G2　策略、预算与反例 | [接口约定](contract.md) · [求解原理](solver.md) · [手算基线](baseline.md) |
| G3　错料、错槽与漏扫 | [扫码复查](input.md) · [命令行记录](../evidence/terminal.json) · [反例测试](../tests/test_scan.py) |
| G4　回放与穷举 | [独立核验说明](verification.md) · [测试与交叉检查](../evidence/quality.json) |
| 代码助手与本地模型 | [提示词与判定标准](prompts.md) · [可复用技能](../skills/reelplan/SKILL.md) · [逐模型样例、版本与命令](models.md) · [采纳和拒绝记录](../evidence/guide.json) |

```console
python -X utf8 -B -m unittest discover -s tests
python -X utf8 -B tools/check_demo.py
python -X utf8 -B tools/check_models.py
python -X utf8 -B tools/check_desk.py
```

预期通过 239 项回归测试，六份换线报告和五份核对记录与重新生成的网页逐字节一致，11 份模型记录能从随附向量离线重算。两套独立核验还覆盖 3,100 和 8,000 个生成小例，后者的 19,184 次删项均被拒绝并定位。比较范围、种子和复跑命令见[目标验收表](acceptance.md)。

原有手册检索与新版追问分开验证。程序先重做核验，再结合本机模型向量和词项选择章节。建议与已核实事实不符时拒绝采纳。11 份权重均通过 15 道标准题，额外的 10 道独立问题各通过 6–9 道。[生成式追问](desk.md#模型边界)只计入实跑过的本地权重。[失败记录](../evidence/model-pilots.json)也已保留。模型不参与排程、扫码判定或设备操作。

## 使用边界与来源

- 单机、每种料号一盘且余量充足，工单可重排。机台预装、锁槽、盘码、占宽与批量需自行核实。预算不足时可以只得到可行解或未决结果。
- 指示灯板与传感器转接板是为本项目自绘的示例工程，制造数据由专业版 4.1.140 实际导出。未制板或上产线。内部料号、机台和扫码为示例。盘码相符仍须核实实物、极性和余量。装入数不能换算为实测工时、费用或良率。
- 两段视频由终端日志、工程核对台与离线报告的实际运行画面剪辑，压缩了等待时间，使用 [Kokoro v1.1 zh](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) 合成普通话配音。
- 开发使用 Codex，Claude Code 接入 DeepSeek 参与反例审查。工程工作参考嘉立创 EDA 官方 [CLI Skill](https://github.com/easyeda/easyeda-cli-skill) 和 [EPRJ3 Skill](https://github.com/easyeda/easyeda-eprj3-skill)。[立项目标原文](goals.md) · [相关开源项目和差异](references.md) · [开发记录](https://github.com/toyeerq-glitch/reelplan-eda/commits/main/)

原创代码与示例按 [MIT](../LICENSE) 授权。客户端和可选模型独立获取，分别遵循其许可。

## 原立项验收记录

| 目标 | 验证内容 | 复核入口 |
|---|---|---|
| G1 工程取数 | 保留原始料号与行号，按位号核实 BOM、坐标和排除项 | [原始导出](../examples/boards/) · [原工程](../hardware/README.md) |
| G2 工单和槽位 | 同一工单顺序下比较联合排程和贪心策略，样例装入 5 次与 6 次 | [求解边界](solver.md) · [比较报告](demo/gap.html) |
| G3 错料追溯 | 找到原始工单、槽位和位号，改料后核对旧上料记录 | [工程改版测试](../tests/test_desk_orders.py) · [工单记录](../examples/desk/) |
| G4 独立回放 | 从初态重算动作和覆盖情况，删去必要动作会被拒绝 | [原始验收表](acceptance.md) · [复核脚本](../tools/check_all.py) |

通孔名牌不作为贴片机节拍或节省工时的证据。G2、G4 由原始 SMT 工程与测试单独验收。所有领料、机台配置、扫码和批量均为模拟输入。
