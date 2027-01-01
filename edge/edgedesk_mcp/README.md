# EdgeDesk 助教 MCP 0.1.0

把 [EdgeDesk 1.5.0](https://github.com/toyeerq-glitch/reelplan-eda) 的教学检查接到支持 stdio 的 AI 客户端。学生在嘉立创 EDA 专业版动手，助教从当前练习读数解释下一步。只支持 EDU-02、04、06 三份教学副本。

**第一次练习可以直接用 [新手包](https://toyeerq-glitch.github.io/reelplan-eda/downloads/EdgeDesk-Start-1.5.0.zip)。** 需要从已有 AI 客户端问作业时，再单独安装这个组件。

## 安装和试跑

1. 安装 Python 3.11 或更新版，解压 [MCP 包](https://toyeerq-glitch.github.io/reelplan-eda/downloads/EdgeDesk-MCP-0.1.0.zip) 到可写目录。保留目录结构。
2. Windows 双击「1-安装并自检.cmd」，或在解压目录执行 `python -B -X utf8 setup_local.py`。首次安装联网下载 Python 依赖到当前目录的 `.venv`，再离线自检。预期输出 5 个工具、24 份存档、6 项拒绝检查通过。
3. 打开生成的 `client.example.json`。在支持 `mcpServers` 的客户端把其中 `edgedesk` 这一项合入已有配置。使用表单时，选本机 stdio，按配置分别填入 command 和 args，参数逐项填写。重启客户端。目录移动后重新解压并配置。该文件含本机路径，请勿公开。
4. 请 AI 执行「用 EdgeDesk 回放六层作业的 wrong-layer 存档。为什么还要改？」应读到 `source=recorded`、`MOVE_LAYER`、飞线 0、DRC 0 组、KEY_A 在 L1 与 L3。回放无需启动专业版。

## 读自己的练习

1. 安装并启用 [1.5.0 扩展](https://toyeerq-glitch.github.io/reelplan-eda/edgedesk/EdgeDesk-1.5.0.eext)，确认 `lceda-pro doctor` 连接正常。用新手包领取一份练习，导入为新工程，选中该副本的 PCB 页。
2. 双击「2-选择练习.cmd」或在解压目录运行 `python -B -X utf8 pair.py`。核对窗口，输入序号和层数。只有选择的作业会被读取。命令找不到时，给 pair.py 和 server.py 都加上 `--eda` 及可执行文件的绝对路径，用 `server.py --print-config` 重新生成配置。
3. 在同一客户端对话里说「请检查我正在做的六层练习，先只给提示」。动手修改后说「比较我刚才的改动」。收到 `REOPEN` 后，保存、关闭练习并在新会话重开同一工程，再运行一次「2-选择练习.cmd」。直接说「调用 edgedesk_recheck 复查六层练习」。此时请保留原 MCP 进程，先别再调用 check，以免重置对比基准。
4. 仅 `REVIEW_OK` 表示同一作业在不同会话的读数相符。`SAME_SESSION` 表示仍在原会话。`SWITCHED` 表示作业不同。`CHANGED` 表示读数变化。若客户端重启丢失基准，再做一次检查、保存重开和复查。

| 工具 | 例子 | 返回内容 |
|---|---|---|
| edgedesk_lessons | `{}` | 课程目标与合法阶段 |
| edgedesk_replay | `{"lesson":6,"stage":"wrong-layer"}` | 复算插件存档，绝不替当前工程通过复查 |
| edgedesk_check | `{"lesson":6,"feedback":"hint"}` | 配对练习的线索，省略 feedback 则给证据 |
| edgedesk_compare | `{"lesson":6}` | 重新测量，列出上一次检查或比较后发生的变化 |
| edgedesk_recheck | `{"lesson":6}` | 跨会话核对作业身份和快照 |

## 范围与隐私

- 配对在本机用户目录 `.edgedesk/mcp-binding.json`，一小时有效。同一系统用户下使用默认配置的客户端共享所选窗口，各自保留独立的内存基准。可用「3-解除配对.cmd」或 `python pair.py --disconnect` 随时解除。取消选择不会清除旧配对。请在切换项目时先解除。
- 只有本机选择器列出可见窗口。MCP 不接受工程路径、窗口标识或执行代码，不代画、不保存、不下单。运行时通过本机专业版 CLI 调用固定的插件帮助和练习读取入口，无独立网络监听端口。客户端可能把返回的读数摘要发给其模型服务，请按自己的数据要求选择客户端。
- 对照对象限本课规则、走线和铜面。L3 是六层练习的指定层。读数相符不代表已经打样、上电或通过生产验证。
- [源码与复现实验](https://github.com/toyeerq-glitch/reelplan-eda/tree/main/edge/edgedesk_mcp) · [公开工程实测](https://github.com/toyeerq-glitch/reelplan-eda/tree/main/edge/acceptance/mcp) · MIT

#嘉立创EDA AI生态热身赛
