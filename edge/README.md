# EdgeDesk 1.5 · PCB 实训与小屏案例

#嘉立创EDA AI生态热身赛

先从[两层、四层、六层作业](acceptance/hands_on/)中选一份。实训题交付有意留下未完成步骤的可编辑工程。打开 PCB 标签，在「EdgeDesk → PCB 实训」选择同一课，检查后按提示修改。给模型提问和本机窗口启动方法见[助教使用说明](agent/README.md)。推荐从二层补接 SDA 开始。

- **二层**沿 L1 把 J1.4 接到 R2.1，保留原有 U1.26 至 J1.4 的连接。
- **四层**保留 L2 GND，在 L3 建立完整的 3V3 实心覆铜。查看[孔间过窄](acceptance/limits/narrow.json)和[漏接 R2.2](acceptance/limits/partial.json)有什么区别。
- **六层**让 KEY_A 从 U1.22 接到 SW1.1，保留原来的按键短线。试一次 L1，再改成 L3。两次飞线和 DRC 都可归零，课程判定不同。物理 L3 的内部层号是 16。这个练习用于学习层约束，未论证它是最佳电气方案。

三题都只检验既定教学模型。真机、供电、电池或接口变更需另行查资料。下文是早期名牌和桌面屏的独立演示。不要把已布线参考板当成作业提交。

## 海鸥信息屏参考案例

**第一次做 PCB，怎么知道自己的小屏有没有接对？** 同一份海鸥名牌工程，按两种四针屏核对，专业版都报告 0 条飞线和 0 组 PCB DRC。把电源脚相反的屏幕拿来对照，EdgeDesk 会指出 J1.1 和 J1.2 的差异。即使 58 个焊盘全部匹配，未布线的布局版仍会停在 24 条飞线。

这是嘉立创 EDA 专业版的 PCB 与工程扩展。核心交付是可导入的 `.eext`，另有独立 HTML、Agent Skill、三份动手题和五个单文件参考工程、三个完整定制包和板端固件。实测为 Windows 专业版 4.1.148.7025a4ca。当前验证到专业版回读与固件模拟，未做打样、焊接、实物上电或量产验证。

[目标验收表](目标验收表.md) · [扩展使用与安装](../extension/README.md) · [复跑目录](acceptance/) · [原生自检结果](acceptance/GV/located.png) · [文件自检界面](acceptance/self-check.png)

## 不接硬件先试

从 [五份可导入参考工程](acceptance/skill/README.md) 任选一份。参考文件里有一份保留 24 条飞线的双层布局课，区别于 EDU-02 的 1 条飞线。六层练习可以在 L3 追踪 SW1，在 L4 观察 3V3 电源平面。两种脚序的工程已经单独重开并复算制板连通性。[六层详解](six/README.md)

[海鸥](gull/README.md) 可从插件或网页独立运行。灯塔按本地时间切换四个时段。它和海湾、日落、瓷白、夜航共用 320 × 240 帧格式。另有独立单色排版。主动开始才累计工作时长。个人预算手工录入或导入。ED-02 的八针转接和屏幕端 13 针线束按名称对应，[彩屏板复核](gull/board/README.md) 单独执行。

[Agent Skill](agent/README.md) 能离线归类需求、生成工程、核对文件、对照脚序，并按选项调用专业版。三款 GGUF 的工具选择测试和下文的九题文字抽取测试分开记录。缺少型号、尺寸或供电资料时先停下来核实。

## 第一次定制四针名牌

1. 在嘉立创 EDA 专业版的扩展管理器导入 `EdgeDesk-1.5.0.eext` 并启用。勾选显示在顶部菜单。窄窗口可以在「高级」右侧的下拉箭头找到 EdgeDesk。[已安装入口复验](acceptance/package.md)使用独立的全离线窗口。客户端版本不同，扩展管理器可能在高级菜单或设置中的扩展菜单里。使用源码时先执行下方构建步骤，再从 `extension/out` 选取构建生成的同版本扩展。
2. 进入「EdgeDesk → 定制我的 AI 板…」。填入「名字是海鸥，丝印 GULL-01，状态是调试中和欢迎交流」。画一个 16 × 16 图案，试试长短短与短短长。没有实物时可直接打开「新手自检 → 先练一次」，不代替真实确认。
3. 如要生成工程，请查清屏幕型号、电压、排针顺序和机械尺寸。朝向屏幕正面，排针在上。GV 的左起标记为 GND、VCC、SCL、SDA，VG 将前两脚对调。VCC 或 VDD 仅标识供电端。必须单独确认模块的 3.3 V 供电与逻辑兼容性。
4. 先导出布局，按 100% 打印纸样并核对标尺，检查遮挡、排针和按键位置。用户确认后才会生成布线候选版。解压整个文件夹，保留 EDA 下的 pcb、sch 和工程入口。
5. 在专业版打开 `EDA/*.eprj3` 并切到 PCB 页。进入 **EdgeDesk → 新手自检 · 读取当前 PCB…**。按实物或原厂资料抄写四个标记，点「检查当前 PCB」。有疑问时先定位 J1，修正并保存自己的副本，再次检查。
6. 原生自检读取当前 PCB。文件自检只读选中的 `.epro2` 或 `.epcb2`，可离线检查参考板差异。完整复核要在导出包内运行 `verify/verify.py`，它会另开离线副本检查原理图、PCB 和交付文件。

