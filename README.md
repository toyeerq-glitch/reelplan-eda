# EdgeDesk · 海鸥

**第一次做 PCB，怎么知道屏幕的电源和地接对了？** 先试一个反例。打开同一份六层工程，飞线和设计规则检查（DRC）都是零。把屏幕前两个标记对调，再核对时只有 56/58 个焊盘符合。点「定位 J1」，就能找到这两个孔。

[![海鸥灯塔表盘与外壳三维示意，使用示例数据](docs/media/edgedesk-harbor.jpg)](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/Gull.html)

嘉立创 EDA 专业版 · AI Agent 教学工程 · v1.4.1

[在线试用灯塔表盘](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/Gull.html)　·　[双层与六层练习](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/EdgeDesk.html)　·　[逐脚核对 J1](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/)

**已在嘉立创 EDA 专业版 4.1.148 全离线窗口打开。** 从顶部「EdgeDesk → 海鸥 · 桌面信息屏」直接进入灯塔。安装后另开离线会话，已通过注册接口实读正确和对调的 GV 脚序，定位 J1。[复现命令与安装记录](edge/acceptance/package.md)

EdgeDesk 从换线尺 ReelPlan 的装配核对延伸到新手画板。本页记录产品进展，不代表已变更报名或提交作品。原项目文档和视频保留在本页下方。

#嘉立创EDA AI生态热身赛

