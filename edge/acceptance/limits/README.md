# 实训误改和正常重建

[查看画布和读数](../../../docs/edgedesk/Readback.html#fold) · [修改脚本](../challenge.js) · [复验程序与断言](../challenge.py) · [七组原始内层文件与复算图](../sections/README.md) · [两个曾经放行的反例](../before_guard)

全部样本以新建练习板为起点。一次只在临时作业上做一项测试，脚本扮演学生。每行 JSON 都保存目标、EDA 返回的观察值、输入及输出摘要。查看同名 PNG 可以检查当时的画布。请优先核对实际图层、接入点、规则与返回理由，顶视图可能看不到内层细节。

| 题目和独立操作 | 想确认的区别 | 预期代码与读数 |
|---|---|---|
| [六层，保留多余线尾](spur.json) | 1 段无用途支线 | PATH_HOLD，路径为 branch |
| [六层，折回原路](fold.json) | 两条 14 mil 的平行段中心距仅 1 mil | PATH_HOLD，路径为 overlap |
| [二层，改用 8 mil](thin.json) | 练习下限 10 mil，实际规则仍允许通过 | WIDTH_HOLD，0 组 DRC |
| [二层，降低规则下限](profile.json) | 在临时文件里把最小线宽从 5 改至 4 mil，实际仍画 14 mil | PROFILE_HOLD，规则摘要不符 |
| [四层，做成细条](narrow.json) | 5 个电源孔都接通，孔间铜面不足 | POUR_HOLD，51/153 |
| [四层，漏掉 R2.2](partial.json) | 只能定位到 4 个接入点 | POUR_HOLD，1 条飞线 |
| [四层，同时误裁地铜](crop.json) | 13 个地孔和 L3 的 5 个电源孔全接通，原有 L2 变化 | POUR_HOLD，明确点名 L2 GND |
| [二层失去地铜](removed2.json) · [六层失去地铜](removed.json) | 练习文件少了 L2 的一对边框及填充，六层板仍有另一地层 | 两次均应给出 POUR_HOLD，并指出 L2 GND |
| [四层，缩框不重建](stale.json) · [四层，扩框不重建](expanded.json) | 专业版会令填充失效。检查实测返回，不凭边框推断有铜 | 两次均应给出 POUR_HOLD，并要求重建 |
| [四层，正确补铜](clean.json) | 确认正常方案可通过 | TASK_CHECKED，5 孔，142/153 |
| [四层，重建地铜](refresh.json) · [六层，重建所有原有铜面](refresh6.json) | 相同边框与规则重建，保持原有几何 | 两次均应给出 TASK_CHECKED |

## 在本机另做一次

安装嘉立创 EDA 专业版并启动，确认命令行程序可用。以仓库为当前目录，先按 [安装说明](../package.md) 构建并启用相同版本。指定新的输出目录。

```powershell
python -B -X utf8 edge/acceptance/challenge.py --installed --case fold --out check-fold
python -B -X utf8 edge/acceptance/challenge.py --installed --out check-all
```

拿掉 `--installed` 会把编译后的入口载入独立测试环境，不能据此声称已完成安装验证。`challenge.py` 会核对临时副本及原始输入的摘要。`removed` 两题在打开前同时从临时文件移除边框与对应填充，以免删除后遗留无主对象。`profile` 只更改副本的设计规则，其他步骤使用专业版 API。

## 看懂适用范围

- 热焊盘按辐条能否到达填充主体、或焊盘附近的直接实铜接入判断。采样矩形为题目指定的焊盘中心范围。17 × 9 网格和 60% 阈值只用于本练习。网格比例不表示铜面积、承载电流、回流好坏或压降。
- 边框一致性另核实铜轮廓的顶点与弦中点，并筛查包围盒单边退缩超过 75 mil 的情形。它用于提示需要重建或人工检查，不能识别全部未重建状态。实测的改框案例由专业版清掉原填充，另录的[几何单测](../../../extension/tests/plane.test.mjs)才使用保留旧铜的输入。
- 走线按三焊盘简单路径检查。额外检查线宽范围内的折返，给直线分段和正常转角留出余量。工程师可对照[路径实现](../../../extension/src/tasks.js)和[转角测试](../../../extension/tests/work.test.mjs)。不求解任意 PCB 的布线拓扑。
- 对原有覆铜和原始规则做模板比对。换用其他专业版版本、板层、叠层、负片、网格、过孔或轮廓表达后可能要求人工复核。未对实物、SI/PI、EMI、板厂工艺或生产条件签核。
