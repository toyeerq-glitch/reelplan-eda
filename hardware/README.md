# 换线尺的两块示例板

两块板共用 **1 kΩ 电阻和 100 nF 电容**。指示灯板的 R1、R2 可以从同一盘取料。传感器板的 R1、R2 虽然封装相同，阻值和料号却不同。用这两份工程可以同时检验合并位号、保留料盘和错料追溯。

| [双路指示灯 · RP-I / A1](indicator/Indicator.eprj3) | [电阻探头转接板 · RP-S / A1](sensor/Sensor.eprj3) |
| --- | --- |
| [![指示灯板布线与丝印](indicator/pcb.png)](indicator/preview.png) | [![传感器板布线与丝印](sensor/pcb.png)](sensor/preview.png) |
| [原理图](indicator/schematic.png) · [裸板预览](indicator/preview.png) · [完整目录](indicator/) | [原理图](sensor/schematic.png) · [裸板预览](sensor/preview.png) · [完整目录](sensor/) |

请复制完整的 `indicator/` 或 `sensor/` 目录，用嘉立创 EDA 专业版桌面客户端打开其中的 `.eprj3`。这个文件是工程索引，`sch/` 和 `pcb/` 内含原理图、板图和库记录。点开上表的板图可看客户端二维预览。

## 导出时核对什么

| BOM 的 Supplier Part | 含义 | 指示灯板 | 传感器板 |
| --- | --- | --- | --- |
| `RP-R0603-1K` | 1 kΩ | R1、R2 | R2 |
| `RP-R0603-10K` | 10 kΩ | — | R1 |
| `RP-C0603-100N` | 100 nF | C1 | C1、C2 |
| `RP-LED0603-RED` | 红色 LED | D1 | — |
| `RP-LED0603-AMB` | 琥珀色 LED | D2 | — |

`RP-*` 是示例用的内部料号，`ReelPlan` 是示例供应商。实际采购前需指定实物料号并重新核对封装及极性。演示时按 BOM 的 `Supplier Part` 认料，坐标表的 `Device` 保留器件名称。单改 R1 的供应商料号，器件名称可以保持原值。

- 两板均在顶面贴装。指示灯板应有 4 行 BOM、5 个贴片位号，传感器板应有 3 行 BOM、4 个贴片位号。每块板导出 6 行坐标。
- J1 和 J2 是板上的接线焊孔，已设 `Add into BOM=no`。坐标表保留焊孔，`SMD=No`。装配配置需明确排除指示灯板的 J1、传感器板的 J1 和 J2，原因可填“板上焊孔，直接焊线”。这条依据只适用于这两份设计。
- 客户端 4.1.140 的两个 `csv` 导出都是带字节序标记的 UTF-16LE 制表符文本。坐标单位选毫米，原点位于板框左下角。工程版次和工单数量由装配配置提供。

## 电路与接线

两板均为 960 × 600 mil（24.384 × 15.24 mm）双层板，底层有实心 GND 覆铜。焊孔从上到下编号，方形焊盘为 1 脚，孔距 2.54 mm。0603 贴片焊盘中心距 60 mil，每个焊盘为 34 × 38 mil。

**指示灯板。** J1 依次接 3.3 V、GND、A_N、B_N。两路低电平有效。A_N 通过 R1 点亮 D1，B_N 通过 R2 点亮 D2。LED 左侧括号标出 1 脚阴极，2 脚阳极接 3.3 V。C1 跨接电源。外接驱动器应能灌入 LED 电流，亮度取决于实际器件。

**传感器板。** J1 依次接 3.3 V、GND、ADC。J2 接两线无源电阻探头，上端为 SENSE，下端为 GND。以 10 kΩ NTC 为演示对象。R1 上拉，R2 和 C2 滤波，C1 给电源去耦。忽略 ADC 输入负载、漏电与误差，稳态电压为 `3.3 V × R探头 / (10 kΩ + R探头)`。探头为 10 kΩ 时约 1.65 V。开路时趋近 3.3 V，短接时趋近 0 V。

## 复核结果

[检查摘要与工程文件 SHA-256](checks.json) 记录实际运行结果。嘉立创 EDA 专业版 4.1.140.8cc86230 在半离线模式打开全新副本，未先执行“导入变更”。两份工程的原理图和 PCB 严格 DRC 结果均为空，飞线均为 0。客户端网表与设计逐脚相符，分别核对 14 和 13 个引脚，且每板都有 1 个与底层 GND 区域关联的覆铜结果。

本地另检验了布线、焊盘重叠、原理图版面和网表。单文件格式验证的 `REF_UNVERIFIABLE` 为跨文件编号提示，可在工程索引中核对对应板号和原理图编号。工程没有 3D 模型。图中为软件渲染。本次未打样、通电、校准或进行制造验收。

## 从源数据重新生成

已有工程可直接用于导出。重建使用 Python 3.10+ 标准库、Node.js 18+、本地 [EPRJ3 Skill 2.2.13](https://github.com/easyeda/easyeda-eprj3-skill/tree/594be6ebd1febc3001fd3aa3787eba7ffbd37b47) 和带 CLI 的专业版桌面客户端。需要定位可执行文件时可使用[官方 CLI Skill 检测脚本](https://github.com/easyeda/easyeda-cli-skill/tree/0bbcd31e0903db6b4ca2db35129d8a68fea27bb0)。以下命令从仓库根目录运行，按本机安装位置替换两个工具路径，并选择尚不存在的输出目录。

```powershell
python hardware/source/rebuild.py --skill ../easyeda-eprj3 --eda lceda-pro --out out/reelplan-a1
```

1. [boards.py](source/boards.py) 定义自绘符号、封装、引脚网络及逐段走线。[art.py](source/art.py) 定义标识、丝印和图纸说明。[project.py](source/project.py) 统一器件引用，合并同一节点的导线，填入料号并移除工具默认图框。
2. [rebuild.py](source/rebuild.py) 先用官方工具生成工程并检查格式，再在临时副本中调用 [fill.js](source/fill.js)。客户端从边缘内缩 24 mil 的矩形区域生成底层覆铜。只将覆铜区域及填充结果两条记录写回工程。
3. 脚本执行布线与网表复核，再通过 [review.js](source/review.js) 打开另一个干净副本，等待工程、图页和 PCB 就绪，逐位号比对 BOM、贴片坐标与网表，并输出三张原生图和检查摘要。每次重建都会生成新的内部编号、时间戳和哈希，可按位号、物料和几何复验。

电路、符号、封装、布线、说明及重建脚本按仓库 [MIT 许可](../LICENSE) 发布。工程中的通用电源标记和工程结构由官方工具生成，工具与客户端需单独获取。工程索引中的所有者、创建者、修改者标识由离线生成器随机分配，未嵌入账号资料、商城器件、第三方图框或模型。
