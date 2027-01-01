# 参考板 · 五个教学工程与一组反例

本目录保留完整参考板和未布线的布局版。要亲手完成只差一步的二、四、六层任务，请从[三份 EDU 练习](../hands_on/)进入。1.5.0 在专业版重新运行了这里的文件检查与 J1 反向标记对照。

先在 [新手入口](../../../docs/edgedesk/EdgeDesk.html) 保存一份练习，或从下表选一个现成文件。GitHub 上点文件后的 Download raw file，保存原扩展名。使用嘉立创 EDA 专业版的「导入 → 嘉立创 EDA（专业版）」导入为新工程，保留副本。教学工程不需要插入任何实物。

| 选一个起点 | 在文件里找什么 | 专业版重开记录 |
| --- | --- | --- |
| [双层布局](layout/EdgeDesk-Learn-LEARN-GV-accbed.epro2) | 先找方焊盘。58 个焊盘匹配仍可能未布线 | [0 段走线，24 条飞线，1 组 PCB DRC](layout/evidence/report.json) |
| [四层 GV](four/EdgeDesk-Lab4L-LAB-04-GV-448633.epro2) | 看 L2 地层与 L3 电源层，比较练习缺失的那片铜 | [四层铜、三层介质、19 段线与 0 条飞线](four/evidence/report.json) · [制板连接复算](four/gerber.json) |
| [六层 GV](first/EdgeDesk-Lab6L-LAB-06-GV-f87f45.epro2) | J1.1 接地，J1.2 供电。看 L3 的左键和 L4 的电源 | [6 层铜、5 层介质](first/evidence/report.json) · [制板连接复算](first/gerber.json) |
| [六层 VG](second/EdgeDesk-Lab6L-LAB-06-VG-8854ae.epro2) | J1.1 供电，J1.2 接地。网络变动集中在两个脚 | [独立的实读记录](second/evidence/report.json) · [改版差异](second/result.json) |
| [ED-02 彩屏](color/EdgeDesk-Gull-ED-02-SPI-53e6ab.epro2) | 对照板端 J2 八条信号和指定模组的 13 针线束 | [47 段走线，0 飞线](color/evidence/report.json) · [逐线表](../../gull/README.md) |

## 先找出两个孔

1. 打开六层 GV 的 PCB 页。在 EdgeDesk 菜单点「新手自检 · 读取当前 PCB」。离线体验也可以在「新手自检」里选择刚下载的练习文件。
2. 只在这次教学对照中输入 `VCC GND SCL SDA`。专业版重开后没有飞线或 DRC 组，但按这行标记只有 56/58 个焊盘符合。点定位 J1，观察方焊盘和第二脚。[自检画面](first/inspector.png) · [定位返回](first/inspector.json) · [差异报告](contrast/result.json)
3. 打开独立的六层 VG 示例，再按同一行标记核对，观察 58/58。[自检画面](second/inspector.png) · [实读数据](second/inspector.json)
4. 对真实屏幕要重新从实物或原厂资料抄录。电压、外形、背光和逻辑电平需要另行核实。这里的制板文件用于连通性复算，未按生产流程审核。

## 复现

从源码根目录执行 `python -B -X utf8 tools/check_lessons.py`，需要 Python 3.11+ 与 Node.js。它从发布 ZIP 中运行 Skill，重新读取五份原件并比对存档。要重新调用专业版，按 [Skill 操作说明](../../agent/README.md) 用新目录重建并加 `--verify`。这里保存的快照只保留单文件与证据，未包含运行时的 EDA 工作目录，别把这些快照作为 `--from` 目录。

重新按铜箔和钻孔复算需要 Shapely 2.1.2。工作目录为仓库根目录。

```powershell
python -B -X utf8 edge/six/validate_gerber.py edge/acceptance/skill/first/evidence
python -B -X utf8 edge/six/validate_gerber.py edge/acceptance/skill/second/evidence
```

两种脚序各有 58 个通孔。34 组连接包括 6 个有网名的连接组和 28 个独立焊盘。这里的对应关系只适用这两块样例板。未做阻抗、可制造性、上电或长期试验。

## 相同的工程，为什么两份导出文件的摘要不同

两次在专业版 4.1.148 重开同一份教学板。工程单文件逐字节相同。Gerber 页头时间、未调用的光圈定义和一处等尺寸丝印光圈编号有所不同。分别核实每个实际使用的光圈及其尺寸，再逐行比对绘制指令、钻孔和附件，两种脚序的对照各 15 个成员一致。两轮连通性也独立复算一致。这里判断的是这两个样例的导出内容，未评价可制造性。

复跑命令为 `python -B -X utf8 edge/six/compare_exports.py`。保留了[第一轮 GV](first/repeat.zip)、[第二轮 GV](first/evidence/ED-6L-lab.zip)、[第一轮 VG](second/repeat.zip) 与 [第二轮 VG](second/evidence/ED-6L-lab.zip)。脚本保留全部实际绘图操作，排除页头时间，用选中光圈的完整定义替换编号。普通文件仍按原始内容做摘要核对。

### 再从四层参考板的制造文件复核一次

另装 Shapely 2.1.2 后运行 `python -B -X utf8 edge/six/validate_gerber.py edge/acceptance/skill/four/evidence --layers 4`。程序逐层还原铜与通孔的连接，再与[专业版读取的焊盘](four/evidence/readback.json)比较。G1 层应连到 13 个地孔，G2 层应覆盖 C1.1、R1.1、R2.2、U1.36 和 J1.2。34 组含未接线的单孔，不代表有 34 个命名网络。验证器只适用于这种参考板和导出格式，不能替代板厂审核。
