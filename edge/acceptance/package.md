# EdgeDesk 1.5.0 安装后实测

Windows 版嘉立创 EDA 专业版 4.1.148.7025a4ca。用专业版 CLI 在离线环境安装并启用本地包，随后另开练习副本，调用已注册的公开接口。未使用预览脚本替代已安装的扩展。分发文件摘要见 [SHA256SUMS](../../docs/edgedesk/SHA256SUMS.txt)。

- `external.edgedesk.exercise` 的[三项作业](hands_on)覆盖领题、改线或铺铜、保存和重开。另有[11 个错误案例和 3 个正常对照](limits/README.md)。这些记录来自脚本操作临时副本。
- 专业版负责提供飞线、规则检查和几何数据。插件只读 PCB。写板动作在测试目录的 `exercise.js` 和 `challenge.js`，不随 Skill 分发。真实窗口内的菜单点击和新手录屏应单独验收。
- 需要复跑时，使用新的空目录名，在仓库根目录按顺序运行以下命令。第一条需要已安装 Node.js 依赖。需要本机已启用同版插件，官方 CLI 已就绪。

~~~powershell
npm --prefix extension run build
python -B -X utf8 edge/acceptance/workshop.py --installed --out local-proof
python -B -X utf8 edge/acceptance/challenge.py --installed --out local-limits
python -B -X utf8 edge/agent/replay_tutor.py --boards-only
~~~

前两套脚本会在本机重做作业，最后一条只复核仓库中的已保存证据。它不会把刚刚生成的新目录混入归档。

[已安装接口结果](installed.json)来自另一全新离线会话。脚本只核对已安装扩展的 UUID、版本、发布者、入口、文件大小和帮助标题。分发包按 SHA-256 核对，安装后的文件不作同等摘要声明。未向会话注入扩展脚本。直接调用 `external.edgedesk.checkScreen` 和 `external.edgedesk.locate`，GV 正确标记匹配 58/58。只交换前两项标记，结果为 56/58，返回 `POWER_HOLD` 并定位到 J1。两次均零飞线、零组 PCB DRC。输入工程摘要不变。没有接实物或上电。

## 重做 1.5.0 的 J1 复验

先在全离线专业版安装并启用 [1.5.0 插件](../../docs/edgedesk/EdgeDesk-1.5.0.eext)。本命令不会代装插件或改全局运行模式。在仓库根目录运行，命令要求已安装 Node.js、Python 和专业版 CLI。

~~~powershell
$run = Join-Path $env:TEMP ("gull-" + [guid]::NewGuid())
Expand-Archive docs/edgedesk/edgedesk-skill-1.5.0.zip $run
Push-Location "$run/edgedesk"
try {
    node bin/agent.cjs --idea "我叫海鸥，板上印 LAB-06" --practice 6 --order GV --verify --out first
} finally {
    Pop-Location
}
python -B edge/acceptance/package_rpc.py "$run/edgedesk/first" --installed --record "$run/installed.json"
~~~

## 1.4.0 下载包复验归档

以下只描述旧版的安装排查。新版的已安装入口结果见上方。

