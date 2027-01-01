# 从二层走线到四层铺铜

这张 ED-01A 用原来的原理图、7 个器件和 58 个通孔，增加一层地和一层电源。小板用二层也能完成。四层练习用来理解哪一种连接由铜线完成，哪一种交给整片铜。

| 顺序 | 专业版图层 ID | 观察点 |
| --- | --- | --- |
| L1 | 1 | J1 的 SCL、SDA 和 SW1 的 KEY_A |
| L2 | 15 | GND，找一个接地孔和一个与铜面隔开的孔 |
| L3 | 16 | 3V3，检查 U1.36、J1 供电脚、C1.1、R1.1、R2.2 |
| L4 | 2 | SW2 的 KEY_B |

[GV](GV/report.json) 将 J1.1 接 GND、J1.2 接 3V3，[VG](VG/report.json) 交换这两个网络。两份都是完整对照工程。在实训中领取的四层题会去掉 L3 的 3V3 覆铜边框及填充，留给你恢复。电源平面须覆盖目标焊盘，同时核对其他网络的间隙。两种网络的通孔焊盘都贯穿板厚，本题不要求额外添加过孔。

## 重建与独立验证

在仓库根目录使用 Python 3.11+、嘉立创 EDA 专业版和同版本 CLI。仅最后一步需要 Shapely 2.1.2。使用新目录，以下操作不会回写参考板。将两处 GV 同时改为 VG 可重建另一种脚序。

```powershell
python -B edge/six/build_lesson.py --layers 4 --order GV --out lab4-gv
python -B edge/six/inspect_six.py --layers 4 --project lab4-gv --order GV --out proof4-gv
python -m pip install shapely==2.1.2
python -B edge/six/validate_gerber.py --layers 4 proof4-gv
```

- 前两步新建后重开，读出 4 铜、3 介质。完整参考板预期 `FOUR_LAYER_LAB_CHECKED`，原理图与 PCB 网表相同，19 段走线，飞线与 PCB DRC 组数均为 0。段数只用于核对这两份参考工程。
- 最后一步按钻孔和各层实际铜箔复算。预期 58 个孔、30 个有网名的引脚、34 组物理连接。可复查 [GV](GV/gerber-nets.json) 和 [VG](VG/gerber-nets.json) 的逐层记录。每个目录都含本次读取的 readback.json 和 ED-4L-lab.zip，可直接把最后一个参数换成 `edge/four/GV` 或 `edge/four/VG`。

标称厚度取自嘉立创 [JLC04161H-7628 四层示例](https://jlcpcb.com/features/4-layer-pcb)，从上到下为 0.035、0.2104、0.0152、1.065、0.0152、0.2104、0.035 mm，阻焊另计。专业版 4.1.148 本次用 getStackup 返回的单位与 zIndex 复核每层，容差 0.0001 mm。文件格式与 API 的单位需在当前版本重新确认。未仿真阻抗、回流或温升，未打样、上电或签核生产。
