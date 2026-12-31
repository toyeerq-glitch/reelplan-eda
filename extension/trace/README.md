# 从两张表追到四个脚

本目录是 EdgeDesk 1.4.0 的**离线样例复核工具**。插件中的实时自检、原换线尺的贴片机排程各有独立入口。这里不运行 EDA、不安装插件、不接入设备。

## 为什么复查同一块板

- 同样是海鸥 GULL-01，布局和布线版的 BOM 与坐标分别逐字节相同。读入实际 PCB 文件才能发现前者还没有走线。24 条飞线和 1 组 PCB DRC 取自专业版当时保存的报告。
- 两份布线版的 J1 坐标相同，屏幕接口工程编号和第 1、2 脚网络不同。核对领料编号与实物标记是两项独立动作。编号不能代表现场朝向和电压。
- 三个样本的 7 个位号都是通孔示例。工程标识由 EdgeDesk 定义。表中按每板原始条目计数，未推定机贴、采购包装、替代料或直通率。模拟 17 块且 J1 不符，含义是 17 个接口需要复查，不能称为已经做坏 17 块。

## 运行

从仓库根目录执行，使用 Node.js 22.14 或 24 系列。初次运行用 `npm --prefix extension ci` 安装锁文件中的依赖。之后可断网运行，终端会输出结构化结果。

~~~console
node --test extension/trace/compare.test.mjs
node extension/trace/order.mjs GV 17 ED-OLED-VG "VCC GND SCL SDA" --out inspect-17.json
node extension/trace/order.mjs --verify inspect-17.json
node extension/trace/order.mjs GV 17 ED-OLED-VG "GND VCC SCL SDA"
node extension/trace/order.mjs GV 17 ED-OLED-GV "GND VCC SCL SDA"
node extension/trace/order.mjs layout 17 ED-OLED-GV "GND VCC SCL SDA"
node extension/trace/order.mjs VG 17 ED-OLED-VG "VCC GND SCL SDA"
~~~

| 输入 | 预期 | 退出码 |
|---|---|---|
| 六组回归 | 6 项通过 | 0 |
| GV + 相反标记和编号 | POWER_HOLD、PART_HOLD，56/58，17 个 J1 待复核 | 3 |
| 复核上一份 JSON | 重算一致，原工单仍为 HOLD | 0 |
| GV + 正确标记、错误编号 | 文件 58/58，PART_HOLD | 3 |
| GV + 对应标记和编号 | REVIEW_ONLY，53 段走线，0 飞线 | 0 |
| 布局 + 对应标记和编号 | LAYOUT_ONLY，58/58，0 段走线，24 飞线 | 3 |
| VG + 对应标记和编号 | REVIEW_ONLY，54 段走线，0 飞线 | 0 |

`--out` 只新建文件。再次运行请取新文件名或省略该选项。编号为 `-` 时返回 NEED_PART。复核记录被修改、数据损坏或标记不受支持时退出 2。相同输入的复算用于发现记录不一致，不能鉴别出具人，也不能证明领料和输入标记符合实物。

## 数据路径

读取 [GV](../../edge/acceptance/GV/)、[VG](../../edge/acceptance/VG/) 和 [布局](../../edge/acceptance/layout/) 的 ZIP、报告和原生自检记录。根据清单重新计算 25 或 16 份文件摘要，核对工程中的 5 份原件，再用 [布线基板](../../edge/evidence/) 或 [布局基板](../../edge/draft-evidence/) 独立导出的 BOM、坐标和 58 处焊盘逐项比对。程序用与插件相同的文件读取代码重算接口差异。飞线和 DRC 只与专业版存档比对，不在网页中推算。需要重新读取当前工程时按 [插件说明](../../edge/README.md) 运行专业版复验。
