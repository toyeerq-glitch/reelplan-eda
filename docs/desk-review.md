# 核对台 1.1 的发布前审查

[目标验收表](acceptance.md) · [按步骤复验](desk.md) · [免安装试算](https://toyeerq-glitch.github.io/reelplan-eda/desk/try.html)

## 哪些情况最容易误判

跟单、工程与生产人员会依据同一份资料做不同决定。审查从三种问题入手。缺的表项会不会被手焊备注盖住？新版能排，旧工单的错误会不会跟着消失？网页把旧单上的预期料号画出来，读者会不会误当成现场已扫？

2026 年 12 月 29 日使用 Antigravity 的 `gemini-4-neon-xhigh` 配置做只读静态审查。作者逐项核对反馈，构造反例，修正程序并重跑测试。模型只审阅代码，实际结果以可执行的测试、输入和重新生成的记录为准。

| 进入审查的版本 | 复现方式 | 修正后可以检查什么 |
|---|---|---|
| [5fba5c6](https://github.com/toyeerq-glitch/reelplan-eda/commit/5fba5c6a691e13c5da90ec183dcdf49afd915387) | 让两种规格共用同一料号，再用“手焊”说明尝试消去漏行 | [物料冲突两端都标出，单列工序仍需核对来源](../tests/test_desk_material_guard.py) |
| 同轮 | 先锁定料号再附加“需要供电”，或让“必须板载”与选择的外置方案冲突 | [保留未覆盖的人工问题，矛盾条件阻断](../tests/test_desk_need_guard.py) |
| 同轮 | 新版无变化时让最近一次旧单漏扫，再切换前后版工序设置 | [旧扫码单独核对](../tests/test_desk_order_guard.py)，[保留基准版风险](../tests/test_desk_baseline.py)，[使用可见表单的实际参数](../tools/check_desk_ui.py) |
| [263804b](https://github.com/toyeerq-glitch/reelplan-eda/commit/263804bddb2ebe27ebb05b5d190413c19aa272fc) | 只导入两表，删掉 J1 的 BOM 行，或让带来源摘要的旧网表为空 | [手焊说明不能抵消缺行，空网表暂停试算并显示原因](../tests/test_desk_partial.py) |
| [fd24a3f](https://github.com/toyeerq-glitch/reelplan-eda/commit/fd24a3f2d8abee7d7318f9d5a0d801a618ac8bfc) | 在 A1 使用 I-01 或漏扫，观察预期料种与实际扫码的措辞 | [分别显示清单覆盖、盘码结果和未核槽位，单独标明手焊 J1](desk/try.html) |
| [47d25a0](https://github.com/toyeerq-glitch/reelplan-eda/commit/47d25a077331d2fb8e823435fa70fdea28772784) | 只给一侧空网表，或只在旧版放警告，再让规则名带 `Info` | [显式空表按无效处理](../tests/test_desk_partial.py)，[旧版警告可追溯，规则名称不决定严重度](../tests/test_desk_grouped_drc.py) |
| [d2dd8fc](https://github.com/toyeerq-glitch/reelplan-eda/commit/d2dd8fc166a88906350061d9125bc7bd5b7c9088) | 父级 `critical` 内只剩提示，或单侧网表的 C1 引脚字典为空。再用手机看 A2 的 I-02 | [父级保留阻断](../tests/test_desk_grouped_drc.py)，[已交的坏数据与未交的资料分开](../tests/test_desk_partial.py)，[手机摘要同时说明第 3 槽结果与缺料](../tools/check_lab.py) |

另外，从专业版一次真实取数中提取了分组的 `Netlist Error` 与 `Import Changes` 分类字段，保存在[回归用例](../tests/test_desk_grouped_drc.py)。混有警告、隐藏的分组也要核对错误。公开样例中的 C1 换网则在内存里模拟，两者来源不同。

## 如何独立核实

在仓库根目录使用 Python 3.10 或更新版本。第一行单独跑核对台用例，第二行运行含旧版回归的完整检查。

```console
python -B -X utf8 -m unittest discover -s tests -p "test_desk*.py" -q
python -B -X utf8 tools/check_all.py
```

- [112eb5f](https://github.com/toyeerq-glitch/reelplan-eda/commit/112eb5fb4b9fbdae0897d87669ac160c87780e4f) 包含最后一轮规则修正。核对台 109 项，含原版共 239 项，在 Windows 的 Python 3.11、3.14 各跑一次。另在无依赖的独立环境安装 wheel，五个样本的记录均可重算。
- [三板复采记录](../evidence/desk/recapture-final.json)来自同版本客户端的独立读取。网页试算另用[浏览器脚本](../tools/check_lab.py)与 Python 对照 168 组输入。试算只演示指定板型和第 3 槽，不能据此确认其他槽位的现场盘码。
- [可选追问](desk.md#模型边界)使用本地 DeepSeek 做过生成测试。云端仅做模拟传输。改料、缺料、扫码与回放的结论均由原始输入和程序规则确定。

这些检查支持公开试用。仍须由实际负责人核对物料、工艺、交付范围和生产条件。示例工单与扫码为模拟输入，未在产线验证。
