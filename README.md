# EdgeDesk · 新手 PCB 设计助教 Agent

嘉立创 EDA 专业版 · 1.5.0 本地验证版　#嘉立创EDA AI生态热身赛

**“飞线没了，DRC 也没报错，我这根线算画对了吗？”** 在这道六层练习中，按键接通了，新增的线却在顶层。助教读回这块板，发现 KEY_A 同时经过 L1 和 L3。学生可以只要一个线索，也可以问为什么，修正后再读同一工程，查看改动是否保留。

[新手包 ZIP](docs/downloads/EdgeDesk-Start-1.5.0.zip)　·　[安装扩展](docs/edgedesk/EdgeDesk-1.5.0.eext)　·　[Agent Skill](docs/edgedesk/edgedesk-skill-1.5.0.zip)　·　[目标验收表](目标验收表.md)　·　[模型与复现](edge/agent/README.md)

[![六层实训界面。按键从 U1.22 连到 SW1.1，走线层需要另查](edge/acceptance/hands_on/6/guide.png)](edge/acceptance/hands_on/6)

## 先试一次

1. **只看效果**　下载并完整解压新手包，打开 `先打开我.html`，选择「实测对照」。想先挑战自己就选「先试着找错」，四道题取材自实测，答完可直接查看证据。也可以点六层的「接到顶层」「修正后」「重开复查」。再看「易错改法与对照」里的折返和误裁地铜。这里离线读取[记录](docs/edgedesk/Readback.html)，不启动模型或 EDA。在 GitHub 上浏览 HTML 会显示源码，请先下载。
2. **亲手做**　在嘉立创 EDA 专业版的「扩展管理器」导入 `EdgeDesk-1.5.0.eext`，启用并显示在顶部菜单。在「EdgeDesk → PCB 实训」选课，领取一份练习，导入为新工程并打开 PCB。核对板上 EDU 编号，点「读取当前 PCB」。先在专业版动手，改完再读，最后保存并重开同一工程复查。[三份练习](edge/acceptance/hands_on/README.md)
3. **让助教带练**　可将 Skill ZIP 里的整个 `edgedesk` 目录交给支持本机工具的 AI 助手，按 [SKILL.md](extension/skill/SKILL.md) 操作。也可用 Windows 新手包里的 `启动本机助教.cmd`，依次选择自己已有的 llama-server 和 GGUF 文件。打开本机窗口，点击「只帮我选题」，或刷新并选中已打开的练习，点击「读板并提问」。用完点「结束本次练习」。

