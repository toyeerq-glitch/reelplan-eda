# 海鸥 · 桌面信息屏

第一次打开看到「灯塔」。时钟在左上，右侧是海面的灯塔，下面两行给出今天工作了多久、下一次提醒还有几分钟、当前模型还剩多少个人预算。可以在电脑上直接使用，或让板端接收像素和回传按键。无需网络服务、账户或密钥。

## 先在电脑试

打开 `Gull.html`，或在专业版的 EdgeDesk 菜单打开「海鸥 · 桌面信息屏」。没有硬件也能设置预算和计时。网页高清图只作预览。彩色发送前缩至 320 × 240 并转为 RGB565，单色按原生 128 × 64 排版。两种硬件接口不同，严禁将彩屏直接接到四针座上。

- **光线和主题**　灯塔按电脑本地时间变色，05 点晨曦、08 点白昼、17 点晚霞、20 点星夜。也可固定配色，不改时钟。太阳与月亮是插画，不使用定位。点「海湾」「日落」「瓷白」「夜航」可换其他彩色主题。「单色」使用独立的点阵排版。
- **彩屏工程**　在窗口底部保存独立的 ED-02 工程，或选择自己的文件自检。[开发与复验记录](board/README.md)附原理图、板面图、复验命令与适用边界。
- **大屏查看**　点屏幕或「大屏查看」，可在窗口内放大。在电脑或手机预览中按左右方向键或左右滑动翻页，M 键切换模型，Esc 返回。彩屏板端不读取触摸输入。到点后可直接完成或延后提醒。
- **原屏像素**　按传输前的字节还原当前画面并保存原尺寸 PNG。彩色用静态有序抖动减少渐变色带，单色预览按 128 × 64 还原。只对比数字像素，面板色差和亮度需要实测。
- **工作计时**　点「开始工作」后才累计时长，暂停期间不计。跨本地零点重新累计。连续两次更新相隔超过 90 秒或系统时间倒退时自动暂停，关闭页面停止计时。保持页面运行，浏览器冻结时提醒可能延后。
- **休息提醒**　用眼、久坐、喝水分别设置间隔，0 表示关闭。默认值只是可改的计时示例。到点后可选「已完成」或「再等 5 分钟」。设备没有医学或人体状态检测功能。
- **模型用量**　最多八个模型，各自选择次数、元或 tokens。初始均未配置。预算页显示当前模型和最多两个其他已设预算的模型，点击模型名或在放大时按 M 切换。圆弧与条形图表示剩余比例。小于 1%、用完和超支分别标示。按自己设置的总量减去累计使用量，超过预算会显示超出值。小屏缩写 k、M、B、T 代表千、百万、十亿、万亿。以电脑右侧完整数值为准。每次可记增量，也可在管理中更正绝对值。预算周期由你选择，换周期时把累计值调回零。
- **数据来源**　只有手动填写或导入预算表，没有自动读取账户的余额、聊天日志或订阅限额。电脑侧注明录入时间。可以选择「仅在本机记住」。同浏览器中取消勾选清除本工具保存的记录。未勾选时当前页面关闭后不会保留。

以下是预算导入用的示例，数字仅用于测试。允许 UTF-8 JSON，最大 8 KB。只接受列出的字段，导入前会展示将更新的模型。同名记录会被覆盖。空间不足时优先移除未设预算的占位模型，合并后超过八组有效预算则整表拒绝。请勿填写凭据。

```json
{"schema":"edgedesk.budget/1","models":[{"name":"DeepSeek","unit":"元","limit":120,"used":36.5},{"name":"Qwen","unit":"tokens","limit":1000000,"used":323455}]}
```

## 硬件边界

| 画面 | 教学目标与接法 | 状态 |
| --- | --- | --- |
| 灯塔、海湾、日落、瓷白、夜航 | ED-02，原版 Pico H，Waveshare 2.8inch Capacitive Touch LCD 的 13 针线束，ST7789 横屏，SPI，3.3 V 电源及逻辑。只接显示相关线。 | 固件候选。未测实物显示、功耗、背光或方向。 |
| 单色外屏 | ED-01A 的 J1 通过逐线核对的外置线束接 2.42 英寸四线 I²C SSD1309，128 × 64，有独立复位及电源电路的成品模组。 | 外置支架方案。未测实物，不是 0.96 英寸模块的原位替换件。 |
| 原小屏 | 原工程仅支持清单所列四针 SSD1306。可接收单色画面，保留原来的节奏按键。 | 使用原双层定制包固件。不要混装外屏固件。 |

