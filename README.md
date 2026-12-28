# 换线尺 ReelPlan

单台贴片机连续试制多款板，哪张工单先做能少换盘？一盘同封装电阻上错位置，哪些板上的哪些位号需要复查？

换线尺面向小批量混产。从嘉立创 EDA 专业版的 BOM 和贴片坐标出发，联合安排工单顺序和供料器槽位，把每次装卸与受影响位号放在同一份可复验的记录中。

## 三分钟复验

安装 Python 3.10 或更新版本。从仓库根目录运行以下命令，无需安装第三方依赖、客户端或模型。Windows 也可将 `python` 换成 `py -3`。

```console
python -m reelplan run examples/four/batch.json --out out/four --oracle --scans examples/four/scans.json
python -m reelplan verify out/four
python -m reelplan run examples/gap.json --out out/gap --oracle
python -m reelplan run examples/idle.json --out out/idle --oracle
python -m reelplan run examples/middle.json --out out/middle --oracle
python -m reelplan run examples/edge.json --out out/edge --oracle
python -m unittest discover -s tests
```

| 案例 | 预期与判断依据 |
| --- | --- |
| four | 13 个应贴位号，排除 1 个。按原序、单起点贪心、多起点贪心、联合排程分别装入 7、6、5、5 次。Q 的错料指向 R1、R2，两盘对调被拦截，漏扫待核，修正后仅 Q 通过。 |
| gap | 工单同为 P → S → R → Q。D 首次装在第 3 槽，把中间槽留给下一步宽盘，总计 5 次。三种基线均为 6 次。 |
| idle | 隔单留盘，按原序和联合排程都是 3 次。 |
| middle / edge | 第 2 槽锁定时不能装双槽盘，预期退出码 3。换成第 1 槽锁定的初态后，装入 1 次。 |

上述手算示例使用人工小样。查看 `out/four/actions.csv` 的逐槽操作，以及 `checks.json` 的复核历史。参见 [输入和盘码复查](docs/input.md) 与 [独立回放、反例及交叉测试](docs/verification.md)。

- [立项目标原文](docs/goals.md) · [立项验收基线](docs/baseline.md) · [数据接口](docs/contract.md)
- 验收同时保留打平、无解、错料和篡改动作的反例。扫码仅检查录入标识，工具不控制设备。
- 核心目标环境为 Python 3.10+ 标准库。实时导出另需嘉立创 EDA 专业版桌面客户端，离线复验不依赖模型。

## 来源与许可

原创代码与示例按 [MIT](LICENSE) 授权。开发使用 Codex 辅助编写代码、测试与说明，采用嘉立创 EDA 官方 [CLI Skill](https://github.com/easyeda/easyeda-cli-skill) 和 [EPRJ3 Skill](https://github.com/easyeda/easyeda-eprj3-skill) 作为工程工具。嘉立创 EDA 客户端另行获取。

#嘉立创EDA AI生态热身赛
