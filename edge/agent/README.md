# EdgeDesk Agent · 从需求到可复核文件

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

## 三款本地模型

共用 [24 条固定输入](benchmark.py)，其中 16 条用于开发，调过提示样例后另有 8 条预先固定的新问法。未把答案交给模型。CPU 6 线程，温度 0，种子 71。小样本只反映这套输入和量化权重。点模型查看每个问题、原始建议、执行结果和工具摘要。

| 模型 | 原始工具选择 | 最终状态 | 端到端 | 追加 8 题端到端 |
| --- | ---: | ---: | ---: | ---: |
| [Qwen3 1.7B Q8_0](reports/Qwen3-1.7B-Q8_0.json) | 23/24 | 23/24 | 22/24 | 7/8 |
| [MiniCPM5 2B Q8_0](reports/MiniCPM5-2B-Q8_0.json) | 24/24 | 24/24 | 24/24 | 8/8 |
| [Ministral 3 3B Instruct Q4_K_M](reports/Ministral-3-3B-Instruct-2512-Q4_K_M.json) | 24/24 | 23/24 | 23/24 | 8/8 |

端到端要求原始工具、引用验证、输出状态及指定文字和核对结果都符合题意。Qwen3 漏判 VBUS 供电要求，工具层成功转到 SPECS，这一题仍计为模型失败。Qwen3 和 Ministral 各有一次把 ED-02 或针数当作署名、丝印或状态，均被拦下。三次都没有输出错误工程。72 次中没有一次把工程标为已经上电或许可投产。

## 复现与扩展

从仓库根目录运行第一条命令可用已发布的 ZIP 逐条重放，检查报告编号、模型判断与结果文件。只需 Python 3.11+ 和 Node.js，不会加载模型或启动编辑器。其余命令用于安装依赖、构建和重新推理。建议只在自己的新输出目录运行。

```powershell
python -B -X utf8 edge/agent/replay.py
npm --prefix extension ci
npm --prefix extension run build
python -B -X utf8 edge/agent/benchmark.py --server "llama-server.exe的完整路径" --model "本地模型.gguf" --out trial.json
```

重放用于确认现有工具处理同一份模型建议的行为。更换推理版本、权重、硬件或提示后，模型输出可能变化。本表测试不包含真实 EDA 复验，编辑器证据另见 [验收表](../../目标验收表.md)。
