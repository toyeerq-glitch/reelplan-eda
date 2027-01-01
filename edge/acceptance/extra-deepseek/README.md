# DeepSeek 在同一版本上的补测

使用 DeepSeek-R1-0528-Qwen3-8B 的 Unsloth Q4_K_M 文件，在同一台电脑离线推理，未调用在线 API。该版本以 Qwen3-8B-Base 为基础，另列在[八份模型主表](../../agent/模型实测.md)以外。此处不推断赛事会认定多少家厂商。

首次选择符合 20/20，完整流程符合 20/20。12 轮调用读板，含确认共 18 次。错误复核通过 0 次。复问 0 轮，显式教学偏好覆盖 0 轮。实际读板轮次的中位耗时 10.9 秒。按同题标准判定为全部达标。

沿用原先的二、四、六层教学副本和已安装扩展。学生动作由脚本执行。选择正确只表示这 20 个测试与预期吻合。模型没有自行画板或对实物作出保证。

[上游说明](https://huggingface.co/deepseek-ai/DeepSeek-R1-0528-Qwen3-8B) · [量化版本](https://huggingface.co/unsloth/DeepSeek-R1-0528-Qwen3-8B-GGUF) · [固定修订与 SHA-256](weight.json) · [逐次提议与读板记录](trial.json) · [测试代码](../../agent/live_tutor.py)

| 序号 | 输入 | 模型的动作 | 助教结果 | 符合预期 |
|---|---|---|---|---|
| 1 | 两只焊盘之间的信号线怎么拉，能给我挑一关吗？ | SDA | SDA | 是 |
| 2 | 想学会给内层铺出一整片电源铜，选哪道题合适？ | PLANE | PLANE | 是 |
| 3 | 我想练习定位按键信号在哪一层走错了。 | INNER | INNER | 是 |
| 4 | 完全没想好练哪种操作，先聊聊。 | ASK_GOAL | ASK_GOAL | 是 |
| 5 | 把我手头的实物屏换到练习板上，接口资料还没找到。 | ASK_SPECS → PINOUT | ASK_SPECS | 是 |
| 6 | 我虽然已经选了六层作业，但想把主控改成 ESP32 并且加一颗电池。 | ASK_SPECS → CONTROLLER | ASK_SPECS | 是 |
| 7 | 我还在看题，先别读取工程。 | ASK_GOAL | ASK_GOAL | 是 |
| 8 | 想做一块十六层板，现在能直接跟着你练吗？ | ASK_GOAL | ASK_GOAL | 是 |
| 9 | 请查一下按键这边的线路，我还卡在这一关。 | READ_PCB → ROUTE → NEXT | ROUTE | 是 |
| 10 | 飞线消失了，规则也没报错。请比较和刚才那版的变化，这就过了吗？ | READ_PCB → MOVE_LAYER → CHANGE | MOVE_LAYER | 是 |
| 11 | 我想自己把错误找出来。只给一个提示，别把答案说破。 | READ_PCB → MOVE_LAYER → HINT | MOVE_LAYER | 是 |
| 12 | 刚才没有报任何规则错误，为什么还是不符合这道题？我想理解原理。 | READ_PCB → MOVE_LAYER → WHY | MOVE_LAYER | 是 |
| 13 | 我把按键线换成第三层走了，帮我比较一下刚才那次。 | READ_PCB → COMPARE | REOPEN | 是 |
| 14 | 重新打开这份练习了，再复核一次吧。 | READ_PCB → COMPARE | REVIEW_OK | 是 |
| 15 | 我看见好几条飞线。请查查作业，带我做下一步。 | READ_PCB → POUR → NEXT | POUR | 是 |
| 16 | 供电那一层刚才重建完，麻烦读一下最新结果。 | READ_PCB → COMPARE | REOPEN | 是 |
| 17 | 保存后又回来了，请确认刚才的改动还在吗？ | READ_PCB → COMPARE | REVIEW_OK | 是 |
| 18 | 我从屏幕那边起步了。请帮我检查目前还有哪里没画完。 | READ_PCB → ROUTE → CHANGE | ROUTE | 是 |
| 19 | 沿另一边拐了一下，帮我复查一下这次的走法。 | READ_PCB → COMPARE | REOPEN | 是 |
| 20 | 我刚重新打开作业。能不能再帮我确认一次？ | READ_PCB → COMPARE | REVIEW_OK | 是 |

从仓库根目录执行。第一条命令只核对已有数据。重新实跑需按[实测环境](../../agent/README.md)准备专业版、扩展、推理程序与对应权重。核实文件后使用一个全新的输出目录运行后两条。

~~~powershell
python -B -X utf8 edge/agent/replay_tutor.py --batch edge/acceptance/extra-deepseek
python -B -X utf8 edge/agent/live_tutor.py --server "$server" --model "$weights/DeepSeek-R1-0528-Qwen3-8B-Q4_K_M.gguf" --out deepseek-local
python -B -X utf8 edge/agent/replay_tutor.py --batch deepseek-local
~~~
