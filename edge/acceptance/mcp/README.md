# 用 MCP 复查三份真实练习

[接口与安装](../../edgedesk_mcp/README.md) · [实测结果 JSON](verification.json) · [联调脚本](../../edgedesk_mcp/verify_live.py) · [分发包](../../../docs/downloads/EdgeDesk-MCP-0.1.0.zip)

学生已经把线接通，为什么助教仍然建议改层？在这里，AI 客户端可以获取专业版的测量值，解释改前和改后的差别。练习条件由程序根据测量复核。

## 实测结果

Windows，嘉立创 EDA 专业版 4.1.148.7025a4ca，EdgeDesk 插件 1.5.0，MCP 组件 0.1.0，Python 3.11、MCP SDK 1.30.0。客户端通过 stdio 与解压后的服务通信，协商的协议版本为 2025-11-25。

| 作业 | 读板 | 由独立脚本模拟的操作 | 本次结果 |
|---|---|---|---|
| EDU-02 | `ROUTE` | 保留原有连接，补齐 SDA | 飞线 1 → 0，走线层 L1 |
| EDU-04 | `POUR` | 重建 3V3 电源面 | 飞线 4 → 0，五孔接入，L3 命中 142/153 个样点 |
| EDU-06 | `ROUTE` | 先把 KEY_A 接到顶层，再改回 L3 | 两次都无飞线、无 DRC 报错。混走 L1 和 L3 时返回 `MOVE_LAYER`。只要提示时不返回目标层和答案 |

三份作业在改对后均双读并返回 `REOPEN`。在原会话要求复查，三次均为 `SAME_SESSION`。真正关闭并重开同一工程，重新授权后双读，三次均为 `REVIEW_OK`。每个主要阶段都与独立调用插件的读数核对。工具只读，写入仅来自测试专用的模拟学生脚本，原始练习文件的校验值保持不变。

本次测试调用真实专业版和 MCP SDK。脚本代替人在临时目录为自己创建的后台会话配对，未测试各种第三方客户端的设置界面。未调用大模型，未进行真人学习效果评估，也未验证实物。模型表现见[独立记录](../../agent/模型实测.md)。

## 如何复现

只看 MCP 通信时，解压分发包后按[安装说明](../../edgedesk_mcp/README.md)运行离线自检。无需启动 EDA。若已有 SDK，运行 `python -B -X utf8 smoke.py`。预期为 5 个工具、24 份存档、6 项拒绝检查。

在源码根目录复现实测，先安装 Python 3.11+、Node.js 24 和专业版，在专业版启用 1.5.0 插件。确保 `lceda-pro doctor` 连接正常。以下 PowerShell 命令只在临时教学副本上模拟动手，输出文件请用新文件名。

```powershell
npm --prefix extension ci
npm --prefix extension run build
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r edge/edgedesk_mcp/requirements.txt
.\.venv\Scripts\python.exe -B -X utf8 edge/edgedesk_mcp/verify_live.py --out mcp-local.json
```

无需连接 EDA 或安装 SDK 也能做两项复查。第一条核对分发包、三份联调记录与课程证据。第二条使用测试读数检查错误题号、未配对、过期、换工程、读取中切换配对、两次测量不一致、提示泄露等情形。

```powershell
python -B -X utf8 tools/package_mcp.py --check
python -B -X utf8 edge/edgedesk_mcp/test_bridge.py
```

#嘉立创EDA AI生态热身赛
