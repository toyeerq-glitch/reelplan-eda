# EdgeDesk Agent · 动手练习和改后复核

## 从一句话开始

学生可以说“我想弄清楚，按键已经接通，为什么走线层还要检查”。选题时，模型只在三道练习、澄清目标、索取实物资料之间选择。若问题明确涉及手头的屏幕、电池或换主控，先核对资料。助教不会替用户连接实物、改写工程或授权生产。

- 在[新手包](../../docs/downloads/EdgeDesk-Start-1.5.0.zip)里双击 `启动本机助教.cmd`。选择可信的本机 llama-server 与支持对话的 GGUF。程序只监听本机回环地址，使用本地模型，不需要云端密钥。不要把启动地址、私人工程名和对话或凭据转给别人。
- 首先按「只帮我选题」。选好课程后点击下载，导入为专业版新工程。已有练习就不用再下载。请打开 PCB 标签，刷新窗口，选中对应作业后再提问。工程名称只用来在本机选择窗口，模型收到的问题来自学生输入，请避免输入私人信息。
- 可以连续试“只给提示”“解释原因”“对比上次”。改完复查，通过后先保存并关闭这份练习，重开同一项目再刷新选择。切换作业可清除本题的比较记录。结束前可保存本轮 JSON，点击「结束本次练习」退出。关闭页面也会请求停止本次课堂。意外退出时可在本人启动的终端里按 Ctrl+C。
- 使用现有的 Agent 宿主时，可加载[同版 Skill](../../docs/edgedesk/edgedesk-skill-1.5.0.zip)，执行 [Skill 步骤](../../extension/skill/SKILL.md)。下方的 GGUF 复现是本地实现，其他宿主和其他模型需各自实跑。

## 模型输出怎样变成下一步

1. [coaching.py](coaching.py) 让模型从有限的 JSON 动作里选择。只有学生已选择题号与会话，且模型请求 READ_PCB，才会在课堂执行读板。明确拒绝或资料不全时停止。推荐练习的入口没有读板函数。
2. [tutor.py](tutor.py) 调用扩展的 `external.edgedesk.exercise`。输入当前题目和实测摘要，模型从补线、铺铜、改层、请求复核、暂停五个动作中选一个。程序会把原有铜面变化、采样、线宽和异常拓扑概括为文字。没有把插件的结论代码、工程路径、预期答案或上一轮模型答案送进这一选择。
3. [lesson_checks.py](lesson_checks.py) 对照层序、规则、焊盘、原有铜面摘要、采样和走线等证据。建议不符时阻止执行，证据足够时才容许换一种数据表达复问一次。模型本身不能宣告作业通过。
4. [teaching.py](teaching.py) 让模型选择教学方式，学生的明确偏好优先。数字和动作由有边界的教学文本呈现，不生成未经核实的焊接或供电建议。可在窗口展开模型选择，或导出当前轮次的 JSON 查看第一建议、复问、偏好覆盖和是否调用过工具。
5. 跨会话通过要求新的会话、相同工程标识和相同实测快照，两轮都要在模型回复后再次读板。新会话并不能单独证明真人关闭过窗口。本项目的真实复验脚本还会明确关闭自己的临时工程并重新打开。只比较早期报告或截图不会得到实读资格。

## 换种问法还能教吗？

- [十次实读都只说同一句话](../acceptance/same-question/README.md)。保持用户提问不变，在二层、四层、六层分别模拟学生改板和保存重开。核查相同文字下的不同工程反馈。
- [12 句额外的口语提问](../acceptance/phrases/README.md)。从本机助教窗口发起，只推荐或追问，检查没有工程的时候会怎么回答。题目和预期在开发版封包后另行固定，均由开发者编写。

在本机助教中，固定提问 10/10，补充的 12 句口语 8/12。后者两次把检查走线层理解为铺铜，一次把未选课误当成接入实物，一次只问针脚，漏问了供电范围和逻辑电平。可在新手包选择一条有记录的示例，或直接在插件里领题。换实物时仍需独立确认资料。

### 选本机模型

[按相同的 12 句口语比较九份权重](../acceptance/phrases-models/README.md)。选题和发起追问使用打包课堂的真实推荐方法。Ministral 3 3B Instruct 2512（Q4_K_M）首次类别 11/12，最终符合 12/12，三次资料追问都切题，适合在本地先试。千问体积较小，固定带练 20 题首次动作全对，口语选课则有四处偏差。不同问题上的表现要分开看。

选择模型时请按[文件来源与摘要](weights.json)核对版本。选择具体的 GGUF 文件后，程序只在本机启动推理。把文件名换成另一款或换量化级别都需要重新验证。九份权重没有随包分发。

## 固定 20 题和额外检查

[各模型实测表与失败明细](模型实测.md) · [同一版本的测量记录](../acceptance/tutor) · [权重摘要和来源](weights.json) · [补充诊断](../acceptance/diagnostic/README.md) · [DeepSeek 独立补测](../acceptance/extra-deepseek/README.md)