本次在 Windows、Node.js 24.15.0、Python 3.14.4 与嘉立创 EDA 专业版 4.1.148.7025a4ca 离线会话中复测。只使用新生成的工程和临时副本。原始版本为 [b025138](https://github.com/toyeerq-glitch/reelplan-eda/tree/b025138b5c0f87d65483c65cdbae563d4b380c1e)。

| 发行文件 | SHA-256 |
| --- | --- |
| EdgeDesk-1.4.0.eext | 0fdfa59abb7eecae2a82c4708d042eac35319a97363f766e94deb3b9d54e53ea |
| edgedesk-skill-1.4.0.zip | 5f4319c7c1f1caa367f98a147d7130e7276a87120183e956595664752a85fb65 |
| 生成的六层 GV .epro2 | d2fbd03a5a025bfabc1141c6a6c921c611739881b48233378ac3fea73f263f87 |

### 旧版复现方法

在包含本页和同目录 package_rpc.py 的工程根目录打开 PowerShell。需要本机可运行 lceda-pro。每次生成都用新的目录。

~~~powershell
$run = Join-Path $env:TEMP ("gull-" + [guid]::NewGuid())
Expand-Archive docs/edgedesk/edgedesk-skill-1.4.0.zip $run
Push-Location "$run/edgedesk"
try {
    node bin/agent.cjs --idea "我叫海鸥，板上印 LAB-06" --practice 6 --order GV --verify --out first
} finally {
    Pop-Location
}
python -B edge/acceptance/package_rpc.py "$run/edgedesk/first"
~~~

| 检查 | 预期 | 实测 |
| --- | --- | --- |
| Skill 重开六层副本 | 6 个铜层、0 飞线、0 组 PCB DRC | live.ok 为 true，SIX_LAYER_LAB_CHECKED，6 层、58 个焊盘、0 飞线、0 组 PCB DRC、原理图 DRC 0 |
| 包内自检输入 GND VCC SCL SDA | 58/58，PCB_MATCH | 58/58，无差异，0 飞线、0 组 PCB DRC |
| 包内自检输入 VCC GND SCL SDA | 56/58，POWER_HOLD | 56/58，J1 第 1、2 脚不符，定位成功，0 飞线、0 组 PCB DRC |

最后两行由同一条 Python 命令依次执行。它核对工程摘要后从 .eext 读取 dist/index.js，追加 activate() 调用，通过专业版 invoke --code-file 运行并调用自检面板使用的 edgedesk.screen.v1 和 edgedesk.pick.v1。反例只改输入标记，板上走线未改，故 DRC 仍为零。没有接入实物或通电。

### 旧版安装排查结果

1. 发行包未改动。8 个 ZIP 条目通过 CRC 校验。根目录 extension.json 与工程一致，版本 1.4.0，要求 ^4.1.140，入口 ./dist/index 对应 dist/index.js。该写法与[官方示例](https://prodocs.lceda.cn/cn/api/guide/extension-json.html)一致。
2. 从仓库路径传给 extension install 时，离线、半离线会话均返回 false。编辑器日志记载 readFileSync denied 和 outside-allowed-roots。使用 SYS_FileSystem.getProjectsPaths() 返回的本地 projects 目录下的新临时子目录，复制同一 SHA-256 文件后，离线会话返回 true。
3. functions 列出 f810fbc2bb054467a6230e4c312d25a6、1.4.0、./dist/index。以该 UUID 调用 invoke --fn activate 未提供 --code，返回 INVALID_ARGS，提示 code must be a non-empty string。不能据此判断菜单或 activate 实现有误。未获得已安装入口的三个样例结果。
4. 销毁会话后，另一空白离线会话仍列出本次安装。核对 UUID、版本、安装时间、文件大小和未开启在线同步后，仅卸载本次测试扩展。卸载后匹配数为 0，再开空白离线会话仅见内置扩展。未改账号、云工程或全局模式。
5. [CLI 指南](https://prodocs.lceda.cn/cn/api/guide/cli.html)要求针对会话执行扩展操作。本机实测会话销毁不会自动撤销安装。已从复验脚本移除 --install。下一步应使用可销毁的独立客户端环境，安装后从菜单打开新手自检，核对上述三项结果。

## 1.4.0 历史补充复核

使用安装了工程依赖的 Python 环境执行以下命令，实读本次导出的 Gerber 和钻孔数据，得到 58 个金属化孔和 34 个物理连通组。

~~~powershell
python -B edge/six/validate_gerber.py "$run/edgedesk/first/evidence"
~~~

新手包 35 项与仓库一致，Skill 内 23 个摘要匹配。两份演示和两份产品片完整解码，演示二维码指向独立分支，60 段字幕内容和时序一致。

72 份历史模型输出只做离线重放。按工具选择、最终状态、端到端三项依次计分，每项满分 24。Qwen3 1.7B 为 23、23、22，MiniCPM5 2B 为 24、24、24，Ministral 3 3B 为 24、23、23。未发起新的模型调用。

## 可选的解压后浏览器测试

已有 Microsoft Edge 和 Python 版 Playwright 时，在仓库根目录执行 `python -B -X utf8 tools/smoke_start.py`。脚本先把已构建的新手包与源码逐项比对，再在临时目录解压，使用独立的离线浏览器页面，检查六个不同下载目标、四道自测的反馈与原始证据、内层对照图、模型逐题记录和窄屏布局。不连接个人浏览器资料、专业版或模型。

四道离线自测基于已有工程读数。要确认学习者自己的作业，仍需在专业版里重新读板。[七次独立制板文件导出](sections/README.md)另有可选的几何复算。
