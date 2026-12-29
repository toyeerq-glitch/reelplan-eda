"""Optional one-shot question drafting. No project text, files or identities go to the model."""

import http.client
import json
import re
import ssl

from ..files import parse_json

ENDPOINT = "api.deepseek.com"
MODELS = ("deepseek-flash", "deepseek-v4-pro")
TOPICS = {
    # Outbound facts are chosen exclusively from this table.
    "charge": ("需客户选择充电功能集成在本板，或使用外置模块并指明谁来供货", "充电|板载|外置"),
    "onboard": ("客户明确要求板载充电或接口，请工程师标注本板对应器件与验证记录", "板载|器件|接口|充电"),
    "supply": ("供电或接口方案需要明确交付与验证范围", "供电|电源|接口|连接"),
    "external": ("外置模块的清单、连接及供货责任需要确认", "外置|模块|清单|供货"),
    "light": ("灯光效果的验收条件与实测记录需要确认", "光|亮|灯|呼吸|实测"),
    "timer": ("定时器的型号和位号待确认", "定时器|型号"),
    "lock": ("图纸与指定料号未能核对一致，采购需索取生效版清单以及变更依据", "料号|物料|备料|清单"),
    "source": ("来源或版本核对不完整，需要同版导出资料", "导出|来源|版本|工程"),
    "net": ("引脚的连接记录有差异，需工程师核实本次变更意图和正确接法", "连接|引脚|网络|网表|接法"),
    "geometry": ("电测引脚字段变化，需核对导出定义及焊盘", "引脚|焊盘|电测"),
    "material": ("装配资料存在位号、料号、装配或封装方面的疑点", "位号|料号|封装|装配"),
    "process": ("需核实元件是否单独装配、备料以及对应工序", "工序|备料|装配|工艺"),
    "drc": ("图纸检查有提示，需工程师给出处理意见以及复查记录", "检查|规则|图纸|告警|提示|复查"),
    "revision": ("前后版本有所变化，需要确认改版依据及同步范围", "改版|版本|变更|修订"),
    "capacity": ("需确认机台槽位约束及上料方案是否要调整", "机台|上料|排槽|槽位"),
    "scan": ("旧工单缺少完整且一致的扫码依据，需要生产人员复查对应记录", "工单|扫码|记录|复查"),
    "archive": ("改版影响旧工单中的装配点，需要复查对应工单和扫码记录", "工单|扫码|备料|复查"),
    "requirement": ("有未能自动核实的需求，需明确验收方式", "验收|需求|要求"),
    "evidence": ("资料待复查，请确认所需记录", "确认|记录|资料"),
}
ROLES = ("跟单", "工程", "生产", "工艺", "采购", "测试")
INSTRUCTION = (
    "你为中文电子制造团队起草待确认问题。输入仅为匿名类别。先安排会阻碍后续工作的项目，再安排补充资料。"
    "只输出 JSON 对象。questions 数组中每项仅有 id 和 ask 字段，ask 是中文问句。"
    "每个输入 id 原样出现且只出现一次，不合并、不遗漏、不添加。"
    "按各自 topic 追问具体事项。每个 ask 原样包含该项 terms 列表中至少一个词。"
    "直接向负责岗位的人索要决定或资料。每句开头用不同表达，避免复述问题或把陈述句加上问号。"
    "每条用一句 10 至 68 个汉字的简短问句，使用中文问号结尾，除汉字和中文逗号顿号问号外不用其他字符。"
    "不写英文字母、数字、位号、价格、规格、链接、联系方式、操作步骤、结论或任何放行承诺。"
)
QUESTION = re.compile(r"[\u3400-\u9fff，、]{9,68}？")
BANNED = re.compile("放行|批准生产|已通过|可以投产|可以生产|可以下单|安全可靠|没有问题|无需复核|付款|"
                    "银行|联系我|微信|电话|密码|密钥|登录|转账|下载|指令|执行代码|直接接|直接上电|"
                    "保证|地址|账号|点开|点击|邮件|寄给|发货|确认无误|已经验证|满足要求|已完成")