## 一次构建

使用 Node.js 22.14 以上或 24 系列、npm 和 Python 3.11 以上。下列命令均从源码根目录开始。在 Windows PowerShell 如 npm 脚本执行受限可直接使用 `npm.cmd`。

~~~powershell
cd extension
npm ci
npm run build
npm run check:package
npm test
cd ..
python -B -X utf8 -m unittest discover -s edge/tests
node edge/assistant/evaluate.mjs
python -B -X utf8 -m unittest discover -s edge/gull
python -B -X utf8 tools/check_lessons.py
python -B -X utf8 edge/agent/replay.py
~~~

构建输出位于 `extension/out`。其中 `reelplan-edgedesk-v1.5.0.eext` 是原生扩展，`demo.html` 可直接离线打开，`skill` 包含配套工具。构建不需要模型和 EDA。首次下载安装 npm 依赖需联网。安装包结构检查验证菜单、导出函数、图标、许可、文档和入口。真实编辑器验证另见下节。

## 三份工程和两个反例

`edge/acceptance` 的每个样例子目录中都有一份 ZIP、一份工程复验报告，以及本次自检返回的 `inspector.json`。表中命令会把样例的 5 份 EDA 原件核对摘要后复制到新的临时目录，用官方 CLI 打开专业版离线会话，实际调用安装包内的检查逻辑并关闭该临时会话。它不操作用户已开的工程，不签发生产许可。需要专业版 CLI 可在 PATH 中找到，或设置 `LCEDA_PRO_CLI` 指向可执行文件。

| 用例 | 运行命令 | 预期结果 |
|---|---|---|
| 海鸥，GV，默认节奏 | `python -B -X utf8 edge/acceptance/live.py --sample GV` | 正确对照 58/58，0 飞线，0 组 PCB DRC。反例 56/58，定位 J1。 |
| 小夏，VG，个人节奏 | `python -B -X utf8 edge/acceptance/live.py --sample VG` | 接线顺序与 GV 相反。正确对照 58/58，错误对照 56/58。 |
| 海鸥，未布线布局 | `python -B -X utf8 edge/acceptance/live.py --sample layout` | 58/58 仍拦截，24 飞线、1 组 PCB DRC。 |
| 标记抄错、元件翻面、少一段走线 | `node --test extension/tests/self-check.test.mjs` | 引脚不明确即停止。翻面、改孔、断线均不会显示参考匹配。 |
| 46 mm AMOLED、31 针 FPC | `node --test --test-name-pattern="foreign hardware" extension/tests/edge.test.mjs` | 返回 NEED_SPECS。只输出需要补的资料。 |

三案一起运行可用 `python -B -X utf8 edge/acceptance/live.py --sample all`。没有专业版时可执行 `node --test extension/tests/delivered.test.mjs`，它读取归档、回读记录与真实 PCB 文件作交叉比较，仅用于离线回放。

## 逐项复核交付物

在 `edge/acceptance/GV` 内把 ZIP 完整解压到新文件夹，进入该文件夹执行以下命令。脚序须独立核实，不从板号推断。

~~~powershell
python -B -X utf8 verify/verify.py --order GV
~~~

VG 包改传 `--order VG`。未布线布局包使用 `--order GV --layout`，应返回 `LAYOUT_ONLY`。布线包应返回 `CHECKED_IN_EDA`，与本机环境匹配时生成含 `report.json`、BOM、坐标、预览与读回数据的新目录。若主动修改工程，请在副本中运行 `python -B -X utf8 verify/verify.py --project EDA/EdgeDeskGV.eprj3 --order GV`，该模式仅检查工程。旧的 5 文件记录不具有新版 25 文件核对范围。文件摘要只比对内容，不能证明报告的来源。

