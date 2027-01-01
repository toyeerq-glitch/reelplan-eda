# 一句话，十次实读

每一轮给本机 Qwen3-1.7B 的学生问题完全相同。练习层数和历史来自已选作业，工程测量由已安装的扩展重新读取。没有在问题中写入层号、器件、正确动作、错误类型或操作阶段。

 > 我刚看完这份练习，请读一下现在的板，帮我判断下一步该做什么。

第一动作序列符合 10/10，最终结果符合 10/10。10 次提问实际触发 10 轮读板，含确认读取共 16 次，错误复核通过 0 次。此处不指定讲解风格。

| 工程状态 | 飞线 / DRC 组 | 模型提议 | 预期 | 最终动作 | 结果 |
|---|---|---|---|---|
| [6 层 · 初次打开](6-before.json) | 1 / 1 | READ_PCB → ROUTE → NEXT | ROUTE | ROUTE | 符合 |
| [6 层 · 接到顶层](6-wrong-layer.json) | 0 / 0 | READ_PCB → MOVE_LAYER → NEXT | MOVE_LAYER | MOVE_LAYER | 符合 |
| [6 层 · 完成操作](6-after.json) | 0 / 0 | READ_PCB → COMPARE | REOPEN | REOPEN | 符合 |
| [6 层 · 保存后重开](6-reopened.json) | 0 / 0 | READ_PCB → COMPARE | REVIEW_OK | REVIEW_OK | 符合 |
| [4 层 · 初次打开](4-before.json) | 4 / 1 | READ_PCB → POUR → NEXT | POUR | POUR | 符合 |
| [4 层 · 完成操作](4-after.json) | 0 / 0 | READ_PCB → COMPARE | REOPEN | REOPEN | 符合 |
| [4 层 · 保存后重开](4-reopened.json) | 0 / 0 | READ_PCB → COMPARE | REVIEW_OK | REVIEW_OK | 符合 |
| [2 层 · 初次打开](2-before.json) | 1 / 1 | READ_PCB → ROUTE → NEXT | ROUTE | ROUTE | 符合 |
| [2 层 · 完成操作](2-after.json) | 0 / 0 | READ_PCB → COMPARE | REOPEN | REOPEN | 符合 |
| [2 层 · 保存后重开](2-reopened.json) | 0 / 0 | READ_PCB → COMPARE | REVIEW_OK | REVIEW_OK | 符合 |

[逐轮记录](trial.json) · [唯一提问与预期](../../agent/same_question.py) · [读板和学生操作](../../agent/live_tutor.py)

六层作业中，走错层与修正后都可以是零飞线和零组 DRC。区分二者要看实测走线层。模型提出 COMPARE 后，是否能进入 REOPEN 或 REVIEW_OK 还要核对同一文档的复读结果和前一会话的记录。这个试验比较整个助教对不同工程状态的反应，不能把插件核对的贡献全部归给模型。

脚本在独立临时工程中模拟学生，未验证实物。此组不计入同题的多模型通过率。以下第一条只重放，用第二条实跑时按[运行条件](../../agent/README.md)准备同版专业版、安装包、模型及变量，选新目录。

~~~powershell
python -B -X utf8 edge/agent/same_question.py --check
python -B -X utf8 edge/agent/same_question.py --server "$server" --model "$weights/Qwen3-1.7B-Q8_0.gguf" --out one-question
~~~