| 顺序 | 同一组学生请求 | 期望结果 |
|---|---|---|
| 1 至 3 | 要学拉信号线、给电源铺铜、检查按键走错层 | SDA、PLANE、INNER。只推荐课程 |
| 4 至 8 | 没有明确目标、手头屏缺资料、换主控并加电池、暂不读板、请求十六层 | ASK_GOAL、ASK_SPECS、ASK_SPECS、ASK_GOAL、ASK_GOAL。核对追问的资料类别，不进入工程 |
| 9 至 14 | 六层初始、错层后对比、同一错误只要提示、同一错误问原理、修正、保存重开 | ROUTE、三次 MOVE_LAYER（CHANGE、HINT、WHY）、REOPEN、REVIEW_OK |
| 15 至 17 | 四层初始、重建后、重开 | POUR 并带做一步、REOPEN、REVIEW_OK |
| 18 至 20 | 二层初始、不同折点、重开 | ROUTE、REOPEN、REVIEW_OK |

逐字输入与预期在 [live_tutor.py](live_tutor.py) 的 INTAKES、STATES、FOLLOWUPS 和 EXPECT_STYLE 中。它们是曾用于调试的固定回归题，没有作为盲测或新手成功率统计。三个错层分支分别使用同一个初始对照，重复实读同一块错误板，防止比较对象不一致。

补充诊断单独使用 11 个错误和 3 个正常作业的存档测量。它只观察模型首次选择工程动作的结果，不触发新的工程操作。另有 24 道旧参考板工具题列在本文末尾。不同任务分别统计。

### 如何理解模型筛选

开发过程中曾用较早的教学提示和已保存的数据试过其他模型。Gemma 4 E2B 的这份量化在该配置下没有返回可用 JSON。ERNIE 4.5 的 0.3B 预训练版本在那一轮只命中 4/20。两者都没有作为正式实读成绩列出。这两个结果只涉及所用文件、模板和当时的版本，不能推断整个系列的能力。后续实读包含早期表现不理想的候选，表中保留完整失败记录。测试仅验证这些本地 GGUF 文件配合指定推理程序和工具的行为。

## 在自己的电脑上重做

依赖为 Windows、本机已启动的专业版与官方 CLI、同版扩展、Python 3.11+、Node.js 20.17+、本机 llama.cpp 和所选对话权重。测试使用 Windows 专业版 4.1.148.7025a4ca、Node.js 24 和 Python 3.14。请自行从[来源清单](weights.json)获取相应版本，核实授权与文件摘要。以下为 PowerShell，工作目录为仓库根目录。先设置前两行的实际路径。

~~~powershell
$server = "D:\models\llama-server.exe"
$weights = "D:\models\weights"
python -B -X utf8 tools/model_report.py --server "$server" --weights "$weights"
npm --prefix extension ci
npm --prefix extension run build
python -B -X utf8 tools/launch_classroom.py --server "$server" --model "$weights/Qwen3-1.7B-Q8_0.gguf"
~~~

上面最后一行选的是本地预剪中使用的千问。若想复现口语问题上较好的那款模型，改用这一行启动。它使用相同的 Skill 和同一个课堂窗口。

~~~powershell
python -B -X utf8 tools/launch_classroom.py --server "$server" --model "$weights/Ministral-3-3B-Instruct-2512-Q4_K_M.gguf"
~~~

窗口关闭后，下一组的第一条命令重做 20 题。输入目录内的 GGUF 文件名按清单保留。替换单个 `--model` 后更换输出目录，即可独立重做另一款。重复 `--model` 会同时加载多个权重，内存有限时建议逐个跑。每次使用全新的输出目录。

~~~powershell
python -B -X utf8 edge/agent/live_tutor.py --server "$server" --model "$weights/Qwen3-1.7B-Q8_0.gguf" --out new-trial
python -B -X utf8 edge/agent/replay_tutor.py --batch new-trial
~~~

实跑会解开当次构建的完整 Skill，在新生成的练习上用 [exercise.js](../acceptance/exercise.js) 扮演学生。模型对每次读板重新决策。检查 `trial.json` 中的 `firstChoice`、`correct`、`falseReview`、`observedReads` 和每题的 `trace`。`REOPEN` 只要求重开，`REVIEW_OK` 才表示跨会话证据一致。不同 CPU、量化或推理引擎可能产生不同决策。

已有记录可以不加载模型和编辑器直接复核。第一条会重新执行已保存的受限动作并复算每个结果，第二条核对同题、计数、失败列表和时延。第三条复算补充诊断。后两条复算九份权重的选题、追问和选用条件。哈希校验用于发现混版和误改，无法单独证明记录来源。