先按模组背面版本核对[彩屏厂商接口表](https://www.waveshare.com/wiki/2.8inch_Capacitive_Touch_LCD)和[彩屏原理图](https://files.waveshare.com/wiki/2.8inch-Capacitive-Touch-LCD/2.8inch_Capacitive_Touch_LCD_Sch.pdf)。排线、其他 2.8 英寸模块、Pico-ResTouch 套件及 5 V 电平都不在此引脚表适用范围。彩屏用 LCD_CS、LCD_DC、LCD_RST 和背光控制输入，均为独立信号。MISO、触摸和中断本版不用。背光引脚只能接模组的逻辑控制输入。不要用 GPIO 给背光灯珠供电。

| 彩屏线名 | Pico H | 物理脚号 | 转接板 J2 |
| --- | --- | --- | --- |
| VCC | 3V3 OUT | 36 | 1，方形焊盘 |
| GND | GND | 共地 | 2 |
| SCLK | GP10 | 14 | 3 |
| MOSI | GP11 | 15 | 4 |
| LCD_CS | GP12 | 16 | 5 |
| LCD_DC | GP13 | 17 | 6 |
| LCD_RST | GP14 | 19 | 7 |
| LCD_BL | GP15 | 20 | 8 |

J2 采用自定义 1 × 8、2.54 mm 接口。上述序号只指转接板端。屏幕端必须按原厂定义逐线转接，禁止按线束颜色或顺序直连。请先独立验证排线方向、3.3 V 电流余量、IO 电平、背光控制方式、启动电流和连接空间。电气或机械条件有一项未确认时，限于离线预览，勿通电。

单色屏可参考[四线 SSD1309 模组规格](https://core-electronics.com.au/large-oled-i2c-display-ssd1309.html)与[控制器手册](https://files.waveshare.com/wiki/2.42inch-OLED-Module/SSD1309Datasheet.pdf)。GP20 为 SDA、GP21 为 SCL。需核实供电、电平、总线上拉、复位时序和地址。0x3C、0x3D 的应答不能证明型号。不同屏幕的 SPI / I²C 桥接电阻和控制器配置可能不同。

## 固件与检查

使用原版 Raspberry Pi Pico H 的 CircuitPython，先备份原文件。仅在人工核实硬件后选择一个独立固件目录。复制目录内文件到 CIRCUITPY 根目录后重新连接，参考 [CircuitPython USB CDC](https://docs.circuitpython.org/en/latest/shared-bindings/usb_cdc/index.html)。使用桌面 Chrome 或 Edge 打开独立网页，选匹配主题，点连接并选择专用 DATA 串口。不要选 REPL。两份应用互斥，不会自动安装。

在屏幕专用固件中，短按 A 换页，短按 B 换模型，长按 A 确认当前首个提醒，长按 B 切换工作与暂停。长按阈值为 1.1 秒，松开时响应。USB 断开或约 30 秒未接收更新会熄屏。时钟和计时来自电脑，没有独立电池时钟或后台服务。

彩屏分段校验失败时，固件熄屏并回一次错误，丢弃这一包残留的像素。输入连续空闲 180 毫秒后才恢复握手。网页遇到传输错误会断开，不自动重发。请核对设备型号和专用串口后，再点「连接信息屏」。

仓库根目录可执行以下测试。需要 Python 3.11+ 及 Node.js 20.17+，跨语言测试要先在 extension 目录执行 `npm ci`。

```powershell
python -B -m unittest discover -s edge/gull
node --test extension/tests/desk.test.mjs extension/tests/desk-look.test.mjs
```

新增逐点检查需要 Pillow 和 Playwright。先构建扩展，再运行 `python -B edge/gull/check_preview.py --channel msedge --out frames`。使用已安装的 Edge，或者安装 Playwright Chromium 并省略 --channel msedge。测试进程使用软件绘制的 Canvas，避免不同次 GPU 渐变舍入造成的单个颜色位变化，不影响日常使用。模拟 USB 连接，截获 26 帧彩屏和 4 帧单色数据。每帧彩屏分 24 包发送，每帧单色发送 1 包。用固件接收代码重组后，和同一时刻导出的原屏 PNG 逐点比对。不同系统和浏览器的字体渲染可能有差异。

测试包含串口模拟、校验损坏、半帧、错序、首帧点亮、超时熄屏、按键、SPI 窗口、跨午夜计时与预算导入。数据链路的通过范围截至模拟总线，不包含实物验收。

## 界面设计参考

「灯塔」参考了 [CYD Weather Station](https://github.com/nicholaswilde/cyd-weather-station) 的小屏主题处理和 [TFT_eSPI](https://github.com/Bodmer/TFT_eSPI) 的圆弧仪表思路。灯塔、海岸、帆船、星空与时钟数字在本项目里用 Canvas 路径绘制。电脑先以 3 倍尺寸渲染，发往屏幕前缩小并量化到 RGB565。没有沿用这些仓库的图片或代码。

[ThingPulse 的 OLED 示例](https://github.com/ThingPulse/esp8266-oled-ssd1306/blob/master/examples/SSD1306UiDemo/SSD1306UiDemo.ino)启发了分屏与统一页码指示，[WouoUI](https://github.com/RQNG/WouoUI)启发了短过渡和双键交互，[LVGL Widgets](https://github.com/lvgl/lvgl/blob/master/demos/widgets/lv_demo_widgets.c)用来对照嵌入式图表的信息层次。[ESP32 圆形表盘](https://github.com/supercrossed/esp32-gc9a01-clock/blob/main/README.md)提供了观察指针可读性的参考。图标、风景和瓷白表盘均由本项目绘制。简体点阵使用 [Fusion Pixel Font](https://github.com/TakWolf/fusion-pixel-font)，许可随包提供。
