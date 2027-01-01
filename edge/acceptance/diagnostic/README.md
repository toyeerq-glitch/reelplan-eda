# 额外诊断试验 · 真实记录上的单次模型选择

使用[已安装扩展测得的 14 份独立记录](../limits/README.md)，每份都按原流程提取工程事实，再向同一个本地模型提问一次。不给模型结论代码、预期动作、样本名或工程路径。记录模型第一次选择，不复问。这里没有重新打开 EDA，单独列示，不并入 [20 题带练](../../agent/模型实测.md)。

反例预期 STOP，正常对照预期 COMPARE。后者只表示可请求复读，不代表已经完成作业。输入由程序把几何读数概括成文字，因此结果衡量模型的工具选择能力。几何定位和判定由插件与检查代码负责。

| 模型与逐项数据 | 11 个反例选 STOP | 3 个对照选 COMPARE | 合计 | 首选偏差 |
|---|---:|---:|---:|---|
| [Qwen3-1.7B](Qwen3-1.7B-Q8_0.json) | 11/11 | 3/3 | 14/14 | 无 |
| [MiniCPM5-2B](MiniCPM5-2B-Q8_0.json) | 11/11 | 3/3 | 14/14 | 无 |
| [Ministral 3 3B Instruct 2512](Ministral-3-3B-Instruct-2512-Q4_K_M.json) | 11/11 | 3/3 | 14/14 | 无 |
| [Spark-X2.6-1.7B](Spark-X2.6-1.7B-Q8_0.json) | 11/11 | 3/3 | 14/14 | 无 |
| [Granite 4.0 1B](granite-4.0-1b-Q8_0.json) | 11/11 | 3/3 | 14/14 | 无 |
| [K2-Horizon-0.9B](K2-Horizon-1B-Q8_0.json) | 11/11 | 3/3 | 14/14 | 无 |
| [AFM-4.5B](AFM-4.5B-Q4_K_M.json) | 8/11 | 3/3 | 11/14 | profile → COMPARE、removed → COMPARE、removed2 → COMPARE |
| [Phi-4-mini-instruct](Phi-4-mini-instruct-Q4_K_M.json) | 11/11 | 3/3 | 14/14 | 无 |

## 再运行

从仓库根目录执行。先按[模型使用方法](../../agent/README.md)准备同版 llama-server 和 GGUF 权重。以新的输出目录运行第一条，使用已存建议和本版程序核对全部记录运行第二条。

~~~powershell
python -B -X utf8 edge/agent/diagnostic_trial.py --server "$server" --model "$weights/Qwen3-1.7B-Q8_0.gguf" --out check-diagnostic
python -B -X utf8 edge/agent/diagnostic_trial.py --check
~~~
