# 从制造表得到可追溯的需求

先复制 [四板示例](../examples/four/)，修改 `batch.json` 与对应的表。在仓库根目录执行以下命令。

```console
python -m reelplan run examples/four/batch.json --out out/four --oracle --scans examples/four/scans.json
python -m reelplan verify out/four
```

这个案例是公开的人工小样，四个板号的 R1 各自独立。Q 板一行 `R1, R2` 展开为两个装配点，10 板共需 A 料 20 件。R3 在 BOM 明确不装，保留其记录。查看 `audit.json` 可见每个位号的来源行与去向，`problem.json` 只含经过核对的需求。[机台配置和动作单](contract.md)需单独给出供料器宽度、预装锁定与实际盘码。

## 批次文件

根级为 `schema: reelplan.batch.v1`、`machine`、`jobs`，另可给 `title`。每单按下表填写。一个工单只取指定板面，若有上下工序的先后关系，应拆分为独立的排程批次。

| 字段 | 说明 |
|---|---|
| id | 批次内唯一工单号 |
| board、revision、variant | 板号、版次、装配配置。先在各工单内按位号关联两表，再按这三个字段和位号核对跨单一致性。 |
| side、quantity | Top 或 Bottom，板数为正整数 |
| bom、pnp | 相对批次文件所在文件夹，用 / 分隔，禁止跳出目录 |
| source | 建议指向随同 CLI 导出的 source.json，核对板号、版次、装配配置及两个原始文件的 SHA-256。没有它时只能校对表内现有的标记，不能证明这两表来自同一工程。 |
| exclude | 可选对象，如 `{"J1":"手焊接线孔，非贴片工序"}`。逐位号填写依据，不能用空字符串一键排除异常。 |

同一批次中，板号、版次、装配配置都相同的工单可以按不同数量拆批。重复出现的同一位号须有一致的贴片装配状态、已知的实际板面和实装料号。只因工单选了另一板面而跳过的位号，仍按原表的装配状态和实际板面核对。例如两单分别排 Top 和 Bottom，只要两份坐标都把 R1 标为 Top，底面工单跳过 R1 不会引起冲突。若两单分别把 R1 标为 Top 和 Bottom，或一单实装而另一单明确不装，则两单都需复核。不同装配方案请填不同的 `variant`。

## 原始表

两种表都按字节读取。支持有字节序标记的 UTF-16 及 UTF-8，依据首行识别制表符或逗号。4.1.140 桌面客户端的 CSV 以制表符分隔，坐标以毫米导出。将 CRCRLF 作为单个换行，再统计包含表头在内的物理起始行。带引号的多行字段和真实空行计入行号。请保留导出文件，避免电子表格软件自动改写前导零或编码。

| 表 | 要求 |
|---|---|
| BOM | Quantity、Designator、Footprint、Supplier Part。多位号用逗号或分号隔开，数量须一致。身份以原始供应商料号为准。 |
| 贴片坐标 | Designator、Footprint、Mid X、Mid Y、Layer、Rotation、SMD。每行一个位号。坐标为 mm 或缺省毫米，允许负值，角度单位为度，板面支持 T / B / Top / Bottom。 |
| 可选板面核对 | BOM 的 Layer 可省略或留空。若填写，按 T / Top、B / Bottom 归一后与坐标核对，大小写不限。两表板面冲突时，即使工单只做另一面也须复核。BOM 不能替代坐标表的必填板面。 |
| 可选引脚数 | BOM 或坐标表中的 Pins 表示单个器件的引脚数。待贴片位号有值时须为正整数，两表都有值时须相等。缺列或空白单元格不参与比较，不能据此推断引脚数。 |
| 可选装配信号 | DNP、DNF、DNI、Do Not Fit、Do Not Populate、Mount、Populate、Fitted 使用 Yes / No、True / False、1 / 0 或 是 / 否，逻辑需一致。表头忽略大小写，指向同一列的别名不能重复。 |
| 可选交叉检查 | 若表内有 Board、Revision、Variant 列，需与工单严格一致。当两表有值时核对封装、料号、标称值、制造商型号、供应商。PnP 的 Device 名称并非供应商料号。 |

保留大小写和原料号。单批内各工单待贴片的同一原料号若出现多种非空封装、标称值、制造商型号、供应商或引脚数，要求人工核实。即使位号和板号不同，共用料号的记录仍须一致。冲突原因可追溯到双方的工单、位号和原表行号。

必填数据不完整、位号重复、未知装配状态、引脚数为零、非贴片或装配工序不明的项目均不得静默排入。引脚为零的贴片标记可能是定位标志或图案，须由工程师逐一决定。明确不装、已说明手工工序、属于另一个板面的记录会列出排除依据。导出后若有器件两表均未列出，离线关联无法凭空发现，需要对照工程原始清单检查。

## 上料复查

可用扫码枪的键盘输出或直接录入。每次都输入一个工单的全套在机盘码，包括锁定和暂时闲置的保留盘。宽盘只扫起始槽。每一轮使用新的编号。以下第一条有意报错，第二条修正。

```console
python -m reelplan record out/four/problem.json out/four/plan.json --log out/line.json --job Q --id T1 --read 1=TR-L 2=TR-C 3=TR-B
python -m reelplan record out/four/problem.json out/four/plan.json --log out/line.json --job Q --id T2 --read 1=TR-L 2=TR-C 3=TR-A
python -m reelplan run examples/four/batch.json --scans out/line.json --out out/checked --oracle
```

`record` 新建并追加已绑定需求与计划摘要的记录。每轮独立判定，先前记录保留在 `checks.json` 的 history 中。同一日志的并发写入依次进行，等候超过三秒会报错且不确认写入。意外停机可能留下 `.日志名.lock`，确认无人写入且已备份后才可清理。

运行 `run` 时加 `--require-bound` 可以只接受双摘要吻合的记录（`paired`）。摘要缺一项会拒绝。两项都省略时只作演示（`unbound`），可在 CLI、`checks.json` 和 `verify` 结果中区分。绑定能发现拿错版本或计划，不能证明由谁、何时或通过何种设备录入。漏扫待核，重扫同一槽不能替代另一槽。若要所有工单的最后一轮都通过，再加 `--require-all`。盘码不能证明料盘实物正确，工具不会驱动机器或发出开机许可。

## 输出和退出码

- `actions.csv` 是人读换料单，起止槽覆盖整只供料器。盘码与料号请按文本导入，原始值以 JSON 为准。会给看起来像电子表格公式的标识加单引号。
- `comparison.json` 保留四套策略和各自复验结果。`plan.json` 为 [按装入数选中的方案](solver.md)，策略见 `selected`。`replay.json` 为独立回放，`oracle.json` 为可选微型穷举。没有可执行计划时不会生成动作 CSV。
- `run.json` 是本次文件清单与内容摘要。`verify` 检查文件是否改变并复算已记录的动作、扫码和穷举。它不验证签名，不会把已检测出的错料变成通过。重新从源表运行以复核取数。
- `run` 的退出码 0 表示可执行方案及所请求的检查通过，1 表示扫码有待处理项，2 表示输入或运行错误，3 表示已证不可行，4 表示预算不足尚无可行解。若预算耗尽前已得可行解，保留该解并写明未证最优。
- 可选真值穷举与求解状态分别记录。若只有小例穷举超出预算，`oracle.json` 给出 `unknown`，不改变排程和扫码的退出码。验收最优值时要看穷举状态、下界或完整搜索证明。
- 使用专门的输出目录。重新运行只更新未被手动改写的生成文件。读取失败时请查看本次退出码，不能把之前的报告当作最新结果。
