# 从嘉立创 EDA 工程读取核对台快照

已有 [555 快照](../examples/desk/airlight.json)时，可以直接在核对台打开。需要核对自己的工程时，先在嘉立创 EDA 专业版保存，再从仓库根目录执行取数命令。取数读取已保存的本地文件，未保存的窗口编辑不会进入快照。

## 试跑一块板

需要 Python 3.10 或以上版本，无需安装第三方 Python 包。实测客户端为 Windows 嘉立创 EDA 专业版 `4.1.140.8cc86230`。在 PowerShell 中可先用 `lceda-pro --help | Out-String` 查看版本。

```powershell
python -X utf8 -m reelplan.desk.capture hardware/indicator/Indicator.eprj3 --board RP-I --revision A1 --out out/desk/indicator-a1.json
python -X utf8 -m reelplan.desk.capture hardware/sensor/Sensor.eprj3 --board RP-S --revision A1 --out out/desk/sensor-a1.json
```

每次指定一个工程目录外的新 JSON 文件。程序按 `--eda`、环境变量 `LCEDA_PRO_CLI`、系统 PATH 中的 `lceda-pro` 依次寻找客户端。如果客户端没有加入 PATH，可在命令末尾追加 `--eda "实际安装目录/lceda-pro.exe"`。

- 输入为 `folder` 格式的 `.eprj3`，需连同 `sch/`、`pcb/` 和相关设计文件保存在本地。要求一块板、一个 PCB、一份同板原理图。脚本核对所有图页的归属与文件数量，客户端再核对文档标识。多板、重复、缺失或归属不清会停止导出。
- `--board` 和 `--revision` 是导出者声明的标签。例如 `RP-I` 和 `A1`。这两个参数不会在客户端选择 PCB、切换变体或写回工程。
- [取数程序](../reelplan/desk/capture.py)使用设计文件清单复制工程，核对摘要后只用 `open --headless --mode offline` 打开临时副本。它核对会话来源、路径和客户端连接，不切换全局模式。
- [客户端脚本](../reelplan/desk/capture.js)等待工程树和文档就绪，原理图通过 `waitForAllDocsConsistent` 后才取数。它读取两份网表、两侧详细 DRC、全部分页的飞线数，以及 PCB BOM、毫米制贴片坐标和 IPC-D-356A 文件。正常取数没有修改或保存文档的步骤。
- 脚本用 `session close --session … --destroy` 关闭自己的副本会话，核实关闭状态并重新计算原工程摘要。遇到会话或摘要异常时不生成新结果。若客户端中途断开，可用 `lceda-pro session list | Out-String` 查看会话，勿关闭他人窗口。

## 怎样复验

以下测试只读取随附快照、原始表和测试临时文件，不启动 EDA 客户端。

```console
python -X utf8 -m unittest discover -s tests -p test_desk_capture.py -v
```

| 随附快照 | 器件 | 器件引脚 | 有名网络 | 核对重点 |
|---|---:|---:|---:|---|
| [Airlight555 / A1](../examples/desk/airlight.json) | 15 | 37 | 10 | 保留 J1 的原理图警告 `ATTRMATCHCODE`，需确认装配工序 |
| [RP-I / A1](../examples/desk/indicator.json) | 6 | 14 | 6 | R1、R2 共用同一料号 |
| [RP-I / A2](../examples/desk/indicator-a2.json) | 6 | 14 | 6 | R1 改料，R2 不变 |
| [RP-S / A1](../examples/desk/sensor.json) | 6 | 13 | 4 | 单独核实 J1、J2 的装配安排 |

四份读数的 PCB DRC 顶层均为空，飞线均为 0。原理图 DRC 按条目返回，PCB DRC 按类别分组。IPC 核对的是 PCB 导出的器件引脚连接，无法证明实物导通、焊盘几何等价或电路功能。

A2 是实验副本的外部标签。它从仓内 A1 新建临时副本，运行[已有的改料脚本](../tools/change_indicator.js)，将原理图 R1 的供应商料号从 `RP-R0603-1K` 改为 `RP-R0603-1K-ALT`，保存并等待落盘，导入 PCB 后保存、关闭，再对已保存的副本执行上述取数命令。两份网表均只有 R1 的料号改变，贴片坐标原始字节一致。随附的两份 IPC 除导出时间外逐行一致。[改料实验](eda.md#把-r1-改成另一种内部料号)可独立复验 BOM 与坐标变化。

## 数据和摘要

快照使用 `reelplan.desk.input.v1`。BOM 与坐标虽由客户端以 `csv` 选项导出，实测内容为带字节序标记的 UTF-16LE 制表符文本。`bom`、`pnp` 只解码并移除编码标记，保留原换行、引号和列序。`ipc` 保存 IPC-D-356A 文本，头部含工程名称和导出时间。

| `source` 字段 | 计算或检查方式 |
|---|---|
| `project_sha256` | [工程摘要](../reelplan/eda.py)覆盖清单及纳入复制的设计文件的相对路径与文件摘要，不包含预览图和无关附件 |
| `bom_sha256`、`pnp_sha256`、`ipc_sha256` | 对解码后的完整字符串按 UTF-8 编码计算 SHA-256。对应的 `*_raw_sha256` 按原文件字节计算 |
| `schNet_sha256`、`pcbNet_sha256` | 对保留位号、封装、料号、型号、标称值与引脚网络的数组计算 [fingerprint](../reelplan/files.py) |
| `checks_sha256` | 对含 `schDrc`、`pcbDrc`、`ratlines` 的对象计算同一摘要。原理图提示中的内部图页、图元 ID 已去除 |
| `original_unchanged`、`session_closed` | 原工程纳入检查的文件摘要前后一致，且本次会话关闭已核实 |

重新导出时，时间变化会改变 IPC 和整份快照的摘要。摘要适合发现文件混用，不能认证来源。对外分享前，请检查原始制造表、链接、检查提示和 IPC 头部是否含项目私有信息。
