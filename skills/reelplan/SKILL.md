---
name: reelplan
description: 用换线尺核对嘉立创 EDA 专业版的 BOM 与贴片坐标，为单台贴片机安排多板工单和连续槽位，追查扫码异常并独立回放动作单。同时支持 555 需求追问、两版工程差异与旧工单扫码复核。适合小批混产、工程交接和排程反例分析。
---

# 换线尺 ReelPlan

在包含 `reelplan/__main__.py` 的源码根目录工作，使用 Python 3.10 以上版本。若技能已单独安装，从用户指定的 ReelPlan 仓库运行。输入、报告和日志都可能含客户料号，默认本地处理。根据用户目标选择下列步骤。

## 验收演示

选择尚未使用的输出目录。命令会离线跑公开双板工程的原始导出、四工单、多槽反例、锁槽变更和删动作反例。

```console
python -X utf8 tools/walkthrough.py --out out/accept
```

读取 `walkthrough.json` 及对应子目录的 JSON。引用真实输出。需要分析同序排槽时，逐步比对 `comparison.json` 中 multistart 和 joint 的 after、load、unload，找出首个不同落点及其对后续步骤的影响。

## 工程交接与改版复核

用户要核对需求、供应商料号或改版时，先核实板号、修订号和变体。以用户给出的工程为准。以下指示灯板示例用于验证安装和解释输出，不代替用户工程。

```console
python -X utf8 -m reelplan.desk check --sample change --out out/revision
python -X utf8 -m reelplan.desk verify --sample change --report out/revision/review.json
```

1. 当有用户授权的本地工程时，按 `docs/desk-export.md` 从专业版工程副本导出。已有快照可直接用 `--input`，对比另加 `--previous`。需要锁定的原始料号按 `--need "R1=C25804"` 指定。用户未确认的「必须板载」或「允许外置」保留为待追问。
2. 旧单使用 `--order` 原运行目录，现场日志用 `--scans` 指定，见 `docs/desk.md`。查清原始制造表、动作单和日志绑定。不为旧日志事后补摘要，不用曾经扫对的记录覆盖本轮漏扫。工单号、版次、板面、原料号、坐标和手工工序须分别核实。
3. 读取 `review.json` 与 `handoff.txt`。按需处理、待确认、已有局部依据分组，保留 `items[].key`、原表行号和责任岗位。改版时说明 `delta.changes`、`delta.followup`、旧单 `delta.order` 以及试算 `trial.previous_plan`。旧机台和假设机台分开记录。
4. 对 `desk check`，3 表示有阻断项，2 表示输入或运行错误，0 仍可能有待确认项。以上例子的正确返回值依次为 3、0。`desk verify` 验证能否按原输入重算。下方排程器的退出码另行定义。
5. 问句可按岗位归并，工程结论必须来自重算记录。若使用模型，先预览将发送的匿名类别，由操作者确认后调用。不要在对话、命令或交接单中写入密钥。对实物功能、充电适配、生产授权只引用经用户提供的试验和确认记录。

## 处理指定批次

- 已有 `batch.json` 时核实板号、版次、配置、板面及批量。核实槽数、盘码映射、预装、锁定、占宽、允许起点与分区。用户未提供的机台事实保持未知。演示假设须单独标注。
- 只有本地 `.eprj3` 时，先按仓库 `docs/eda.md` 检查 CLI，再用 `python -X utf8 -m reelplan export --help` 核实参数。仅打开工程副本。板号、版次与配置是输入标签，读取前核实实际装配版本。多块 PCB 先确认目标。
- 只有导出表时，按 `docs/input.md` 和 `docs/contract.md` 组批。保留原始文件、位号与料号。相同阻值和封装不能证明可替代。物料不足、限制工序或多机联动超出首版模型范围。

```console
python -X utf8 -m reelplan run examples/four/batch.json --scans examples/four/scans.json --oracle --out out/check
python -X utf8 -m reelplan verify out/check
python -X utf8 reelplan/replay.py out/check/problem.json out/check/plan.json
```

替换为目标输入和新目录。没有扫码文件则去掉 `--scans`。小例可加 `--oracle`。对现场记录使用 `record` 逐轮追加完整工单，复核时加 `--require-all --require-bound`。示例中的未绑定扫码是模拟输入。数据冲突先查 `audit.json`，指出工单、位号、两表行号与冲突内容，保留原数据等待确认。

只想检查演示输入是否覆盖全批时，加 `--require-all`。下例只要末轮或覆盖范围不满足就返回 1，仍能独立核查已生成的方案。若再强制双绑定，未绑定的输入将以 2 拒绝。

```console
python -X utf8 -m reelplan run examples/four/batch.json --scans examples/four/scans.json --require-all --out out/full
python -X utf8 -m reelplan verify out/full
```

## 排程器报告判断

- 先读取当前命令退出码。0 表示本次要求满足，1 表示扫码仍有问题，2 表示输入或执行错误，3 表示已证不可行，4 表示预算内未找到可执行解。无可执行方案时不要调用回放或沿用旧目录。
- 动作单以 `comparison.selected` 为准。分别列原序、单起点、多起点和联合方案的装入次数。首批装入计数，预装和原位保留免费，挪槽计一次，卸下另计。仅在最优性有下界、完整搜索或独立穷举支持时称最优。回放通过仅证动作和计数成立。
- 从 `checks.json` 的 `history` 和 `latest` 区分历史异常和各单末轮。列出计划与实扫盘码、槽号、板号、版次、配置、板面、位号和毫米坐标。单列 `unscanned`，全批结论查 `all_jobs_ok`，不跨板合并同名位号。未绑定记录不能证明现场实扫。盘码匹配不证明盘内实物或允许开机。
- `verify` 退出 0 表示复验与留存记录一致。其 JSON 内的 `exit` 才是原始运行的判定。不能把前者解释为全批通过。
- 提供可复跑命令、退出码及文件位置，含可离线打开的 `report.html`。独立回放失败时注明首次失败工单、步骤和原因。测试删动作只对副本操作。
