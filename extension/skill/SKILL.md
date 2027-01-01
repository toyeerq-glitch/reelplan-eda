---
name: edgedesk
description: 嘉立创 EDA 专业版新手 PCB 设计助教。二层布线、四层电源面、六层指定层纠错，在同一份练习上改后复查，并核对四针屏幕的实际标记。Use EdgeDesk for guided PCB exercises, EasyEDA Pro CLI, readback and feedback on ED-01A .epro2 or .epcb2, pin-order checks and optional Gull display previews.
---

# EdgeDesk

在安装后的本 Skill 目录运行命令。和用户使用同一种语言，交付可点击的本地文件。Node.js 需 20.17 或更新版本。网页、教学导出和文件检查离线可运行。需要真实 EDA 复验时再使用 Python 3.11+、官方 easyeda-cli Skill 与匹配的嘉立创 EDA 专业版。没有对应环境时如实报告哪一步没做。

## 首选流程：陪学生亲手画一块板

1. 先问清学生想学的操作。仅想做小屏且没有多层需求，建议从二层接线开始。听到真实模组、供电或硬件替换要求时，先收集引脚图、额定电平和接口资料。教学板只针对 ED-01A，不能用默认教学脚序代替实物。
2. 学生明确要二层、四层或六层动手题时，调用 `--task` 创建新目录。已有练习时优先复查，不重复生成。将 `.epro2` 绝对路径交给学生，指导在专业版导入新工程并切到 PCB 标签。实训题和 `--practice` 的完整参考板用途不同。
3. 按官方 easyeda-cli Skill 核查版本、doctor 和当前目标会话。只在明确对应的会话调用 `exercise`。不要猜 SID、自动切换到用户的其他板或把模型建议当成读数。通过真实插件读到 `liveCheck=true` 后才引用数字。退出码 3 表示需要继续处理，先看 JSON。只有文件时运行 `--task N --pcb`，明确说明文件自查无法判定 DRC 和是否完成。
4. 先引用学生当前这块板的一条实测依据，再给一个动作，等他改完再读。每次保留 `document`、`snapshot`、飞线、DRC、目标层和填充。`document` 改变就停止对比。读到 `WRONG_COPY` 提示找回对应的 EDU 丝印。模型如果认为已经完成，而已读到的规则尚不满足，应以测量为准。
5. 对照本轮与上轮，先查目标网络。二层的 SDA 要从 J1.4 到 R2.1，顶层走线允许不同折点。四层须保留 L2 的 GND 并在 L3 建 3V3 覆铜，确认五个焊盘连通和实际填充。本课在孔间取 153 个采样点，要求至少 60% 命中，不能据此推断铜面积或实际电流能力。六层的 KEY_A 从 U1.22 连到 SW1.1，指定物理 L3，EDA 内部层号为 16。保留按键短线，留意多余分支、线宽范围内重叠的折返和规则改动。保护原有 L2 地铜，六层还应保护 L4 电源与 L5 地铜。`otherPlanesUnchanged=false` 时请学生先复原误改的铜面。边框和实铜不一致，提示重建后复读。此处 L3 是教学要求，不能直接推广为最佳布线层。飞线和 DRC 为零时仍可能有 `LAYER_HOLD`。解释这是练习约束，不能推出硬件一定失效。
6. `TASK_CHECKED` 只说明本次练习符合要求。请学生保存并重开，再核对同一工程和快照。未观察到重开复查，不能说已经重开。只读板，绝不代画学生这一步，不自动打样、接电或批准生产。

    node bin/agent.cjs --task 2 --out work2
    node bin/agent.cjs --task 4 --out work4
    node bin/agent.cjs --task 6 --out work6
    python -B -X utf8 scripts/edgedesk.py exercise --layers 6 --session SID
    node bin/agent.cjs --task 6 --pcb "学生保存的练习.epcb2" --out check6

## 本机助教窗口

学生想自己领题、提问和反复练习时，已有本地 llama.cpp 和对话型 GGUF 权重可用下方命令。无参数时弹窗选文件，或以 `--server` 和 `--model` 指定。窗口不依赖云服务。要从这里下载练习，需有 Node.js 20.17 以上版本。只选题不需要启动 EDA。

    python -B -X utf8 scripts/classroom.py

