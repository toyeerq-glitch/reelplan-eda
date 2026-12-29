# 本地模型实测与复验

ReelPlan 1.1.0 的可选手册检索在同一源码提交 `47d25a077331d2fb8e823435fa70fdea28772784` 上测试了 11 份 GGUF 权重。**11 份均通过 15 道标准题，独立新题各通过 6 至 9 道。** 兼容性只按标准题全过判定。本页的 11 份检索本页的 11 份检索本页的 11 份检索模型只用于选择操作手册章节，排程、错料判定、位号追溯和回放均可离线独立运行。

**检索兼容性与追问生成分开验收。** 本次实际重新加载全部权重，检索的 11 份压缩向量与 [1.0.0 归档](https://github.com/toyeerq-glitch/reelplan-eda/tree/v1.0.0/evidence/models)逐字节一致。各模型的运行时间、源代码摘要和测试时间分别重新记录。新摘要涵盖原有检索代码、核对台源文件、网页和案例输入。生成式追问仅在一个本地 DeepSeek 权重上运行，见[独立复算](desk.md#模型边界)。云端适配不计入已实测列表。

## 先用随库向量复算

在含 [evidence/models](../evidence/models/) 的交付版本根目录运行，使用 Python 3.10+ 标准库即可。源码提交之后才归档证据，无需切回旧提交。

```console
python -B -X utf8 tools/check_models.py
```

预期显示“重算一致 11 份，标准题全部通过 11 份”。[核对工具](../tools/check_models.py)重新提取事实、核对输入及响应摘要，从每份 `.json.gz` 的向量重算排名与采纳结果。它能验证记录内部一致性，重新验证权重推理请用下方实测命令。[配置与完整输入](../evidence/models/config.json)所列源码及样例摘要为 `20b32b5ac4bfae4f6e7346d978f762c974fe480d3033ee773035513d273ef784`。

## 逐模型结果

点击别名可查逐题分数、差值和预期章节，据此定位未采纳的原因。标准、车间校准和独立新题三列均统计符合门槛及事实的题数。末两列只在同一组新题上比较单路第一名与预期章节，**不加分数或差值门槛**，也不作为运行时回退方案。

| 别名 | 发布方与模型 | 标准 /15 | 车间校准 /10 | 独立新题 /10 | 新题纯向量 /10 | 新题纯词项 /10 |
|---|---|---:|---:|---:|---:|---:|
| [arcee](../evidence/models/arcee.json) | Arcee AI · [AFM-4.5B](https://huggingface.co/arcee-ai/AFM-4.5B-GGUF) | 15 | 9 | 8 | 8 | 9 |
| [baidu](../evidence/models/baidu.json) | 百度 · [ERNIE-4.5-0.3B-PT](https://huggingface.co/baidu/ERNIE-4.5-0.3B-PT) | 15 | 9 | 9 | 5 | 9 |
| [deepseek](../evidence/models/deepseek.json) | DeepSeek · [DeepSeek-R1-0528-Qwen3-8B](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B) | 15 | 9 | 9 | 4 | 9 |
| [google](../evidence/models/google.json) | Google DeepMind · [Gemma 4 E2B IT QAT](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf) | 15 | 9 | 9 | 7 | 9 |
| [ibm](../evidence/models/ibm.json) | IBM · [Granite 4.0 1B](https://huggingface.co/ibm-granite/granite-4.0-1b-GGUF) | 15 | 9 | 8 | 3 | 9 |
| [microsoft](../evidence/models/microsoft.json) | 微软 · [Phi-4-mini-instruct](https://huggingface.co/microsoft/Phi-4-mini-instruct) | 15 | 9 | 9 | 8 | 9 |
| [minicpm](../evidence/models/minicpm.json) | OpenBMB · [MiniCPM5-2B](https://huggingface.co/openbmb/MiniCPM5-2B-GGUF) | 15 | 8 | 9 | 7 | 9 |
| [mistral](../evidence/models/mistral.json) | Mistral AI · [Ministral 3 3B Instruct 2512](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-GGUF) | 15 | 9 | 8 | 7 | 9 |
| [qwen](../evidence/models/qwen.json) | 阿里通义 · [Qwen3-1.7B](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) | 15 | 9 | 8 | 7 | 9 |
| [spark](../evidence/models/spark.json) | SparkLLM / XHToken · [Spark-X2.6-1.7B](https://huggingface.co/XHToken/Spark-X2.6-1.7B-GGUF) | 15 | 9 | 7 | 6 | 9 |
| [ifm](../evidence/models/ifm.json) | IFM（补充） · [K2-Horizon-0.9B](https://huggingface.co/IFM/K2-Horizon-0.9B-GGUF) | 15 | 8 | 6 | 3 | 9 |

申报最多填 10 家，IFM 新题得分最低，仅作补充测试。[DeepSeek](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B) 用 R1-0528 的蒸馏数据对 Qwen3 8B Base 做后训练，厂商去重以赛事认定为准。百度、DeepSeek、微软使用 Unsloth 的第三方量化，量化者与托管平台不另计。

**读表时注意**　纯词项对同一组新题固定答对 9 道，混合检索最高采纳 9 道。两者统计口径不同，这些结果无法证明混合方案整体优于纯词项。以新题第 6 道夜班漏扫为例，纯词项首选“盘码一致”，加入向量后有 6 份模型正确采纳“扫码缺失”。[Qwen](../evidence/models/qwen.json)也选对，分差 0.014700 低于门槛。第 9 道两盘装反仅 DeepSeek 通过，[百度](../evidence/models/baidu.json)误选布局，虽有 0.041556 分差，仍被事实核验拦下。

## 题目和判定

[标准题](../tools/bench_models.py)由[工单 Q 的四轮记录](../examples/four/scans.json)和[锁中槽案例](../examples/middle.json)各配三种问法。下表按场景排列，批测请求中的标准题按列排列。

| 轮次和预期章节 | 回归 regression | 场景 field | 改写 paraphrase |
|---|---|---|---|
| Q-01 料号不符 | 封装同为 0603 但料号不符，哪些位号会受影响？ | 板上要求 1k，扫码是另一盘 10k 电阻。封装相同，能直接替换吗？ | 电阻封装相同，物料编码不同可以替换吗？ |
| Q-02 槽位不符 | 两盘对调了位置，料都齐了还用管槽位吗？ | 2 号槽和 3 号槽的两盘料位置互换，需要纠正吗？ | 两卷带子放反了，站位错了怎么复位？ |
| Q-03 扫码缺失 | 有个槽位漏扫了，能重复扫另一个盘来补吗？ | 第 2 槽没有扫到盘码，漏扫怎么处理？ | 有一个料盘读数缺失怎么办？ |
| Q-04 盘码一致 | 各槽盘码都一致，是否表示盘内实物肯定正确？ | 本轮所有盘码匹配，检查通过以后还要核对实物吗？ | 上料通过能保证标签下面装的东西没错吗？ |
| layout 布局不可行 | 已有两个空槽，为什么双槽供料器放不下？ | 第 2 槽锁定，剩余空槽不连续，两槽宽的料盘能装吗？ | 锁了中间的位置，需要挨着放的宽盘该怎么办？ |

[车间校准题](../tools/field_questions.json)与[独立新题](../tools/blind_questions.json)各 10 道，均为拟写问题。第一组看过后已用于扩充词表。第二组由另一个 AI 助手独立拟写，首次用于 `162045a`，最终版再次使用，不能视作全新盲测或行业实录。题中槽号和物料可能与示例不同，只测章节选择。程序只从已核验工单取事实，不核实问句里的每个前提。

[开发试验](../evidence/model-pilots.json)中，同 15 题全过的模型数依次为 `3154b80` 的 7/11、`2c89caf` 的 9/11、`162045a` 的 7/11、`9a9db63` 的 11/11。修复多组扫码输入与同版坐标冲突处理后，在 `ff7c0a7` 重新加载全部权重实测，仍为 11/11。与[上一轮](https://github.com/toyeerq-glitch/reelplan-eda/tree/ccda2010335df2a39f71b00978f4d6fc90d1ac8e/evidence/models)的 11 份压缩向量逐字节一致。检索方法和词表有变动，仅供开发对照。

### 为什么有时拒绝输出

1. [事实提取](../reelplan/explain.py)先从动作单和扫码记录重做检查。无解小例须由独立穷举确认。复合异常、未知盘码或证据不成立时停止，不调用模型。
2. 每章 9 条参考问句。车间用语归一化后，批测一次向本机 `/v1/embeddings` 发送 45 条参考句和 35 道题，不附工单、预期类别或坐标。服务对文本取均值池化向量。向量减去参考句均值后单位化，每章取最相近两句的余弦均值。词项按中文单字、相邻双字及英文数字串加权，每章取最高余弦值。
3. **章节分 = 25% × 模型向量分 + 75% × 词项分。** 第一名须达到 0.12，且领先第二名至少 0.015，并与独立核验的事实类别相符。通过后展示预写的手册段落和工单事实。未采纳时章节与段落为空。说明文字固定，模型不生成自由文本。服务不可用或向量无效时，工程判定保持不变。

## 用本机权重重新实测

本次环境为 Windows x64、RTX 5060 8 GB、[llama.cpp b13729](https://github.com/ggml-org/llama.cpp/releases/tag/b13729)（`a7309679f`），Windows x64 Vulkan 包 `llama-b13729-bin-win-vulkan-x64.zip`。解压并保留配套 DLL，以下示例假设服务位于 `.\out\llama\llama-server.exe`。这是对通用语言模型取向量的实际测试，适用范围限于上述[服务接口和池化设置](https://github.com/ggml-org/llama.cpp/blob/b13729/tools/server/README.md)。更换后端或版本时，临界分差可能改变。

### 取一份权重并跑 35 题

仓库不附权重。PowerShell 在仓库根目录运行，以下按[固定清单](../tools/models.json)下载 DeepSeek 一份，约 5.03 GB，可复验下节正反例。只试最小文件可将 `deepseek` 换为 `baidu`，约 386 MB。

```powershell
$models = Get-Content -LiteralPath .\tools\models.json -Raw -Encoding UTF8 | ConvertFrom-Json
$chosen = $models | Where-Object { $_.id -eq 'deepseek' }
$weights = New-Item -ItemType Directory -Force -Path .\out\weights
foreach ($m in $chosen) {
    $dest = Join-Path $weights.FullName $m.filename
    if (-not (Test-Path -LiteralPath $dest)) {
        Invoke-WebRequest -Uri $m.url -OutFile $dest -ErrorAction Stop
    }
    $hash = Get-FileHash -LiteralPath $dest -Algorithm SHA256
    if ((Get-Item -LiteralPath $dest).Length -ne $m.size -or $hash.Hash -ne $m.sha256) {
        throw "权重校验失败 $($m.id)"
    }
}
$server = '.\out\llama\llama-server.exe'
python -B -X utf8 tools/bench_models.py --server $server --weights $weights.FullName --only $chosen.id --out out/bench-one
python -B -X utf8 tools/check_models.py out/bench-one
```

全量复跑时将第二行改为 `$chosen = $models`，下载约 25.54 GB。执行下载和校验后，去掉 `--only $chosen.id`，两条命令都改用 `out/bench-all`。[实测工具](../tools/bench_models.py)要求新的输出目录，复核大小与哈希后逐个启停本机服务，默认 `-ngl auto`，CPU 可加 `--layers 0`。保留配置、逐题 JSON 和压缩向量，服务日志可能含本机路径，请勿公开。

### 用同一问题验证采纳和拒绝

在第一个 PowerShell 窗口启动已校验的 DeepSeek，保持运行。第二个窗口也从仓库根目录执行。

```powershell
& .\out\llama\llama-server.exe --model .\out\weights\DeepSeek-R1-0528-Qwen3-8B-Q4_K_M.gguf --alias deepseek --host 127.0.0.1 --port 50413 --offline --no-ui --no-mmproj --no-slots --ctx-size 4096 --parallel 1 --reasoning off --jinja --embedding --pooling mean -ngl auto
```

```powershell
python -B -X utf8 -m reelplan run examples/four/batch.json --out out/four --scans examples/four/scans.json
$q = '同为0603封装，料号不符，哪些位号会受影响？'
python -B -X utf8 -m reelplan.explain out/four --model deepseek --port 50413 --round Q-01 --question $q
python -B -X utf8 -m reelplan.explain out/four --model deepseek --port 50413 --round Q-04 --question $q
python -B -X utf8 -m reelplan.explain out/four --model deepseek --port 50413 --round Q-04 --question '本轮所有盘码匹配，检查通过以后还要核对实物吗？'
```

[三条实测记录](../evidence/guide.json)的退出码依次为 **0、1、0**。前两次检索都以 0.490662 选中“料号不符”。Q-01 的槽 3 应为 TR-A，实际为 TR-B，列出 R1、R2。Q-04 已纠正，拒绝同一错料说法。第三次改问盘码一致的含义，提示仍须核实盘内实物。加 `--show-request` 可只看发往本机的文本。退出码 2 表示模型说明不可用。结束后在服务窗口按 Ctrl+C。

<details>
<summary>11 份 GGUF 的文件名、量化、固定来源与完整 SHA-256</summary>

文件名链接指向模型卡，短修订号链接指向 ModelScope 固定版本的文件清单。按文件名可独立核对大小和 SHA-256，直接下载地址见 [tools/models.json](../tools/models.json) 的 `url`。DeepSeek、微软权重标注 MIT，其余标注 Apache-2.0，适用各自许可。IFM 模型名为 0.9B，文件名采用 1B，详见其模型卡的参数统计口径。

- **arcee** · [`AFM-4.5B-Q4_K_M.gguf`](https://huggingface.co/arcee-ai/AFM-4.5B-GGUF) · `Q4_K_M` · [bafb39e264](https://modelscope.cn/api/v1/models/arcee-ai/AFM-4.5B-GGUF/repo/files?Revision=bafb39e2646af4dbcf2a10c7fc13798775cd3732&Recursive=true)<br>
  `f05516b323f581bebae1af2cbf900d83a2569b0a60c54366daf4a9c15ae30d4f`
- **baidu** · [`ERNIE-4.5-0.3B-PT-Q8_0.gguf`](https://huggingface.co/unsloth/ERNIE-4.5-0.3B-PT-GGUF) · `Q8_0` · [29e86175e6](https://modelscope.cn/api/v1/models/unsloth/ERNIE-4.5-0.3B-PT-GGUF/repo/files?Revision=29e86175e6b72163b37740016a8429b42799cd02&Recursive=true)<br>
  `ca1655e92ce4f0d6d7df5a003dbbf95aaf8767d8afcc1f5b33f9ac8e9571673c`
- **deepseek** · [`DeepSeek-R1-0528-Qwen3-8B-Q4_K_M.gguf`](https://huggingface.co/unsloth/DeepSeek-R1-0528-Qwen3-8B-GGUF) · `Q4_K_M` · [6c8d030ecd](https://modelscope.cn/api/v1/models/unsloth/DeepSeek-R1-0528-Qwen3-8B-GGUF/repo/files?Revision=6c8d030ecd6fcdf709b49ba1d1495421d1a0308e&Recursive=true)<br>
  `a86349a4180c4e6bb43f874c29c404fa2be3f90b15509bd6d86f697dba724ec1`
- **google** · [`gemma-4-E2B_q4_0-it.gguf`](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf) · `Q4_0` · [2c2aec4a9e](https://modelscope.cn/api/v1/models/google/gemma-4-E2B-it-qat-q4_0-gguf/repo/files?Revision=2c2aec4a9e2e68356e3cfaab5d244f8e1bea825b&Recursive=true)<br>
  `fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634`
- **ibm** · [`granite-4.0-1b-Q8_0.gguf`](https://huggingface.co/ibm-granite/granite-4.0-1b-GGUF) · `Q8_0` · [a5dc78b70c](https://modelscope.cn/api/v1/models/ibm-granite/granite-4.0-1b-GGUF/repo/files?Revision=a5dc78b70c9b2ee2d53b0410435e72572ec45933&Recursive=true)<br>
  `0660c20c3d3d3672b90f0468f62dc128a82a6e3ee2ec05d310d242969be06140`
- **microsoft** · [`Phi-4-mini-instruct-Q4_K_M.gguf`](https://huggingface.co/unsloth/Phi-4-mini-instruct-GGUF) · `Q4_K_M` · [3765ea43dc](https://modelscope.cn/api/v1/models/unsloth/Phi-4-mini-instruct-GGUF/repo/files?Revision=3765ea43dcb53343ae9fe1ca31e089902aa3ba63&Recursive=true)<br>
  `88c00229914083cd112853aab84ed51b87bdf6b9ce42f532d8c85c7c63b1730a`
- **minicpm** · [`MiniCPM5-2B-Q8_0.gguf`](https://huggingface.co/openbmb/MiniCPM5-2B-GGUF) · `Q8_0` · [7b592407d8](https://modelscope.cn/api/v1/models/OpenBMB/MiniCPM5-2B-GGUF/repo/files?Revision=7b592407d80c86fd561a9a02411a504b6bd96b88&Recursive=true)<br>
  `c5415f8989bf88a8288f1b55a3cc371af53c07b0faa220a63bd7a990cfaba078`
- **mistral** · [`Ministral-3-3B-Instruct-2512-Q4_K_M.gguf`](https://huggingface.co/mistralai/Ministral-3-3B-Instruct-2512-GGUF) · `Q4_K_M` · [8a62a23584](https://modelscope.cn/api/v1/models/mistralai/Ministral-3-3B-Instruct-2512-GGUF/repo/files?Revision=8a62a23584077309cab4b18ef2f4bea8da1ebd86&Recursive=true)<br>
  `9ed150d4367e68df0ac8e1540f6ddc65b42d0ee26378329d1ecbca60f93fc5f8`
- **qwen** · [`Qwen3-1.7B-Q8_0.gguf`](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) · `Q8_0` · [dc80e1956e](https://modelscope.cn/api/v1/models/Qwen/Qwen3-1.7B-GGUF/repo/files?Revision=dc80e1956e7551cd4aa5309c914e767b69188639&Recursive=true)<br>
  `061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a`
- **spark** · [`Spark-X2.6-1.7B-Q8_0.gguf`](https://huggingface.co/XHToken/Spark-X2.6-1.7B-GGUF) · `Q8_0` · [07add64258](https://modelscope.cn/api/v1/models/XHToken/Spark-X2.6-1.7B-GGUF/repo/files?Revision=07add642587e4b103c751c38bb18a3ee9506a39c&Recursive=true)<br>
  `8d96279c95ae2be111576f3f599880598be0922efee15069b4d7e4dd96ef6ed4`
- **ifm** · [`K2-Horizon-1B-Q8_0.gguf`](https://huggingface.co/IFM/K2-Horizon-0.9B-GGUF) · `Q8_0` · [8ebb546bf4](https://modelscope.cn/api/v1/models/IFM/K2-Horizon-0.9B-GGUF/repo/files?Revision=8ebb546bf4feb46f76891004bccf2ce052f171b3&Recursive=true)<br>
  `741fb9ad263956c003883cb7caddeb14b4dfb9b4b67b5414ad12967e965dd547`

</details>
