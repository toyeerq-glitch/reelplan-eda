# ED-02 彩屏转接板

本板是海鸥信息屏的独立练习工程。按[接线表和模组范围](../README.md)核对 3.3 V、外屏线名、安装方向和驱动。J2 是自定义八针插座。只做显示，不支持触摸。它和四针 ED-01A 不能互插。

## 三步读图

1. 打开 `Gull.html` 或专业版 EdgeDesk 的「海鸥」窗口。在「彩屏工程」选择「保存 .epro2」。单文件包含原理图与 PCB。将它导入专业版的新工程，练习时先不接设备。
2. 断电对照 J2 方焊盘。查看 J2.1 → U1.36、J2.3 → U1.14、J2.4 → U1.15，并按完整引脚表继续查看其余信号。检查排线和背光前不要通电。
3. 回到「彩屏工程」选「自检彩屏工程」，读取 .epro2 或保存后的 .epcb2。核对 58 个焊盘、8 条 J2 引脚映射、元件位置、走线与铺铜指纹。在专业版同步检查原理图、飞线和 DRC。文件一致不证明实物接线、电气余量或屏幕朝向。

## 可复核的工程

- [工程入口](ED-02/EdgeDeskSPI.eprj3) 依赖旁边的 pcb、sch 子目录。不要只下载该入口文件。
- [原理图](evidence/schematic.png)、[PCB 图](evidence/pcb.png)和[板面预览](evidence/preview.png)由专业版 4.1.148.7025a4ca 导出。[原始读取值](evidence/readback.json)包含逐焊盘位置、形状、钻孔和网络信息。
- [独立检查](independent.json)覆盖结构、网表、ERC、封装与走线。[专业版原工程复验](evidence/report.json)和[网页导出再导入复验](evidence/imported.json)分别记录源文件摘要与检查结果。单文件经导入会重建本地文档，字节级摘要可以不同。
- 本次两次结果均为 5 个器件，58 个焊盘，34 个接入网络，24 个留空，47 段走线，0 过孔，1 区底层 GND 铺铜。原理图和 PCB DRC 均未报问题，0 条飞线。本地格式验证中 REF_UNVERIFIABLE 属于跨文档参考信息，详见 JSON，仍需用专业版复验网络。
- 原理图库和封装是教学定义，ED 开头的料号是本地标识。板载器件表不含外屏、转接线和支架，BOM 不能直接下单。尚未做实体配合、压降、信号完整性、量产工艺和常温实测。

## 自己复验

Windows 安装匹配的嘉立创 EDA 专业版与 CLI，退出冲突工程，使用 Python 3.11 以上版本在仓库根目录运行。指定空闲的新输出路径。脚本只复制单板、单页工程相关文件，在新的离线会话读回并核对原件摘要。

```powershell
python -B -X utf8 edge/gull/board/verify_ed02.py --project edge/gull/board/ED-02 --out proof-gull
```

预期 report.json 的 status 为 CHECKED_IN_EDA。若板型错误、关键网络不匹配、飞线未闭合或检测出 DRC 项，命令失败。未验证实物的结果始终保留 hardwareTested 与 releaseAuthorized 为 false。

从源定义重建需要本地 easyeda-eprj3-skill 2.2.13 和 Node.js 20.17+。以本机目录替换 EPRJ_SKILL。生成器将走线清单交给构建器，随后由专业版在临时副本上实际铺铜，独立检查和专业版重开均通过才输出成功。每次构建的 UUID 可能变化。

```powershell
python -B -X utf8 edge/gull/board/rebuild_ed02.py --skill $env:EPRJ_SKILL --out fresh-gull
```