只从可见会话中列出窗口名，由学生手动刷新和选中。请先核对工程和 PCB 标签。换作业时点「换一份作业」。每轮提示可选只给线索、说明原因、下一步或比较变化。学生不想剧透时，保留层号和完整走法供其自行展开查看。结束前可保存本轮 JSON。退出后对比记录清空。退出或关闭页面后，助教会请求关闭本次本地服务。异常关闭时保留终端，可按 Ctrl+C 结束，空闲 30 分钟也会退出。首页只可由本机启动器打开，不要转发地址。

## 本地模型带练（可选）

已有 Agent 宿主时，由宿主按上面的步骤选择工具。想用现有的本机 GGUF 模型带练，可以运行下面的备选入口。它在回环地址临时启动 llama.cpp，离线推理，退出后关闭自己的服务。不上传电路文件。只把提问、所选题目和必要的测量值交给本机模型。服务路径、模型路径、工程会话号和输出文件由本人或宿主指定。无须 API Key。下方的 MODEL、SERVER 和 SID 要替换为实际位置和经确认的会话。

    python -B -X utf8 scripts/tutor.py --server SERVER --model MODEL --recommend --idea "我想学会给地和电源铺铜" --out topic.json
    python -B -X utf8 scripts/tutor.py --server SERVER --model MODEL --layers 6 --session SID --idea "帮我检查现在这一步" --out read01.json
    python -B -X utf8 scripts/tutor.py --server SERVER --model MODEL --layers 6 --session SID --previous read01.json --idea "我改过了，请再看一次" --out read02.json

`--recommend` 只推荐题目，不会创建工程。学生描述了具体学习操作，模型先判成泛聊或者误当成要接实物时，可单独复问一次。明确的实物、换件和供电规格请求始终优先核实资料。遇到实际硬件请求，模型从与原话相关的资料类别中选择一个追问，不给接线或上电建议。练习时模型先决定是否要读板，读到结果后再选下一步。建议与实测冲突时阻止执行，并可用另一种数据表达复核一次。`trace` 保留每次模型建议和采纳情况。出现 `MODEL_HOLD` 时请用插件的读数人工复查。`dialogue` 由同一模型结合学生问题、实测和前后变化选择反馈类型，事实和动作来自有界的教学内容。显式偏好优先，`styleFiltered` 标记偏好覆盖。`COMPARE` 会真实再读一次以排除模型推理过程中板子被改动。`REOPEN` 后请保存、关闭、重新打开同一项目，将新的会话号和上一份通过测量的报告传入下一轮。`REVIEW_OK` 仅代表在不同会话读到了相同项目标识和检查快照。未确认原会话已经关闭时，不声称学生已关过编辑器。本机 JSON 摘要用于发现误改，不能证明记录来源。决不能用他人提供的旧报告代替本轮实读。不会向当前板写入数据。

## 对照板、定制和其他工具

