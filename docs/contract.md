# 机台、需求与动作单的接口

以下均为 UTF-8 JSON。演示用单机，所有工单独立，单个料号绑定一盘，余量足够。工单数量和耗用件数不参与装入计数。槽位从 1 开始，所有位置均记录供料器的最小槽号。料号和盘码必须是非空、前后无空白的字符串，完整区分大小写。

## 核对后的需求 problem.json

```json
{
  "schema": "reelplan.problem.v1",
  "machine": {
    "slots": 3,
    "breaks": [],
    "feeders": {
      "L": {"width": 1, "code": "TR-L"},
      "A": {"width": 1, "code": "TR-A", "starts": [2,3]},
      "C": {"width": 1, "code": "TR-C"}
    },
    "initial": [{"slot": 1, "part": "L", "locked": true}]
  },
  "jobs": [
    {"id":"Q","board":"Sense","revision":"A1","variant":"std","side":"Top","quantity":10,
     "needs":{"L":10,"A":20,"C":10},"placements":[]}
  ]
}
```

- `slots` 为正整数。可选 `breaks` 中的整数 k 表示槽 k 和 k+1 属于不同供料区，多槽料盘不可跨越。可选 `starts` 指定允许放置的起点。仅为合法槽号的非空数组，无重复。实际位置仍需符合总槽数、分区和锁定条件。
- 每种料的 `width` 为连续占用槽数（正整数），`code` 唯一。可选 `initial` 列出预装盘，`locked` 为布尔值，省略时为 false，锁定盘不得移动或卸下。不能出现两盘同料和一盘多槽起点。预装可含闲置盘。
- 每项工单 `id` 唯一，`needs` 为原始料号到耗用总件数（正整数）的非空对象。排程和独立回放仅依赖这两个字段。板面 Top 或 Bottom、板号、版次、装配配置、板数和坐标记录为追溯提供依据，可以在手算例中省略。示例省略坐标详情。
- 多余的料盘可保留至下一单或终局。每步先卸后装，移位要先卸再装。允许不改变状态的步骤，工单恰好各一次。车间初态固定，结束时不清空。

## 动作单 plan.json

```json
{
  "schema":"reelplan.plan.v1",
  "strategy":"joint",
  "status":"optimal",
  "lower_bound":2,
  "steps":[
    {"job":"Q",
     "keep":[{"slot":1,"part":"L"}],
     "unload":[],
     "load":[{"slot":2,"part":"A"},{"slot":3,"part":"C"}],
     "after":[{"slot":1,"part":"L"},{"slot":2,"part":"A"},{"slot":3,"part":"C"}]}
  ],
  "totals":{"loads":2,"unloads":0,"first_loads":2,"changeover_loads":0,"changeovers":0}
}
```

四个数组均以起始槽号排序。`keep` 等于动作前状态移除 `unload` 后的状态，包含闲置的保留盘。原位同盘应保留，避免用同一步内先卸再装虚增动作。`after` 是本步完工时的全部在机料盘。首次装入单列。后续发生任一装卸动作的批次数记为 `changeovers`。一次装入跨几个槽都计一次。

策略有 `input`（原序）、`greedy`（固定起点贪心）、`multistart`（多起点贪心）、`joint`（联合排程）。状态有 `optimal`（已证最优）、`feasible`（可行）、`infeasible`（已证不可行）、`unknown`（未决）。输入错误另行报告。`infeasible` 与 `unknown` 的 steps 为空数组，totals 为 null，提供 reason。回放仅接受可执行的动作单，验证可行性和计数。最优性需另行核对。