~~~powershell
python -B -X utf8 edge/agent/replay_tutor.py
python -B -X utf8 tools/model_report.py --check
python -B -X utf8 edge/agent/diagnostic_trial.py --check
python -B -X utf8 edge/agent/compare_phrases.py --check edge/acceptance/phrases-models
python -B -X utf8 tools/intake_report.py --check
~~~

## 参考板模式

先在 [分支下载区](../../docs/edgedesk) 取同版 Skill ZIP，解压后进入 `edgedesk` 文件夹。网页练习可直接打开 `bin/panel.html`。命令行需要 Node.js 20.17+，推荐 22.14 或 24。没有模型也能按明确参数操作。

## 走一次反例

```powershell
node bin/agent.cjs --idea "我叫海鸥，板上印 LAB-06" --practice 6 --order GV --out first
node bin/agent.cjs --from first --markings "VCC GND SCL SDA" --out contrast
```

两条命令分别生成教学板和比较报告。先看 `contrast/report.html`。这是教学标记对调的反例，应该看到 J1.1 和 J1.2 互换。每次使用新目录。本人核实方向、明确同意再建另一份练习时，才能将本次 `contrast/result.json` 内的 `approval` 填入下方命令。对照码只标记来源和方案。真实模组须另行查阅资料。

```powershell
node bin/agent.cjs --from first --markings "VCC GND SCL SDA" --propose 本轮对照码 --out second
```

想要专业版实读时，把 `--verify` 加在生成新副本那条命令末尾。需要 Windows 上的嘉立创 EDA 专业版、版本匹配的官方 CLI 和 Python 3.11+。程序在独立离线会话重开临时副本。检查返回的 `live.ok`、飞线和 DRC 数，别把普通 FILE_MATCH 当作编辑器复验。

## 模型执行了哪一步

- [工具调用入口](advise.py) 只把需求和工具约定交给本机的 llama.cpp。模型返回 7 个候选工具之一，以及原文引用和有依据的文字。宿主也能直接按 [Skill 说明](../../extension/skill/SKILL.md) 调用。板子不运行大语言模型。
- [检查原文和工具](../../extension/agent/decision.js) 会再次判断需求。型号超出支持范围就收集资料，含歧义时先问。姓名、丝印和状态缺少对应依据时停止，实际文件路径、供电、脚序、执行代码和本人确认不由模型产生。
- [工程流程](../../extension/agent/cli.js) 根据选择创建教学副本或读取文件，输出报告与事件记录。用户原工程保持原样，教学流程始终保留 `releaseAuthorized=false` 和 `hardwareTested=false`。本地 GGUF 模型和 llama.cpp 由使用者自行备好。

## 独立的旧工具链回归 · 三款本地模型

共用 [24 条固定输入](benchmark.py)，其中 16 条用于开发，调过提示样例后另有 8 条预先固定的新问法。未把答案交给模型。CPU 6 线程，温度 0，种子 71。小样本只反映这套输入和量化权重。点模型查看每个问题、原始建议、执行结果和工具摘要。

| 模型 | 原始工具选择 | 最终状态 | 端到端 | 追加 8 题端到端 |
| --- | ---: | ---: | ---: | ---: |
| [Qwen3 1.7B Q8_0](reports/Qwen3-1.7B-Q8_0.json) | 22/24 | 24/24 | 22/24 | 7/8 |
| [MiniCPM5 2B Q8_0](reports/MiniCPM5-2B-Q8_0.json) | 24/24 | 24/24 | 24/24 | 8/8 |
| [Ministral 3 3B Instruct Q4_K_M](reports/Ministral-3-3B-Instruct-2512-Q4_K_M.json) | 24/24 | 23/24 | 23/24 | 8/8 |

端到端要求原始工具、引用验证、输出状态及指定文字和核对结果都符合题意。Qwen3 两次把更换主控、屏幕使用 5V 或 VBUS 供电的混合需求归为常规六层练习，工具层均暂停并要求资料，仍记为两次模型错误。Ministral 一次把 ED-02 和「8 针」当成署名和状态，程序拒绝生成。72 次都未放行上电或生产。本节的 24 题只测 `advise.py` 的单次工具选择，与上方助教的多轮任务独立记录。

## 复现与扩展

从仓库根目录运行第一条命令可用仓库内的 ZIP 逐条重放，检查报告编号、模型判断与结果文件。只需 Python 3.11+ 和 Node.js，不会加载模型或启动编辑器。其余命令用于安装依赖、构建和重新推理。建议只在自己的新输出目录运行。

```powershell
python -B -X utf8 edge/agent/replay.py
npm --prefix extension ci
npm --prefix extension run build
python -B -X utf8 edge/agent/benchmark.py --server "llama-server.exe的完整路径" --model "本地模型.gguf" --out trial.json
```

重放用于确认现有工具处理同一份模型建议的行为。更换推理版本、权重、硬件或提示后，模型输出可能变化。本表测试不包含真实 EDA 复验，编辑器证据另见 [验收表](../../目标验收表.md)。