- 若用户要看时钟、预算、提醒或屏幕样式，使用 DESK。若用户要生成练习文件，区分 LAYOUT 双层未布线、LAB4 四层地与电源、LAB6 六层教学、COLOR 独立 ED-02 彩屏教学板。电池、改尺寸、其他显示器、触摸与无线等不支持的工程需求用 SPECS 收集专用资料。
- 先看完整需求。更换控制器、型号不明、非 3.3 V 逻辑、VBUS 直接供屏等情况优先 SPECS，即使同一句里还提到练习或看预算。用户若还想试时钟，可另开一个目录只运行 --desk，明确区分软件预览与硬件适配。
- 普通想法缺实物信息就先 ASK。检查已有 .epro2 或 .epcb2 用 CHECK。不要根据型号臆测脚序。讲清楚电脑上的自设预算与手动累计用量，不能说读到了服务商余额。屏上提醒只按计时器工作。
- 每次选择一个新输出目录。用 --idea 传用户原话。给出结构化建议时按 `node bin/agent.cjs --schema` 新建本地 UTF-8 JSON，传入 --action。tool 只填上述枚举，quote 复制一段包含相应需求的连续原文。name、tag、a、b 逐字摘自对应字段，最多八字，缺项写空字符串。严禁加入路径、命令、引脚或授权。
- 仅在用户明确要求练习时才可生成练习工程。可直接用 --practice 指定，不要同时传矛盾的模型建议。用户要求核验实际飞线、DRC 或要求全程工程复验时，把 --verify 加在本次生成命令上。它会在新离线会话重开一次性副本，绝不向外部上传工程。文件检查本身不启动编辑器。
- 检查 --out 下的 result.json、report.html 与 events.jsonl，按实际返回状态继续。ASK 和 SPECS 要追问或收集图纸。LAYOUT_ONLY 仍有飞线。POWER_HOLD 先停并定位脚号。FILE_MATCH 只覆盖文件比对，只有 live.ok 为 true 才可以引用本次复验数字。先读 result.json，即使 Node 的退出码为 0，也要检查 status 和 releaseAuthorized。VERIFY_FAILED 不能继续放行。不要使用已失败目录或回写原始工程。

## 可选的本机模型

宿主已经能选择工具时直接使用上面的流程。希望离线试用本地 GGUF 时，使用本机已有的 llama.cpp 和权重。模型仅接收需求原文。工程文件路径和实物标记只交给本地核对程序。不要替用户下载权重。这里的 advise.py 只运行一轮，不接受模型发来的新参数或脚本。模型可能选错，核对 result.json 中的 decision 和 status。

    python -B -X utf8 scripts/advise.py --server "llama-server.exe 的完整路径" --model "模型文件.gguf" --idea "帮我做一份六层教学板，名字叫海鸥。" --out lesson-ai

## 从练习进入复核

以下命令展示不同意图。示例参数不能填入真实用户的确认字段。

    node bin/agent.cjs --idea "我想做一个四针小屏桌牌" --out questions
    node bin/agent.cjs --practice 2 --out layout
    node bin/agent.cjs --idea "我叫海鸥，板上印 LAB-06" --practice 6 --order GV --out lesson
    node bin/agent.cjs --practice 4 --order GV --out four
    node bin/agent.cjs --practice color --out spi
    node bin/agent.cjs --desk --out desk

有文件就用 --pcb。四针标记由用户或原厂资料提供，正面朝自己、排针在上，从左到右抄录。未知时不传标记，等待 ASK_MARKINGS。J2 八针板只做文件核对，不得把八个 J2 序号套到屏幕的 13 针排线上。四针 J1 严禁直插彩屏。

    node bin/agent.cjs --pcb "已保存.epcb2" --markings "GND VCC SCL SDA" --out pins
    node bin/agent.cjs --from lesson --markings "VCC GND SCL SDA" --out mismatch

只有用 --from 对未改动的六层教学目录做对照且仅 J1 的供电与接地互换时，才可能返回 approval。先告诉用户发生了什么、拟切换到哪个参考版本、原文件将保留。等待本人明确同意此次生成副本后，再把同一轮返回的码用于 --propose。对照码只标识方案，并不证明用户同意，模型不能代替确认。用户在自己机器上改过的文件只能用 --pcb 核查。

    node bin/agent.cjs --from lesson --markings "VCC GND SCL SDA" --propose 本轮对照码 --out twin

复述新旧匹配数与实际 diff.changedNets，说明铜线也已切换。不给出投产许可，不能声称已经点亮实物。练习只交工程，中文名和状态文字用于交互面板及固件，板上可见内容是板号与图案。要继续做可定制的四针节奏屏，使用下面的交互面板，让用户自己核对布局。

## Translate a request

Keep the user's words intact in --idea. The optional --candidate file is UTF-8 JSON with only name, tag, a, b and icon. Use exact quotations for the first four. Omit anything not explicitly stated. An icon may be orbit, chip or sprout. Never pass commands, credentials or circuit parameters. Candidate text is advisory.

