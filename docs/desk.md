# 工程核对台｜换线尺 ReelPlan 1.1

工具生态赛道　#嘉立创EDA AI生态热身赛

[看 1 分 57 秒演示](https://toyeerq-glitch.github.io/reelplan-eda/desk/video.html) · [浏览 5 份离线记录](https://toyeerq-glitch.github.io/reelplan-eda/desk/index.html) · [验收表](acceptance.md) · [从专业版取数](desk-export.md) · [连接核对方法](desk-netcheck.md)

**客户说要 Type-C 充电，但制造表里只有两针排针。跟单员该问什么？工程师只替换了一只电阻，生产人员手里的旧扫码记录还能说明什么？** 核对台依次把这两个问题追到工程和旧工单，保留录入条件、依据、计算结果和人工复核项。

## 从哪里入手

- **跟单**　选「555 呼吸灯」，点 J1。制造表与坐标表都在第 8 行。J1.1 是 VLOAD，J1.2 是 GND。默认先问充电功能的交付范围。选择「必须板载」后，缺少板载依据的项目变成需处理。选择「允许外置」后，继续核对模块、线束和交付方。输入人工说明也不会自动认定配套齐全。
- **工程**　切换「指示灯板 · 改料后」，打开「改版对比」。A1 与 A2 的坐标文件相同，14 个引脚的网络分组和受检 IPC 引脚字段一致。唯一变化是 R1 的原始料号从 `RP-R0603-1K` 变为 `RP-R0603-1K-ALT`。同封装、同阻值也必须重新确认指定料号。
- **生产**　展开旧工单追溯。在模拟工单 I 的第 3 槽，I-01 误读为 `R-10K`，I-02 纠正为 `R-1K`。旧版 R1、R2 同槽，改版后 R2 保留原料，R1 另需新料。旧机台没有该新料的供料器登记。另一个板号的工单 S 不在本次版本对照范围。
- **复核**　10 张板由一种料 20 颗变成两种料各 10 颗。4 槽容量不足，试改 5 槽，新需求可排，基准版动作按新需求回放仍会报 `missing_part`。切到交接单，下载文本、核对记录或完整离线报告，用相同输入重算。

**两种对照各有用途。** 旧工单追溯读取实际排程器生成的多板动作和扫码输入，保持旧机台、旧批量和旧动作不变。旁边的容量试算使用同一组可调整参数，分开求解前后版，再把试算得到的旧动作交给 G4 独立回放。试算仅考虑单板单面、空机、每种一槽、料量充足。复杂的锁槽、宽盘和机台约束应使用[完整排程器](../README.md#安装与快速复验)。任何试算结果都不能替代新工单审核。

## 本机使用

在[源代码](https://github.com/toyeerq-glitch/reelplan-eda)根目录使用 Python 3.10 或更新版本。基础功能只需标准库。执行后浏览器会打开随机本机端口。按 Ctrl+C 停止服务。

```console
python -X utf8 -m reelplan.desk serve --picker
```

- 有嘉立创 EDA 专业版时，先保存并打开客户端。点「导入工程」中的「专业版取数」，填板号与版次，使用系统对话框选择本人的 folder 格式 `.eprj3`。程序只打开离线临时副本，读完检查会话已关闭与原工程摘要未改变。取数后请下载快照，以便下次复验。
- 没有桌面文件选择器或 Tk 时，去掉 `--picker`，使用[取数命令](desk-export.md)生成快照，再导入本版与可选上版。网页不会接收指定服务端文件路径的请求。
- 没有客户端时可使用内置案例，或导入同一板的 BOM 与贴片坐标文本。支持 UTF-8 和带字节序标记的 UTF-16，列名见[格式说明](input.md)。只有两张表时，缺少的网表、来源和检查记录会明确标出，容量试算暂停。
- 机器上已安装 wheel 时也可运行 `reelplan-desk serve --picker`。仓内工程文件、补充视频、模型权重和开发测试独立于 wheel。

离线 HTML 是可查询的已保存记录。网页可切换、定位、查依据和导出，重新计算、更改参数和调用模型须启动本机服务。来源摘要只用于发现材料差异，不提供签发人身份保证。

## 可重跑的验收案例

每次指定一个尚不存在的输出位置。`check` 保存 `review.json`、`handoff.txt`、`index.html`。有需处理项返回 3，输入错误返回 2，否则返回 0。**退出 0 仍可能有待确认项。** `verify` 返回 0 表示整份核对记录与重算结果一致，包括已发现的异常。

| 输入 | 核心预期 | 退出码 |
|---|---|---:|
| `airlight` | 15 个位号，37 脚，10 个网络，8 个过孔，4 项待确认。J1 非贴片，保留原理图警告 | 0 |
| `airlight --boundary onboard` | 缺少要求的板载依据 | 3 |
| `indicator` | R1、R2 均为指定原料，4 槽可排 | 0 |
| `change` | R1 换料，旧单第 3 槽，4 槽不足，旧单复验缺料 | 3 |
| `change --slots 5` | 新试算可排，重复回放基准版动作仍缺新料 | 3 |
| `sensor` | J1、J2 单列手焊，4 个应贴位号，C1 与 C2 共需 20 颗 | 0 |
| `mismatch` | 仅在内存将 PCB 的 C1.1 从 VLOAD 改为 GND，保留原摘要。查出来源冲突、网络拆分和合并 | 3 |

```console
python -m reelplan.desk check --sample airlight --out out/desk-airlight
python -m reelplan.desk check --sample airlight --boundary onboard --out out/desk-onboard
python -m reelplan.desk check --sample indicator --out out/desk-indicator
python -m reelplan.desk check --sample change --out out/desk-change
python -m reelplan.desk verify --sample change --report out/desk-change/review.json
python -m reelplan.desk check --sample change --slots 5 --out out/desk-five
python -m reelplan.desk check --sample sensor --out out/desk-sensor
python -m reelplan.desk check --sample mismatch --out out/desk-net
python -m reelplan.desk showcase --out out/all-desk-records.html
```

**同版复采对照**　仓内指示灯板在专业版的第二次独立读取中，IPC 原文第 5 行的时间注释改变，文件摘要也应改变。位号与受检引脚字段没有变化。[保留记录](../evidence/desk/recapture.json)仅存两次摘要和差别，复算时可由仓内快照还原该次对照。

**自己的改版**　选择板号与变体一致的前后版。锁料使用 `R1=C25804` 格式，区分大小写。`--separate` 只接受明确非贴片、资料无冲突的工序依据。以下示例使用公开的两份真实快照和归档批次，预期返回 3。

```console
python -m reelplan.desk check --input examples/desk/indicator-a2.json --previous examples/desk/indicator.json --order examples/desk/order.json --need "R1=RP-R0603-1K" --separate "J1=单列手工装配" --quantity 10 --slots 4 --out out/desk-own
```

网页的「CLI 快照」允许分别选择 `problem.json`、`plan.json` 和可选的 `scans.json`。命令行的 `--order` 接受一个 JSON 对象，三个同名字段分别放原始对象，见[示例](../examples/desk/order.json)。核对台不读取其中描述的本机路径。先在原批次重放，再按板号、基准版次、变体、原表字节摘要和逐位号装配属性匹配。旧单没法匹配时请单独导入工程定位原因。现场扫码应同时绑定需求与动作单摘要，未绑定记录只作演示。

## 模型边界

**不用模型也能完成核对、追问和交接。** 规则支持有限的 555、LED、供电、Type-C、充电方案和逐位号锁料。否定句、互斥要求、未识别规格会保留给人处理。器件匹配只能提供局部依据。任意自然语言、替代料批准和安规判断不在支持范围。

「模型设置」只在用户确认后起草追问。按岗位与问题类别归组，模型只读取编号、岗位、优先级、固定主题及词表。客户原文、工程文件、原始料号、具体位号和交付备注不会放入模型请求。生成后逐项校验编号、覆盖、主题与用词。失败时保留原规则追问。草稿不写入原始结论，仍需人工校对。交接单、核对报告与快照本身包含工程资料，转交前请检查内容。

**本机实测**　使用 llama.cpp b13729 的 `llama-completion`，配合 [DeepSeek-R1-0528-Qwen3-8B Q4_K_M](models.md) 权重，运行时禁用联网与 GPU 卸载，4 个 CPU 线程，种子 27。路径按本机调整，模型和程序由操作者自行选择与取得。

```console
python -m reelplan.desk serve --picker --llama-completion PATH/llama-completion.exe --gguf PATH/DeepSeek-R1-0528-Qwen3-8B-Q4_K_M.gguf
python -m reelplan.desk draft --sample change --llama-completion PATH/llama-completion.exe --gguf PATH/DeepSeek-R1-0528-Qwen3-8B-Q4_K_M.gguf --out out/change-questions.json
```

| 实测输入 | 关联待办 | 草稿 | 单次运行时长 | 可查的输入和回答 |
|---|---:|---:|---:|---|
| 555 呼吸灯 | 4 | 4 | 35.29 秒 | [记录](../evidence/desk/airlight.json) |
| R1 改料 | 5 | 4 | 26.96 秒 | [记录](../evidence/desk/change.json) |
| C1 模拟换网 | 11 | 7 | 49.44 秒 | [记录](../evidence/desk/mismatch.json) |

计时仅代表这一轮本机推理，包含模型启动。模拟换网中的五条网络差异共用一条问题，五个原始编号全部保留。曾有一次模型只问采购需要什么资料，未点明料号，已被[拒绝](../evidence/desk/rejected.json)。引入主题词表后重新测试。三组样本的格式和关联通过不能推导出通用准确率。

**可选云端**　在本机页面检查匿名请求体，再填写本次 DeepSeek API 密钥，勾选确认。只请求固定的 [DeepSeek 对话接口](https://api-docs.deepseek.com/zh-cn/api/create-chat-completion/)，不跟随重定向。程序不保存密钥或访问日志，服务商可能按账户收费。云端适配完成了模拟响应和错误路径测试，未计作真实推理通过。上述三组结果来自本机权重。旧版手册检索的 [11 份模型兼容性测试](models.md)独立统计。

## 工程与案例来源

- [嘉立创公开招股材料](https://disc.static.szse.cn/disc/disk03/finalpage/2026-07-30/67b3d36a-633d-4a95-9b15-d111365d4a75.PDF#page=131)在业务与生产流程部分介绍工程资料审核、生产与客户确认。[嘉立创的 BOM 与坐标表说明](https://www.jlc.com/portal/server_guide_17103.html)给出资料配合要求。这里的跟单、工程、生产分工是演示场景，不代表嘉立创内部制度或试用结果。
- 两块指示与传感器样板出自[仓内原创工程](../hardware/README.md)。[555 快照](../examples/desk/airlight.json)取自作者的报名练习板，原练习把充电部分留给外置模块。把客户原话与板级资料分开核对，就能暴露这个交付边界。此例仅作核查输入，未制板、未通电，不能据此搭接电池。工程借助官方 [EPRJ3 工具](https://github.com/easyeda/easyeda-eprj3-skill/tree/594be6ebd1febc3001fd3aa3787eba7ffbd37b47) 与客户端器件库，附[上游许可](../examples/desk/LICENSE-upstream-MIT.txt)。核对台只附脱离本机路径的读数与画布。
- 取数沿用 [嘉立创 EDA CLI Skill](https://github.com/easyeda/easyeda-cli-skill/tree/0bbcd31e0903db6b4ca2db35129d8a68fea27bb0)。[EasyEDA SuperBuddy](https://github.com/kianwa/EasyEDA_SuperBuddy/tree/1855abc2665331161f90c5ddce19718197ecf056)提供设计和改版等能力。换线尺关注交给生产的用料和历史动作能否经得住改版复验，评估方式是拿原始输入找出可重现的差异。没有做同场精度或速度排名。
- 连接核对使用端点分组与 IPC 器件引脚字段。未从 Gerber 反向提取铜皮，未验证整板几何相同、功能、电池安全或实物导通。以当前证据不能宣称完成制造几何全等价核验。