本机助教使用 Python 3.11+、Node.js 20.17+ 和本地对话模型。按明确步骤手动领题、读板，只需扩展和专业版。从助教或测试脚本读取专业版还需要同机可用的[官方 CLI](https://prodocs.lceda.cn/cn/api/guide/cli.html)。本次复验环境为 Windows、嘉立创 EDA 专业版 4.1.148.7025a4ca、Node.js 24 和 Python 3.14。新手包不分发模型、推理程序或 EDA。

## AI 决定什么，工程怎样复核

| 学生的动作 | 助教的选择 | 可以独立核查的依据 |
|---|---|---|
| “我想学铺电源铜”或“想换成自己买的屏” | 选练习，或先追问接口、电平等资料 | 只问选题时不读工程。模型无法拼命令、指定路径、改板或批准生产 |
| “帮我看一下” | 选择读板工具，拿到实测摘要，再选布线、铺铜、改层、对比或停下 | 已安装扩展读取层序、走线、实铜、规则、焊盘、飞线和 DRC，宿主校验模型建议 |
| “我想自己找，别说答案” | 根据本轮问题及测量，选择提示、讲原理、带做一步或对比变化 | 具体数字和操作来自实测与课程内容。显式偏好优先，首次输出和纠正都会记录 |
| “我改完了” | 请求再次读板并比较 | 判定通过前二次读取。工程切换、测量改变或先前证据不足均不沿用旧结果。不同会话读到同一份合格作业和相同快照，才显示跨会话复核一致 |

## 实测到哪里

- **问题相同，工程不同。** [十轮都问同一句话](edge/acceptance/same-question/README.md)，在二、四、六层的不同状态下，Qwen3-1.7B 和实测核对流程 10 次都给出了预期动作，含确认共读板 16 次。
- **换个说法，小模型会听错。** [十二句口语问题](edge/acceptance/phrases/README.md)只选题和追问。Qwen3-1.7B 最终答对 8 句，其中两句把走线层理解成铺铜。选错时可直接在插件选 EDU-06，打开该份作业再读板。新手包的「你现在想做什么」收录 13 条已有实测的提问，每条可以跳回对应记录。它们不算新增样本。
- **更换模型。** [八份权重各做 20 题](edge/agent/模型实测.md)。首次动作符合 138/160，完整流程符合 156/160，五份全部达标。136 轮不应确认完成的场景里，没有提前确认通过。另有 [DeepSeek 本地补测](edge/acceptance/extra-deepseek/README.md)，沿用同版同题，独立列出。
- **只看测量摘要。** [单次诊断](edge/acceptance/diagnostic/README.md)的 112 次选择有 109 次符合预期。AFM 对一例规则变更和两例地铜缺失建议继续比较。最后是否达标由插件和复核代码决定。

**不知道选哪款本机模型？** [两种启动命令](edge/agent/README.md)使用同一份 Skill。在[九份权重的同题口语比较](edge/acceptance/phrases-models/README.md)里，Ministral 3 3B Instruct 2512（Q4_K_M）最终答对 12/12，三个实物问题都问到了指定资料。固定带练里它首次动作符合 16/20，复核后 20/20。要特别留意供电范围和逻辑电平这道题，只有 2/9 款模型追问到了电气规格。不能把接口图当作电气规格。

这些是脚本操作真实软件产生的记录。各组的任务和计分方式不同，不能合并推算新手成功率。

模型参与的是理解提问、选工具、追问和反馈方式。固定的几何检查在断开模型时仍可单独运行。数值由 EDA 提供，教学用语有范围限制。查看[模型测试和失败记录](edge/agent/README.md)、[几何判断](extension/src/lesson-evidence.js)与[助教复核](edge/agent/lesson_checks.py)。

## 三个可运行的案例

从源码根目录执行以下命令。第一个代码块生成三份有意留题的可编辑工程，每条都用尚不存在的输出目录。此时三题均应返回 `WORK_PENDING`。完整参考板与动手题有不同标记，不能互相代替。

```powershell
npm --prefix extension ci
npm --prefix extension run build
node extension/out/skill/bin/agent.cjs --task 2 --out work-2
node extension/out/skill/bin/agent.cjs --task 4 --out work-4
node extension/out/skill/bin/agent.cjs --task 6 --out work-6
```

| 案例 | 在新工程里练什么 | 本次实测与预期结果 |
|---|---|---|
| [EDU-02 数据线](edge/acceptance/hands_on/2) | 在 L1 从 J1.4 接到 R2.1，保留与 U1.26 的连接 | 飞线 1 → 0。允许不同折点。保存重开，读数仍相符 |
| [EDU-04 电源面](edge/acceptance/hands_on/4) | 保留 L2 地铜，在 L3 铺实心 3V3 并重建 | 飞线 4 → 0。确认五孔接入，示范命中 142/153 个样点。过窄反例仅 51/153 |
| [EDU-06 走线层](edge/acceptance/hands_on/6) | 刻意从 L1 补线，再改为题目指定的 L3 | 两次都为 0 飞线、0 组 DRC。前者 `LAYER_HOLD`，后者 `TASK_CHECKED`，重开验证一致 |

在已安装本版扩展的电脑上，下面前两条命令让脚本在新的临时教学副本里模拟学生动手，真实调用专业版并导出记录。脚本退出时关闭自己创建的离线会话。三、四两条只使用已有记录，可在没有 EDA 和模型的电脑上复算。

```powershell
python -B -X utf8 edge/acceptance/workshop.py --installed --out prove-boards
python -B -X utf8 edge/acceptance/challenge.py --installed --out prove-limits
python -B -X utf8 edge/agent/replay_tutor.py
python -B -X utf8 tools/check_contest.py
```

想知道为什么五孔接通还可能没过？我们用相同脚本新建了七份独立副本，导出 Gerber 和钻孔文件核对。下面两份分别漏了不同的条件。第三份[完整电源面](edge/acceptance/sections/clean.svg)接通全部五孔，命中 142/153 点。[逐例复算与限制](edge/acceptance/sections/README.md)

| 铜条过窄，5 孔接通却只命中 51 点 | 漏接 R2.2，命中 100 点却只接通 4 孔 |
|---|---|
| ![G2 窄铜条与孔间网格](edge/acceptance/sections/narrow.svg) | ![G2 右侧漏接 R2.2](edge/acceptance/sections/partial.svg) |

[11 个误改和 3 个正常对照](edge/acceptance/limits/README.md)含支线、折返、线宽不足、规则放宽、漏孔、裁改原地铜和重建对照。两个反例曾被开发版误判通过，保留了[失误和复测记录](edge/acceptance/before_guard/README.md)。[全套实测方法](edge/acceptance/package.md)给出工具入口、命令及证据范围。

## 哪一步让你卡住了？

欢迎按[练习反馈表](.github/ISSUE_TEMPLATE/edgedesk-lesson.yml)说明选了哪一课、做到哪里、助教怎样回答、是否能独立完成下一步。只描述公开教学副本，省略原始工程、私有路径、凭证和联系方式。没有完成也能帮助定位教学问题。

## 这块小屏板的使用边界

本版集中在 ED-01A 的三道实训。它帮助学生完成指定的一步，不会自动设计任意多层板。两层就能实现示例的基本功能。六层的 L3 是课程约束，该层更靠近 L4 电源面，回流、阻抗、SI/PI 和 EMI 均需另做工程分析。孔间采样下限 60% 和走线下限 10 mil 是本课标准。文件自查不能替代专业版的真实读数。

[海鸥桌面屏](edge/gull/README.md)用来展示做板的一个用途。[脚序反例](edge/acceptance/installed.json)只交换屏幕输入的供电和地，匹配焊盘从 58/58 变为 56/58，定位 J1。实际模组方向、电平、焊接、上电和生产条件均未验证。[早期素材](docs/media/edgedesk.md)记录了 1.4 系列。本版助教演示只做了本地预剪，没有公开发布。

## 原立项与早期演示 · 换线尺 ReelPlan

本节视频展示多板排程与工程核对台。EdgeDesk 的实际功能请以上方工程、安装包和本版验收表为准。

**一台贴片机接连做几款板，先做哪一单？如果第三槽扫错一盘，哪些板、哪些位号要复查？**

换线尺从嘉立创 EDA 专业版的 BOM 与贴片坐标出发，保留原始料号，联合安排工单顺序和供料器槽位。交付给现场的是逐槽动作单、能点回原表的中文报告，以及能脱离排程器运行的回放脚本。

[免安装试算第 3 槽](https://toyeerq-glitch.github.io/reelplan-eda/desk/try.html)　·　[1.1 版 117 秒演示](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html)　·　[原版演示视频](https://toyeerq-glitch.github.io/reelplan-eda/)　·　[目标验收表](docs/acceptance.md)　·　[两份 EDA 工程](hardware/README.md)　·　[模型实测](docs/models.md)　·　[复核 Skill](skills/reelplan/SKILL.md)

工具生态赛道　#嘉立创EDA AI生态热身赛

[![观看演示视频。两块示例板、错料追溯、同序宽盘对照及删项回放](docs/media/poster.jpg)](https://toyeerq-glitch.github.io/reelplan-eda/)

[00:11 从工程导出](https://toyeerq-glitch.github.io/reelplan-eda/?t=11) · [01:01 同封装错料](https://toyeerq-glitch.github.io/reelplan-eda/?t=61) · [01:21 只改 R1](https://toyeerq-glitch.github.io/reelplan-eda/?t=81) · [01:47 同序少装一盘](https://toyeerq-glitch.github.io/reelplan-eda/?t=107) · [02:35 独立回放](https://toyeerq-glitch.github.io/reelplan-eda/?t=155) · [视频文件](docs/media/demo.mp4) · [中文字幕](docs/media/demo.vtt)

## 1.1 工程核对台

**第 3 槽明明已经扫对，改完 R1 为什么还要查？** 原来 R1 和 R2 共用一盘。A2 只改了 R1，坐标表和 14 个引脚的网络分组都没变。按旧单备料，10 块板就会缺 10 颗新料。核对台从工程版本追到旧工单和每次扫码，分开列出换料的 R1 和保留原料的 R2。

[打开五份交互记录](https://toyeerq-glitch.github.io/reelplan-eda/desk/index.html)　·　[1 分 57 秒工程核对台演示](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html)　·　[完整复验与模型设置](docs/desk.md)　·　[原版归档](https://github.com/toyeerq-glitch/reelplan-eda/releases/tag/v1.0.0)

[![工程核对台，读入 555 呼吸灯并检查 Type-C 交付要求](docs/media/desk-poster.jpg)](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html)

**试一次。** 打开[第 3 槽试算](https://toyeerq-glitch.github.io/reelplan-eda/desk/try.html)，保持扫码 I-02，把板数改为 17，再把 4 槽改为 5 槽。你会看到机台容量够了，旧单仍然缺 17 颗新料。[两版原表和工单](examples/desk/)在浏览器本地计算，输入和结果可下载。[168 组交叉检查](tools/check_lab.py)覆盖改料、错扫、漏扫和不同板数。

在源码根目录使用 Python 3.10+。Windows 可双击 [start-desk.cmd](start-desk.cmd)，也可运行下方第一行打开本机网页。第二行是命令行反例，**预期退出 3**。第三行重算同一份反例，**预期退出 0**。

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

两个 W 表示同一只宽盘。首批计入，保留计零次，移位计一次装入，卸下另计。即便把 24 种工单顺序逐一交给原序排槽器，最少仍要 6 次。[独立穷举](reelplan/oracle.py)允许改变槽位后得到 5 次。[逐槽推演与策略边界](docs/solver.md)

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

`actions.csv` 给出逐槽动作，`comparison.json` 保留四种方案。`checks.json` 中的 `latest`、`unscanned` 与 `all_jobs_ok` 区分已扫工单与全批。现场录入应通过 `record` 绑定需求和计划摘要，复核时加 `--require-all --require-bound`。随附模拟数据未绑定，强制绑定应返回 2。[输入格式、复查命令和退出码](docs/input.md)

## 动作单能否独立复验

先运行快速复验，再执行以下命令。

```console
python -X utf8 -m reelplan verify out/demo/four
python -X utf8 reelplan/replay.py out/demo/four/problem.json out/demo/four/plan.json
python -X utf8 reelplan/replay.py out/demo/four/problem.json out/demo/tampered/plan.json
```

- `verify` 复核记录、摘要、动作、扫码和报告。它退出 0 说明记录可复核。原始判定在返回的 `exit` 字段，未扫工单不会因此通过。
- [独立脚本](reelplan/replay.py)只读取需求与动作单。原单装入 5 次、卸下 3 次。副本删除必要装料后应退出 1，在第 3 步工单 Q 报 `missing_part`，缺 C。回放核对可行性和计数，最优性另查下界和穷举。

## 复跑工程、测试和模型

**一键离线复验**　在 Windows 双击 [verify-reelplan.cmd](verify-reelplan.cmd)，或执行 `python -X utf8 tools/check_all.py`。它会依次运行下方四组检查，失败时停在对应环节。验收使用随库工程导出和模型记录，不调用 EDA 或云端模型。浏览器实测另见[核对台用法](docs/desk.md#从旧工单查到新料号)。

| 想核实的内容 | 入口与实测证据 |
|---|---|
| G1　从专业版提取制造表 | [CLI 实操和 R1 改料实验](docs/eda.md) · [原始导出](examples/boards/) · [导出与差异记录](evidence/live-export.json) |
| G2　策略、预算与反例 | [接口约定](docs/contract.md) · [求解原理](docs/solver.md) · [手算基线](docs/baseline.md) |
| G3　错料、错槽与漏扫 | [扫码复查](docs/input.md) · [命令行记录](evidence/terminal.json) · [反例测试](tests/test_scan.py) |
| G4　回放与穷举 | [独立核验说明](docs/verification.md) · [测试与交叉检查](evidence/quality.json) |
| 代码助手与本地模型 | [提示词与判定标准](docs/prompts.md) · [可复用技能](skills/reelplan/SKILL.md) · [逐模型样例、版本与命令](docs/models.md) · [采纳和拒绝记录](evidence/guide.json) |

```console
python -X utf8 -B -m unittest discover -s tests
python -X utf8 -B tools/check_demo.py
python -X utf8 -B tools/check_models.py
python -X utf8 -B tools/check_desk.py
```

预期通过 239 项回归测试，六份换线报告和五份核对记录与重新生成的网页逐字节一致，11 份模型记录能从随附向量离线重算。两套独立核验还覆盖 3,100 和 8,000 个生成小例，后者的 19,184 次删项均被拒绝并定位。比较范围、种子和复跑命令见[目标验收表](docs/acceptance.md)。

原有手册检索与新版追问分开验证。程序先重做核验，再结合本机模型向量和词项选择章节。建议与已核实事实不符时拒绝采纳。11 份权重均通过 15 道标准题，额外的 10 道独立问题各通过 6–9 道。[生成式追问](docs/desk.md#模型边界)只计入实跑过的本地权重。[失败记录](evidence/model-pilots.json)也已保留。模型不参与排程、扫码判定或设备操作。

## 使用边界与来源

- 单机、每种料号一盘且余量充足，工单可重排。机台预装、锁槽、盘码、占宽与批量需自行核实。预算不足时可以只得到可行解或未决结果。
- 指示灯板与传感器转接板是为本项目自绘的示例工程，制造数据由专业版 4.1.140 实际导出。未制板或上产线。内部料号、机台和扫码为示例。盘码相符仍须核实实物、极性和余量。装入数不能换算为实测工时、费用或良率。
- 两段视频由终端日志、工程核对台与离线报告的实际运行画面剪辑，压缩了等待时间，使用 [Kokoro v1.1 zh](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) 合成普通话配音。
- 开发使用 Codex，Claude Code 接入 DeepSeek 参与反例审查。工程工作参考嘉立创 EDA 官方 [CLI Skill](https://github.com/easyeda/easyeda-cli-skill) 和 [EPRJ3 Skill](https://github.com/easyeda/easyeda-eprj3-skill)。[立项目标原文](docs/goals.md) · [相关开源项目和差异](docs/references.md) · [开发记录](https://github.com/toyeerq-glitch/reelplan-eda/commits/main/)

原创代码与示例按 [MIT](LICENSE) 授权。客户端和可选模型独立获取，分别遵循其许可。

</details>

<!-- END-LEGACY -->
