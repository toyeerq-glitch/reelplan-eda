# 海鸥桌面屏的显示与装配依据

[在线查看原屏像素](https://toyeerq-glitch.github.io/reelplan-eda/#pixels)　·　[外壳尺寸对比](https://toyeerq-glitch.github.io/reelplan-eda/#fit)　·　[下载与检查工程](https://toyeerq-glitch.github.io/reelplan-eda/#start)

这份设计能生成彩色画面。ED-02 是双层转接板，电脑运行海鸥网页，原版 Raspberry Pi Pico H 接收 USB 数据并通过 SPI 驱动外屏。时钟、预算和提醒来自电脑。预算由用户手动录入或导入。板上没有模型推理或独立时钟，当前版本未实现脱离电脑运行。

## 画面从哪里来

网页绘制灯塔和文字，按 320 × 240 的分辨率编码为 RGB565。一帧包含 153,600 字节的像素，分成 24 包，每包十行。表中为固件通过模拟总线写出的画面。测试时间和金额是演示数据。

| 灯塔时钟 | 模型预算 | 休息提醒 |
| --- | --- | --- |
| ![时钟原屏像素](harbor-day.png) | ![预算原屏像素](harbor-models.png) | ![提醒原屏像素](harbor-wellness.png) |

[浏览器到固件的回放测试](../../../edge/gull/check_preview.py)运行发布版对应的网页。测试替代 USB 串口和 SPI 引脚，执行[接收器](../../../edge/gull/color/transport.py)和[写屏驱动](../../../edge/gull/color/panel.py)。它检查片选、命令与数据、每次写入的窗口范围和首帧背光时机，再比较输出字节还原的图像与网页同一时刻导出的图像。26 个彩屏场景覆盖 624 个窗口，像素差异均为 0。另有 4 个独立的单色场景。[逐帧结果](../../../edge/gull/frames.json)中 `hardwareTested` 为 `false`。

板端每次只处理十行。测试未连接实物，不测量供电、亮度、色序、扫描方向、USB 时延或实际刷新率。首页的四时段产品图、侧键特写和 96 帧转台动画来自本项目 Blender 模型。13 秒短片沿用原来的灯塔表盘预览。

## 选屏与接线边界

目标是微雪 2.8inch Capacitive Touch LCD，使用 13 针线束的显示信号。竖向 240 × 320 面板横放后对应 320 × 240，显示区域为 57.60 × 43.20 mm。当前只实现显示，未接入触控。请先核对实际版本和线名。[微雪规格与接插件定义](https://docs.waveshare.net/2.8inch_Capacitive_Touch_LCD/)　·　[屏幕图纸和芯片手册](https://docs.waveshare.net/2.8inch_Capacitive_Touch_LCD/Resources-And-Documents/)

ED-02 的 J2 是自定义八针接口。它与模组的 13 针接口顺序不同，也不兼容 ED-01A 的四针接口。工程的 SCLK 和 MOSI 分别接 GP10 与 GP11，符合 RP2040 的 SPI1 功能映射。接线、电源余量、逻辑电平、背光控制及机械配合未经实物确认，不能直接据此通电或下单。[接线表与限制](../../../edge/gull/README.md)　·　[RP2040 数据手册表 2](https://datasheets.raspberrypi.com/rp2040/rp2040-datasheet.pdf#page=14)

## 外壳与 PCB 的正视叠图

![圆角和两处按键的位置对比](fit.svg)

| 对象 | 对照尺寸和位置 |
| --- | --- |
| [ED-02 板框及开关定义](../../../edge/gull/board/ed02.py) | 3000 × 2200 mil，即 76.20 × 55.88 mm。SW1 与 SW2 中心为 (1950, 430) 和 (2640, 430) mil，板面横排。 |
| 海鸥屏外观模型 | 正面外轮廓 80.00 × 57.60 mm，圆角 R7。右侧键中心距机身顶面分别为 19.8 和 34.8 mm。 |
| 假设 | 板框和外轮廓在同一平面投影，长边水平，中心重合。未计入外壳壁厚、装配公差和支架。 |

每侧水平余量为 1.90 mm，垂直余量为 0.86 mm。板角到同侧圆角圆心的距离为 `hypot(7 − 1.90, 7 − 0.86) ≈ 7.982 mm`，比半径多约 0.982 mm。侧键的方向和位置也与开关不符。此叠图只检查外形投影。做样机前还要解决板框、按键传力、屏幕固定、元件高度、USB 开口和线束弯折空间。

## 如何复验

在仓库根目录使用 Python 3.11 以上版本。前两条命令检查静态文件和固件。浏览器检查需安装 Playwright、Pillow 和本机 Edge，先按[扩展说明](../../../extension/README.md)构建。输出路径 `proof-gull-frames` 应为新目录。

```powershell
python -B -X utf8 tools/site_harbor.py --check
python -B -X utf8 edge/gull/test_color.py
python -B -X utf8 edge/gull/check_preview.py --channel msedge --out proof-gull-frames
python -B -X utf8 tools/smoke_home.py
```

[专业版重新导入报告](../../../edge/gull/board/evidence/imported.json)记录 58 个焊盘、47 段走线、0 条飞线与 0 组 PCB DRC 问题。自检只比较工程与参考文件，无法验证真实屏幕或外壳装配。

#嘉立创EDA AI生态热身赛
