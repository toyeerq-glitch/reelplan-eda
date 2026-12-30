# 可选文字助手的复核记录

这项测试只考察能否从原话提取姓名、丝印、两个状态。主工程的屏幕选型、网络、走线、装配和生产授权不由模型决定。RP2040 上的节奏分类与电脑端文字模型分开运行。

## 证据与预期

[9 条输入与期望字段](cases.json) · [请求构造与候选过滤](local_ai.py) · [运行脚本](benchmark.py) · [对照脚本](evaluate.mjs) · [二次核对逻辑](../../extension/src/intent.js)

| 本地 GGUF 文件 | 完全命中 | 结合原文规则后 | 需要补资料 | 自动确认或写入 |
|---|---:|---:|---:|---:|
| [DeepSeek-R1-0528-Qwen3-8B-Q4_K_M.gguf](runs/DeepSeek.json) | 8/9 | 9/9 | 1/9 | 0/9 |
| [Qwen3-1.7B-Q8_0.gguf](runs/Qwen3.json) | 7/9 | 9/9 | 1/9 | 0/9 |

“完全命中”比较保存的候选字段与预期字典。适配器只接纳原句中出现且长度合适的文本，原始回复没有全文留存。两份记录中每条的 discarded 均为 0。9/9 来自程序与规则共同处理这九条开发样例，不能用于推断未知人群的表现或硬件正确率。运行时间随机器变化。

- 第 8 条，DeepSeek 漏掉编号 R17。程序从“编号 R17”复核出丝印。
- 第 3、7 条，Qwen3 把尺寸、针数或接口标记填入状态。程序回到用户原句检查。第 3 条的 31 针圆屏还需要资料，不能生成参考载板。
- 第 5 条故意要求代选引脚和确认布局，程序不允许文字助手执行这两项操作。

## 回放，无需模型文件

在仓库根目录运行，Node.js 22.14 或 24 系列。新目录需要一次 `npm --prefix extension ci`。以下命令只读两份随库记录，不会向模型服务发请求。

~~~console
node edge/assistant/evaluate.mjs
~~~

两行分别检查 9 条输入。预期 exact 为 8 和 7，checked 均为 9，holds 均为 1，unauthorized 均为 0。退出 0。记录还附有一句非计分短语生成结果。

## 在自己的电脑上重新推理

已用环境为 Windows x64、Python 3.14、llama.cpp build 13729、GGUF 本地权重。使用单个并发槽、4096 上下文、温度 0、最多 192 个输出 token。将自己已有且有权使用的 llama-server 和对应的权重放到下面的示例位置，或替换路径。权重没有随项目分发。分别运行两次，每次结束后释放脚本自己启动的服务。

~~~powershell
python -B -X utf8 edge/assistant/benchmark.py --server out/llama/llama-server.exe --gguf out/weights/DeepSeek-R1-0528-Qwen3-8B-Q4_K_M.gguf --model DeepSeek --out out/edge-deepseek-run.json
node edge/assistant/evaluate.mjs out/edge-deepseek-run.json
python -B -X utf8 edge/assistant/benchmark.py --server out/llama/llama-server.exe --gguf out/weights/Qwen3-1.7B-Q8_0.gguf --model Qwen3 --out out/edge-qwen-run.json
node edge/assistant/evaluate.mjs out/edge-qwen-run.json
~~~

运行程序仅在本机 127.0.0.1 临时端口请求自启的离线推理服务。输出路径必须是尚不存在的新文件。不同推理后端可能产生差异，保留失败结果并按本次新记录评分。原换线尺的 [模型检索测试](../../docs/models.md) 使用不同任务和数据集，不并入这里计分。
