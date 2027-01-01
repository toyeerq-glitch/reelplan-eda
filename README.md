# EdgeDesk · 新手 PCB 设计助教 Agent

嘉立创 EDA 专业版　·　v1.5.0　·　#嘉立创EDA AI生态热身赛

从补一根线到检查多层板，学生在嘉立创 EDA 里动手，助教根据工程读数给线索、解释原因，改完后再读板复核。

**[下载新手包](https://toyeerq-glitch.github.io/reelplan-eda/downloads/EdgeDesk-Start-1.5.0.zip)**　·　[在线找错](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/Readback.html#try)　·　[读板演示](https://toyeerq-glitch.github.io/reelplan-eda/lab.html#evidence)　·　[验收表](目标验收表.md)　·　[模型与复现](edge/agent/README.md)　·　[接入 MCP](edge/edgedesk_mcp/README.md)

**[试用视频里的海鸥桌面屏](https://toyeerq-glitch.github.io/reelplan-eda/)**　·　[看 ED-02 走线并下载工程](https://toyeerq-glitch.github.io/reelplan-eda/#start)　·　[接线与自检](edge/gull/board/README.md)

海鸥彩屏用 ED-02 八针转接板，与下方四针练习板不能互插。外观为设计渲染，尚未打样或上电。

[![海鸥教学板与按键、主控和显示模组的装配效果，Blender 渲染](docs/media/edgedesk/assembly.webp)](docs/media/edgedesk/assembly.webp)

*海鸥教学板装配效果 · Blender 渲染。点亮画面为设计示意，尚未打样或上电。*

## 飞线清零，按键就接对了吗？

在六层练习里，把长线补到顶层后，58 个焊盘全部匹配，飞线和 DRC 组数也都是 0。但这道题要求 KEY_A 整条走在第三层。助教读到 L1 和 L3 同时出现，让学生先对照两段线的属性。修回 L3 后，保存重开，再读一次同一份作业。

[查看真实读板记录](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/Readback.html#6)　·　[插件单独下载](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/EdgeDesk-1.5.0.eext)　·　[Agent Skill](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/edgedesk-skill-1.5.0.zip)

[![六层实训界面。按键从 U1.22 连到 SW1.1，走线层需要另查](edge/acceptance/hands_on/6/guide.png)](edge/acceptance/hands_on/6)

## 先试一次

1. **只看效果**　打开[在线实测对照](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/Readback.html)，或完整解压新手包，打开 `先打开我.html`，选择「实测对照」。想先挑战自己就选「先试着找错」，四道题取材自实测，答完可直接查看证据。也可以点六层的「接到顶层」「修正后」「重开复查」。再看「易错改法与对照」里的折返和误裁地铜。两种入口都展示存档读数，不启动模型或 EDA。
2. **亲手做**　在嘉立创 EDA 专业版的「扩展管理器」导入 `EdgeDesk-1.5.0.eext`，启用并显示在顶部菜单。在「EdgeDesk → PCB 实训」选课，领取一份练习，导入为新工程并打开 PCB。核对板上 EDU 编号，点「读取当前 PCB」。先在专业版动手，改完再读，最后保存并重开同一工程复查。[三份练习](edge/acceptance/hands_on/README.md)
3. **让助教带练**　可将 Skill ZIP 里的整个 `edgedesk` 目录交给支持本机工具的 AI 助手，按 [SKILL.md](extension/skill/SKILL.md) 操作。也可用 Windows 新手包里的 `启动本机助教.cmd`，依次选择自己已有的 llama-server 和 GGUF 文件。打开本机窗口，点击「只帮我选题」，或刷新并选中已打开的练习，点击「读板并提问」。用完点「结束本次练习」。

4. **接到自己的 AI 客户端**　可另装 [助教 MCP 0.1.0](https://toyeerq-glitch.github.io/reelplan-eda/downloads/EdgeDesk-MCP-0.1.0.zip)。先请 AI「回放六层 wrong-layer 存档」，再在本机选择自己的练习窗口，让它读板、对比改动、保存重开后复查。五个工具只读练习，存档结果不能替你通过复查。[安装与参数](edge/edgedesk_mcp/README.md) · [专业版实测](edge/acceptance/mcp/README.md)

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

欢迎按[练习反馈表](https://github.com/toyeerq-glitch/reelplan-eda/issues/new?template=edgedesk-lesson.yml)说明选了哪一课、做到哪里、助教怎样回答、是否能独立完成下一步。只描述公开教学副本，省略原始工程、私有路径、凭证和联系方式。没有完成也能帮助定位教学问题。

## 从练习板到海鸥桌面屏

| 六层板分层 · Blender 渲染 | 灯塔表盘 · Blender 渲染 |
| :---: | :---: |
| [![六层教学板分层示意](docs/media/edgedesk/layers.webp)](docs/media/edgedesk/layers.webp) | [![海鸥桌面信息屏灯塔主题夜景](docs/media/edgedesk/gull.webp)](docs/media/edgedesk/gull.webp) |
| [查看板层与制板文件的实测](edge/six/README.md) | [试用海鸥屏软件](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/Gull.html) |

上图分别展示教学板的层次和桌面屏的外观构想。彩屏使用单独的转接设计，表盘中的时间和预算为示例。工程验收以实际读数为准。

### 本版边界

本版集中在 ED-01A 的三道实训。它帮助学生完成指定的一步，不会自动设计任意多层板。两层就能实现示例的基本功能。六层的 L3 是课程约束，该层更靠近 L4 电源面，回流、阻抗、SI/PI 和 EMI 均需另做工程分析。孔间采样下限 60% 和走线下限 10 mil 是本课标准。文件自查不能替代专业版的真实读数。

[海鸥桌面屏](edge/gull/README.md)用来展示做板的一个用途。[脚序反例](edge/acceptance/installed.json)只交换屏幕输入的供电和地，匹配焊盘从 58/58 变为 56/58，定位 J1。实际模组方向、电平、焊接、上电和生产条件均未验证。

---

[使用许可](LICENSE) · [开发记录](https://github.com/toyeerq-glitch/reelplan-eda/commits/main/) · [案例素材与版本说明](docs/media/edgedesk.md) · [历史版本归档](docs/reelplan-history.md)