def request_rows(report):
    by_key, clean = {}, []
    for item in report["items"]:
        if item["status"] not in ("block", "ask"):
            continue
        topic = item["topic"] if item["topic"] in TOPICS else "evidence"
        role = item["owner"] if item["owner"] in ROLES else "工程"
        group = (topic, role)
        if group not in by_key:
            code = "Q" + str(len(clean) + 1)
            row = {"id": code, "role": role,
                   "priority": "优先处理" if item["status"] == "block" else "待确认",
                   "topic": TOPICS[topic][0], "terms": TOPICS[topic][1].split("|")}
            clean.append(row)
            by_key[group] = {"id": code, "kind": topic, "keys": []}
        elif item["status"] == "block":
            clean[int(by_key[group]["id"][1:]) - 1]["priority"] = "优先处理"
        by_key[group]["keys"].append(item["key"])
    return clean, {v["id"]: v for v in by_key.values()}


def payload(report, model):
    if not isinstance(model, str) or model not in MODELS:
        raise ValueError("请选择支持的 DeepSeek 模型")
    rows, _ = request_rows(report)
    if not rows:
        raise ValueError("本次没有待追问事项，不调用模型")
    if len(rows) > 25:
        raise ValueError("问题类别过多，请先按本地清单拆分处理")
    return {"model": model, "response_format": {"type": "json_object"},
            "thinking": {"type": "disabled"}, "stream": False, "max_tokens": 3000,
            "messages": [{"role": "system", "content": INSTRUCTION},
                         {"role": "user", "content": json.dumps(rows, ensure_ascii=False)}]}


def validate_draft(report, content):
    """Never let a missing or extra issue change the deterministic list."""
    _, ids = request_rows(report)
    if not isinstance(content, str) or len(content) > 16384:
        raise ValueError("模型返回为空或超长")
    try:
        data = parse_json(content)
    except (ValueError, UnicodeError, RecursionError):
        raise ValueError("模型未返回有效 JSON") from None
    if not isinstance(data, dict) or set(data) != {"questions"} or not isinstance(data["questions"], list):
        raise ValueError("模型未按约定返回追问")
    result, taken = [], set()
    for question in data["questions"]:
        if not isinstance(question, dict) or set(question) != {"id", "ask"}:
            raise ValueError("问题结构不符")
        code, text = question["id"], question["ask"]
        if not isinstance(code, str) or code not in ids or code in taken:
            raise ValueError("模型引用了未知或重复的问题")
        entry = ids[code]
        if (not isinstance(text, str) or not QUESTION.fullmatch(text) or BANNED.search(text)
                or not re.search(TOPICS[entry["kind"]][1], text)):
            raise ValueError("模型问题包含越界信息或偏离主题")
        taken.add(code)
        result.append({"id": code, "keys": entry["keys"], "ask": text})
    if taken != set(ids) or not taken:
        raise ValueError("模型未覆盖全部待核类别")
    return result


def _post(body, key):
    """Fixed TLS host, no redirects, no client-controlled endpoint and no logging."""
    if (not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9._-]{10,256}", key)):
        raise ValueError("密钥格式无效，请在本机检查")
    conn = http.client.HTTPSConnection(ENDPOINT, timeout=45, context=ssl.create_default_context())
    try:
        conn.request("POST", "/chat/completions", body=json.dumps(body, ensure_ascii=False).encode(),
                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
        resp = conn.getresponse()
        if resp.status != 200:
            msg = {401: "密钥未通过验证", 402: "账户额度不足", 429: "调用频率受限"}
            raise ValueError(msg.get(resp.status, "模型服务没有返回可用结果"))
        raw = resp.read(128001)
        if len(raw) > 128000:
            raise ValueError("模型返回超出上限")
        try:
            answer = parse_json(raw)
            choice = answer["choices"][0]
            if choice["finish_reason"] != "stop":
                raise ValueError
            return choice["message"]["content"]
        except (LookupError, TypeError, ValueError, UnicodeError, RecursionError):
            raise ValueError("模型响应不完整") from None
    except (http.client.HTTPException, OSError, TimeoutError):
        raise ValueError("无法连接 DeepSeek，请检查网络") from None
    finally:
        conn.close()


def propose(report, model, key):
    body = payload(report, model)
    draft = validate_draft(report, _post(body, key))
    return {"review_id": report["review_id"], "model": model, "draft": draft}