[灯塔短片，13 秒](https://toyeerq-glitch.github.io/reelplan-eda/media/edgedesk-harbor.mp4)　·　[中文演示，2 分 34 秒](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/media/edgedesk-demo.mp4)　·　[Blender 产品片，32 秒](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/media/edgedesk-product.mp4)　·　[视频简介与章节](docs/media/edgedesk.md)　·　[目标验收表](目标验收表.md)

## 第一次用，先打开这一页

**[下载新手包（约 14 MB）](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/downloads/EdgeDesk-Start-1.4.1.zip)**，完整解压后双击 `先打开我.html`。先切换 GV 教学板的两行屏幕标记，观察 J1 的前两个孔。无需安装专业版即可练习。随后可以保存四份 .epro2、打开个人信息屏、取出插件或 Skill。

**[下载整个 EdgeDesk 分支（含源码和两支视频）](https://codeload.github.com/toyeerq-glitch/reelplan-eda/zip/refs/heads/feature/edgedesk-first-board)**。如果单文件地址连接不畅，用这个入口。完整解压后双击根目录的 `start.html`。直接进入 [docs/edgedesk](docs/edgedesk/) 也能找到插件、网页和两套 ZIP。所有工程均为本地教学副本。

## 先选一个入口

| 你想做什么 | 直接下载 | 第一步 |
| --- | --- | --- |
| 在专业版里边画边查 | [桌面插件 .eext](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/edgedesk/EdgeDesk-1.4.1.eext) | 在扩展管理器导入并启用，打开 EdgeDesk → 新手起步。[安装与菜单](extension/README.md) |
| 先玩一下，不装软件 | [新手练习页](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/edgedesk/EdgeDesk.html) | 保存为 HTML 后用浏览器打开。选双层看飞线，选六层点 L3 和 L4。 |
| 让 Agent 创建和核对工程 | [Agent Skill ZIP](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/edgedesk/edgedesk-skill-1.4.1.zip) | 解压后把整个 `edgedesk` 目录交给支持 Skill 的工具，或进入该目录运行下方命令。[使用说明](edge/agent/README.md) |
| 看时间、预算和提醒 | [海鸥独立网页](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/edgedesk/Gull.html) | 保存后打开，灯塔会随本地时间变色。可以先点「设置预算」和「开始工作」，再点屏幕放大。 |
| 研究外接彩屏 | [海鸥 ED-02 工程与固件包](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/docs/edgedesk/EdgeDesk-Gull-1.4.1.zip) | 先看[接口图与接线表](edge/gull/README.md)。板端 J2 八针按信号名接屏侧 13 针线束。勿直插四针 J1。 |

本版在 [feature/edgedesk-first-board](https://github.com/toyeerq-glitch/reelplan-eda/tree/feature/edgedesk-first-board) 分支。使用 GitHub 的 Code → Download ZIP 时请确认分支名。浏览器若显示 HTML 源码，请另存为同名文件后打开。[分发包摘要](docs/edgedesk/SHA256SUMS.txt) · [视频摘要](docs/media/edgedesk.sha256) · [MIT 许可](LICENSE)

## 用三个动作复现反例

1. 下载 [六层 GV 工程](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/edge/acceptance/skill/first/EdgeDesk-Lab6L-LAB-06-GV-f87f45.epro2)，在专业版中导入为新项目，切到 PCB 页。也可以在离线练习页进入「新手自检」，选这份文件。
2. 只在练习中输入 `VCC GND SCL SDA`。第一脚应供电，板上却接地，第二脚相反。专业版自检可定位至 J1，检查不会写入走线。先保留原件。
3. 打开 [六层 VG 工程](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/edge/acceptance/skill/second/EdgeDesk-Lab6L-LAB-06-VG-8854ae.epro2)，用同一行练习标记再查，观察 58/58。[实际差异记录](edge/acceptance/skill/second/result.json) 显示 7 个器件位置、58 个焊盘几何保持一致，脚序和相应铜线已切换。

| 第一次，GV 对照 VG 标记 | 第二次，VG 对照同一行标记 |
| --- | --- |
| ![定位 J1，56 个焊盘匹配](edge/acceptance/skill/first/inspector.png) | ![复读副本，58 个焊盘匹配](edge/acceptance/skill/second/inspector.png) |

实际模组要朝向自己，排针在上，按实物或原厂手册从左到右抄录。供电脚如标为 VCC 或 VDD，还要独立核对 3.3 V 供电和逻辑电平。文件检查只比对已保存的内容，专业版自检才读取当前文档的飞线和 DRC。

## 一份需求怎样变成工程

Agent 选择工具，程序对照原话检查板型和定制文字。明确要求教学副本时，可选择双层、六层或 ED-02。遇到 31 针圆屏、电池充电、更换控制器等需求，先列出所缺资料。核对已有文件时，用户掌握屏幕标记和是否另建对照副本的决定。工具不会自动打样、下单或回写用户原工程。

解压 Skill 后进入 `edgedesk`，安装 Node.js 20.17+。以下命令不需要模型、密钥或联网。每次使用新的输出目录。

```powershell
node bin/agent.cjs --practice 2 --out layout
node bin/agent.cjs --idea "我叫海鸥，板上印 LAB-06" --practice 6 --order GV --out first
node bin/agent.cjs --from first --markings "VCC GND SCL SDA" --out contrast
node bin/agent.cjs --practice color --out color
node bin/agent.cjs --desk --out desk
```

先看每个目录的 `report.html`，机器可读结果在 `result.json` 和 `events.jsonl`。生成时可加 `--verify`，需要 Python 3.11+、本机专业版与匹配的 [官方 CLI](https://prodocs.lceda.cn/cn/api/guide/cli.html)。只有本次返回 `live.ok=true` 才表示完成了本次专业版重开复验。

[三款本地模型的 72 条记录](edge/agent/README.md) 中，Qwen3、MiniCPM5、Ministral 分别端到端通过 22、24、23 题，各 24 题。两次误提取板号或针数，一次漏判 VBUS。三次均未生成错误工程。样例和权重固定，结果只代表本次测试。四针名牌的 RP2040 另用两类节奏分类器，电脑端模型和板端固件分开工作。

## 七个可运行案例

| 练习工程或完整压缩包 | 本轮实测 | 适合观察 |
| --- | --- | --- |
| [双层入门](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/edge/acceptance/skill/layout/EdgeDesk-Learn-LEARN-GV-accbed.epro2) | 0 段走线，24 飞线，1 组 PCB DRC | 有网络，尚待布线 |
| [六层 GV](edge/acceptance/skill/first/) 与 [六层 VG](edge/acceptance/skill/second/) | 各 19 段走线，0 飞线，0 组 PCB DRC | L3 左键、L4 电源、J1.1 与 J1.2 |
| [ED-02 八针彩屏](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/edge/acceptance/skill/color/EdgeDesk-Gull-ED-02-SPI-53e6ab.epro2) | 47 段走线，0 飞线，0 组 PCB DRC | 独立转接，不同于四针板 |
| [海鸥 GV 定制布局](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/edge/acceptance/layout/EdgeDesk-GULL-01-GV-layout-be0162.zip) | 0 段走线，24 飞线 | 纸样、外形与装配 |
| [海鸥 GV 定制布线](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/edge/acceptance/GV/EdgeDesk-GULL-01-GV-routed-be0162.zip) | 53 段走线，12 帧图案匹配 | 四针名牌、默认节奏 |
| [小夏 VG 定制布线](https://raw.githubusercontent.com/toyeerq-glitch/reelplan-eda/refs/heads/feature/edgedesk-first-board/edge/acceptance/VG/EdgeDesk-SUN-2-VG-routed-b5cdfe.zip) | 54 段走线，12 帧图案匹配 | 相反脚序、自录节奏 |

[四份单文件与对照链](edge/acceptance/skill/README.md) · [六层与制板复核](edge/six/README.md) · [彩屏验收](edge/gull/board/README.md) · [工程复验与开发](edge/README.md)

专业版 4.1.148.7025a4ca 的离线副本读到 6 层铜和 5 层介质。两份六层板分别按 Gerber 和钻孔文件复算 58 个通孔、34 个连接组，其中 28 个焊盘单独成组。六层用于教学。上述结果限于工程和模拟验证，尚未打样、焊接、上电、测阻抗或验证量产条件。

## 海鸥信息屏

![灯塔时钟](edge/gull/harbor-day.png) ![三个独立的个人预算](edge/gull/harbor-models.png) ![三种工作间隔提醒](edge/gull/harbor-wellness.png)

上图是按传输格式还原的 320 × 240 示例帧。灯塔在本地时间 05、08、17、20 点切换晨曦、白昼、晚霞和星夜。也可固定光线，另选四种彩色主题或 128 × 64 单色排版。彩屏从独立的 ED-02 转接板接出，不能直接插入 ED-01A 的四针座。

- 点屏幕放大，左右键或滑动翻页，M 换模型，Esc 返回。三个页面也能自动轮播。
- 最多八个模型，按元、次数或 tokens 各设预算。用量手填或导入，不读服务商账户。当前模型和另外两个已设置的模型可同屏查看。
- 主动开始才计时。用眼、久坐、喝水各设间隔，可延后五分钟。关闭网页后停止计时。
- 26 帧彩色和 4 帧单色经模拟串口与固件重组，和同次导出的图像逐像素一致。[传输记录](edge/gull/frames.json) · [界面参考与固件说明](edge/gull/README.md)

## 开发复现

在本分支的源码根目录运行。推荐 Node.js 22.14 或 24、Python 3.11+。首次安装依赖需联网。没有 EDA 也可完成第一组离线复核。

```powershell
npm --prefix extension ci
python -B -X utf8 tools/check_contest.py
```

真实专业版复跑三个定制工程可用 `python -B -X utf8 edge/acceptance/live.py --sample all`。命令在临时离线会话中执行。压缩包内需保留完整的 EDA 目录。安装说明、固件测试、装配检查分别见 [扩展](extension/README.md)、[海鸥](edge/gull/README.md) 和 [工单核对](extension/trace/README.md)。

<details>
<summary>早期项目 · 换线尺 ReelPlan 的原始目标、演示和测试</summary>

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