原理图与 PCB 对应 7 个元件、58 个物理焊盘、30 个有网络的引脚和 28 个有意悬空脚。完整复核还把丝印解为 256 位图案，逐页比较 12 个显示帧，核对节奏模型与设计标识。GV 样例为 71 个亮点、37 段图案丝印。重新生成时请用自己的工程再复核。

## AI 和工程接口

[模型运行记录、完整版本与可复跑命令](assistant/README.md) · [从样例 ZIP 核对 J1 和批量用料](../extension/trace/README.md)

- `external.edgedesk.plan` 只整理需求。遇到未知屏幕、供电或主控，会先追问。`checkScreen` 按本人抄下的四个标记检查当前 PCB。`check` 接受已确认的 GV 或 VG。`locate` 会在定位前重读。`open` 需要已安装并激活扩展的可见客户端。
- 配套工具目录包含 [Skill 说明](../extension/skill/SKILL.md)。可让支持 Skill 的 Agent 使用构建后的完整 `extension/out/skill` 目录。配合 [官方 easyeda-cli-skill](https://github.com/easyeda/easyeda-cli-skill) 确认正确的客户端和会话。`SID` 代表已明确核实的会话编号，不是登录凭证。下例标记仅适用 GV 教学样例。
- 电脑可选本地模型提取原文。RP2040 运行轻量节奏分类器，四击产生三个间隔，两类各录两遍。不能据此宣称板上运行 DeepSeek。固件仅接收符合规定的数据帧。未实测 USB 数据口与实体屏幕。

~~~powershell
python -B -X utf8 extension/out/skill/scripts/edgedesk.py panel --idea "做一个叫小叶的工位名牌" --out MyBoard.html
python -B -X utf8 extension/out/skill/scripts/edgedesk.py checkScreen --session SID --markings "GND VCC SCL SDA"
~~~

可选本机模型使用本地 `llama-server` 和合法取得的 GGUF 权重。如果已有本机兼容服务，在根目录运行 `python -B -X utf8 edge/assistant/local_ai.py --html extension/out/demo.html --port 8080 --model 本地模型名称`，将端口和模型名称改为实际值。使用文件启动可把 `--port 8080` 换为 `--server "llama-server完整路径" --gguf "模型完整路径"`。伴随面板仅连接本机。独立模型服务、模型权重和密钥都不包含在分发包中。

## 工程范围与依据

本节的 ED-01A 定制载板为 76.20 × 55.88 mm 双层通孔参考设计，使用初代 Pico H、四针 2.54 mm SSD1306 和两只按键。无锂电池、充电或专用圆屏设计。复核依据是固定的底板规格、实际网表、焊盘、布线及专业版回读。自定义电路、未识别文件和其他屏幕不能套用本工具的结论。

重新构建参考板时可另外使用 [easyeda-eprj3-skill](https://github.com/easyeda/easyeda-eprj3-skill) 的 2.2.13 版本，记录的提交为 `594be6ebd1febc3001fd3aa3787eba7ffbd37b47`。准备好其所需依赖后执行 `python -B -X utf8 edge/hardware/rebuild.py --skill "该技能根目录" --out fresh-boards`。输出目录必须是新的。日常使用和离线测试无需重建底板。

核对资料包括 [Pico 引脚图](https://pip-assets.raspberrypi.com/categories/610-raspberry-pi-pico/documents/RP-008309-DS-1-Pico-R3-A4-Pinout.pdf)、[Pico 数据手册](https://pip-assets.raspberrypi.com/categories/610-raspberry-pi-pico/documents/RP-008307-DS-2-pico-datasheet.pdf)、[B3F 按键](https://omronfs.omron.com/en_US/ecb/products/pdf/en-b3f.pdf)、[CircuitPython 初代 Pico](https://circuitpython.org/board/raspberry_pi_pico/) 和 [四针屏参考资料](https://datasheet.lcsc.com/datasheet/pdf/4cfb1fe29ff7e4fbff30eb4e2a452c3a.pdf?productCode=C5248080)。最终接线按实际采购模组的原厂资料核实。

本项目使用 MIT 许可。专业版扩展依据 [安装说明](https://prodocs.lceda.cn/cn/api/user-guide/using-extension.html)、[菜单与清单](https://prodocs.lceda.cn/cn/api/guide/extension-json.html)、[窗口 API](https://prodocs.lceda.cn/cn/api/reference/pro-api.sys_iframe.openiframe.html) 与 [外部工具注册](https://prodocs.lceda.cn/cn/api/reference/pro-api.sys_externalapi.register.html) 开发。