For a local conversation with no connected editor, write a new file and give the user a clickable link.

    python -B -X utf8 scripts/edgedesk.py panel --idea "名字是小叶，丝印 LEAF，状态是专注和休息" --out MyBoard.html

This action only prepares a local HTML file. The panel evaluates the request when opened. It does not establish a connection or create a routed PCB on its own.

For a verified, already connected Pro CLI session, substitute its actual ID for SID.

    python -B -X utf8 scripts/edgedesk.py plan --session SID --idea "名字是小叶，丝印 LEAF，状态是专注和休息" --out NewBoard.html
    python -B -X utf8 scripts/edgedesk.py help --session SID --name check

Use the official easyeda-cli skill for client selection, doctor and session inspection. Never guess the target session. In a matching visible window with the native extension installed and activated, use the following to display the panel directly.

    python -B -X utf8 scripts/edgedesk.py open --session SID --idea "给我的桌面做一块名牌"

An init or plan call can register the session-only tools. A session registration is not an installed extension. If open is unavailable, return the local panel. Never change external-interaction permissions or sign in for the user.

## Decide what can be built

- CONFIRM_SCREEN means the ED–01 reference is a possible starting point. It does not mean the physical display is known. Make clear the reference requires an original Pico H, Micro-USB and a 3.3 V SSD1306 128 × 64 module with four 2.54 mm I²C pins. The user checks voltage, outline, pin pitch and markings.
- NEED_SPECS is a design hold. For example, a 46 mm round AMOLED with a 31-pin FPC needs exact drawings, connector side, pin table, supplies, sequence, SoC, antenna and programming information. Export the checklist in the panel. Do not substitute the four-pin board.
- Face the display toward the viewer, with the pin row at the top. GV is GND, VCC, SCL, SDA. VG is VCC, GND, SCL, SDA. If the order is unknown or unsupported, request a clear photo or the exact manufacturer's drawing. Do not infer from screen color, price or online examples.
- Show the unconnected layout and the calibration paper first. Let a human check physical clearance, USB orientation, pin order and button placement. Never automate their confirmation boxes. Changing text, icon, learned rhythm, or order invalidates the previous approval. Never write into a user’s existing project. No production order is part of this workflow.

## Check the actual display connector

Use only markings the user independently read from the real module or its drawing, with the screen facing the user and pins up. Never infer them from the PCB, name, example or saved project. Pass the four markings verbatim. Example for a training fixture only.

    python -B -X utf8 scripts/edgedesk.py checkScreen --session SID --markings "VCC GND SCL SDA"

A HOLD with liveCheck false means that no board comparison was made. If a live comparison produces a snapshot, use the returned order and snapshot for locate. Rerun after changes. Never report measured hardware compatibility.

## Check a board

After the user explicitly supplies the module order, open the target PCB tab. The example below assumes a confirmed GV module. Substitute the actual order and snapshot from the same session.

    python -B -X utf8 scripts/edgedesk.py check --session SID --order GV
    python -B -X utf8 scripts/edgedesk.py locate --session SID --order GV --snapshot ACTUAL_SNAPSHOT --ref J1

The check reads the active PCB. The locate action selects and zooms to an existing designator. Re-read after any board or net change. Exit status 3 means a hold. Missing inputs or an unavailable client are not successful checks. PCB_CHECKED covers the PCB only. For the full personalized package use the extracted root and the independently confirmed order. This command applies only to a GV module.

    python -B -X utf8 verify/verify.py --order GV

For an unconnected layout package append --layout to the verify.py command. Keep LAYOUT_ONLY separate from a routed board. A current routed package report contains 25 file digests. Compare it to the extracted root in the local panel. A five-file record covers the EDA originals only.

Describe the actual readback, DRC groups, ratlines and limits. The draft should have 24 ratlines. A finished reference has 58 pads, including 28 intentionally unused, and zero ratlines. Treat those as targets and never substitute them for a fresh result. A clean editor result does not prove hardware bring-up. A browser can optionally fit two rhythm centroids before export. The RP2040 runs inference and can learn again with the two on-board buttons. Use the packaged skin.bin and rhythm.bin together. Any large-model replies run on the computer and reach the screen as pixels.
