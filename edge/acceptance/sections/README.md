# 五孔都接通，电源面就算铺好了吗？

这里的七份独立制板导出用于复验 [EDU 反例](../limits/README.md)。每次从原始练习新建临时副本，按相同脚本完成一个改动，用已安装的 EdgeDesk 扩展检查，导出后复读同一文档。每个案例都保留两层内层图形和通孔文件。打开[离线对照页](../../../docs/edgedesk/Readback.html#narrow)，切换「看 EDA 原图」和「看内层复算」。

| 实验 | 制板图形重建 | 对照结果 |
|---|---|---|
| [窄铜条](narrow.svg) | [L3 铜](narrow.G2)与[通孔](narrow.DRL) | [5 孔连通，51/153](narrow.proof.json)，孔间填充不足 |
| [漏接一孔](partial.svg) | [L3 铜](partial.G2)与[通孔](partial.DRL) | [4 孔连通，100/153](partial.proof.json)，超过本题 60% 门槛，R2.2 仍漏接 |
| [完整电源面](clean.svg) | [L3 铜](clean.G2)与[通孔](clean.DRL) | [5 孔连通，142/153](clean.proof.json)，两项都满足 |
| [误裁地铜](crop.svg) | [L2 铜](crop.G1)与[通孔](crop.DRL) | [13 孔连通，150/153](crop.proof.json)，但与[原地铜范围](clean.G1)不同。要另验原有覆铜 |
| [折返](fold.svg) | [L3 铜](fold.G2)与[通孔](fold.DRL) | [3 个按键孔](fold.proof.json)接通，重叠部分合并成突出的铜尾 |
| [支线](spur.svg) | [L3 铜](spur.G2)与[通孔](spur.DRL) | [3 个按键孔](spur.proof.json)接通，另有多余线尾 |
| [六层正常对照](refresh6.svg) | [L3 铜](refresh6.G2)与[通孔](refresh6.DRL) | [3 个按键孔](refresh6.proof.json)接通，与异常图对照 |

![窄铜条只命中 51 个采样点](narrow.svg)

![第二份作业点数够了，但右侧电源孔缺少连接](partial.svg)

![完整电源面连接到五个孔](clean.svg)

## 如何复核

- G1 是本组物理 L2，G2 是物理 L3。以 DRL 的 58 个孔位和孔径逐一对应同版参考板的焊盘。根据正片加铜区域、焊盘与走线的并集，找出覆盖多个孔心的连续铜区，再核对孔位集合。此处描述的是当前内层的绘图结果，未模拟钻削或公差。原始层文件不能单独送板厂。
- 对电源和地，仅从 Gerber 填充区域复算 17 × 9 个等分网格的中心。`grid` 自上而下、自左至右，1 表示命中。只计填充的 `fillHits` 与插件读到的数量一致。若把焊盘等图形也算入，窄条和完整电源面会分别得到 57 与 148。图上金色为铜，棕色为焊盘，图例和位号用于阅读。数值计算早于绘图，显示时的坐标舍入不参与判定。
- 两个不同副本会创建不同的对象编号。对照时核对相同练习源文件、编辑动作、扩展、走线特征、规则、逐层边界和填充摘要。各自在导出前后检查快照。此处不要求两个临时工程共用同一份快照。每份记录保留第二次测量的原值。
- 反向读图只适用于这两个教学板的正片导出格式。多段线合并成铜以后，无法只凭外形断定原始操作是折返还是多画了支路，仍需对应的工程线段信息。命中率也不能说明铜面积、回流路径、阻抗、温升或载流能力。

## 重做步骤

在仓库根目录执行。第一条使用 Python 3.11+ 和 Shapely 2.1.2 从存档复算七次导出并核对图表。后两条需要在 Windows 启动嘉立创 EDA 专业版、安装同版扩展、按[安装说明](../package.md)构建并确保 CLI 可用。请使用新目录。

~~~powershell
python -B -X utf8 edge/six/plot_sections.py
python -B -X utf8 edge/acceptance/export_sections.py --out my-sections
python -B -X utf8 edge/six/plot_sections.py --input my-sections --write
~~~

[测试与导出](../export_sections.py) · [解析与绘图](../../six/plot_sections.py) · [课程内采样](../../../extension/src/plane-check.js)。没有 Shapely 时，可以用 `python -B -X utf8 tools/build_readback.py --check` 核对文件摘要和已保存的测量关系，这一步没有重新计算几何。
