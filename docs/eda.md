# 从两份嘉立创 EDA 工程到同一张换料单

[查看自绘原理图与 PCB](../hardware/README.md) · [原始导出](../examples/boards/) · [逐项对照清单](../examples/boards/expected.json) · [输入格式](input.md)

## 不装客户端，复验原始导出

从仓库根目录运行。命令读取未经转码的 UTF-16LE 文件。批量和机台为演示配置，扫码为模拟输入。

```console
python -X utf8 -m reelplan run examples/boards/batch.json --out out/boards --oracle --scans examples/boards/scans.json --require-all
python -X utf8 -m reelplan verify out/boards
python -X utf8 -m unittest discover -s tests -p test_eda.py -v
```

| 工单 | 来源 | PCB BOM | 贴片坐标 | 应贴位号 | 手焊接线区 |
|---|---|---:|---:|---|---|
| I 指示灯板 | RP-I / A1 / STD | 4 行 | 6 行 | R1、R2、D1、D2、C1 | J1 |
| S 探头转接板 | RP-S / A1 / STD | 3 行 | 6 行 | R1、R2、C1、C2 | J1、J2 |

每单 10 板。四个单槽位置中，槽 1 预装并锁定 100 nF，槽 2 已有 10 kΩ。其余空。输入顺序 I → S 必须先取下 10 kΩ，第二单再装回，合计装入 4 次。S → I 先用已有的 10 kΩ，只新增 1 kΩ，再把两盘灯装上，总计 3 次。三种首装前没有的料盘都上机一次，这也是独立穷举的最少值。

I-01 复核时，槽 3 读到 `R-10K`，应为 `R-1K`。同为 0603，影响 I 板顶部 R1、R2。坐标分别为 (13.843, 8.636) mm 和 (13.843, 4.064) mm。S 板有同名位号，其复查结果仍独立保留。I-02 更正后两张工单的末轮均通过。

## 在专业版重新导出

实测环境为 Windows 和嘉立创 EDA 专业版 4.1.140.8cc86230。请先保存工程并确保本机能使用 CLI，详见[官方教程](https://prodocs.lceda.cn/cn/api/guide/cli.html)。以下为 PowerShell，先将环境变量改为本机实际路径。已有 `lceda-pro` 命令时可以直接使用。每轮选择新文件夹，保留上次结果。

```powershell
$env:LCEDA_PRO_CLI = 'D:\Program Files\lceda-pro\lceda-pro.exe'
& $env:LCEDA_PRO_CLI doctor
python -X utf8 -m reelplan export hardware/indicator/Indicator.eprj3 --board RP-I --revision A1 --variant STD --out out/live/indicator
python -X utf8 -m reelplan export hardware/sensor/Sensor.eprj3 --board RP-S --revision A1 --variant STD --out out/live/sensor
Copy-Item -LiteralPath examples/boards/batch.json,examples/boards/scans.json -Destination out/live/
python -X utf8 -m reelplan run out/live/batch.json --out out/live-result --oracle --scans out/live/scans.json --require-all
python -X utf8 -m reelplan verify out/live-result
```

1. [Python 适配器](../reelplan/eda.py) 接受本地文件夹格式的 .eprj3。多 PCB 工程须用 `--pcb` 指定唯一标题或 UUID。复制设计文件到临时目录，拒绝链接目录和工程内输出。客户端只打开副本。
2. 用 `open --headless --mode half_offline` 新建会话，检查版本匹配、工程路径、工程树状态与所选 PCB 身份。[导出脚本](../reelplan/eda_export.js) 等待文档就绪，调用 `pcb_ManufactureData.getBomFile` 和 `getPickAndPlaceFile`，取回原始字节。脚本不向源工程写入内容。
3. 关闭本次副本会话，比较原工程相关文件摘要。每板保存 `BOM.csv`、`PickAndPlace.tsv`、`source.json`。摘要包括文件名与二进制内容。时间、内部工程编号和客户端版本的变化可能影响摘要，重建的等价工程按位号与物理位置对照。
4. 板号、版次和配置由导出者标记，参数本身不会在 EDA 中切换变体。遇到非常规项目布局、外部库或缺失附件，请先在客户端核实工作副本。用于方案核对的原始料号来自 PCB BOM。上机前仍需由工程师确认工程与装配版本一致。

## 把 R1 改成另一种内部料号

```console
python -X utf8 tools/change_test.py --out out/live-change
python -X utf8 -m reelplan run out/live-change/batch.json --out out/change-result --oracle
```

第二条命令预期退出码为 3。未装客户端时可将 `out/live-change/batch.json` 换为 [examples/boards/alt/batch.json](../examples/boards/alt/batch.json)。

只在临时副本内运行[改动脚本](../tools/change_indicator.js)，要求源文件与随附指示灯板相符。原理图按位号选 R1，只更新供应商料号。保存后等待持久化和一致性屏障，导入变更到 PCB、保存、关闭，再打开另一份副本导出。核对[差异记录](../examples/boards/alt/difference.json)，原先同属一行的 R1、R2 拆成两行，原料号 20 件变为两种各 10 件。坐标文件逐字节未变，R2 和其余料号不变。工单从四种料扩展到五种料，原四槽配置不可行。两个 1 kΩ 料号没有自动合并。
