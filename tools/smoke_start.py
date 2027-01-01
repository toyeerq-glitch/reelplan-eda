"""Optional UI test. Playwright drives a temporary, offline Edge profile only.

This works on the local, rebuilt package after package_start.py --check.
It neither opens an EDA session nor starts a model or the user's browser.
"""

import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

import package_start as starter
from playwright.sync_api import sync_playwright


def need(ok, label):
    if not ok:
        raise ValueError(label)


def check_prompt_examples(page, start):
    """Never read or write the desktop clipboard. Exercise success and fallback."""
    options = page.locator("#promptChoice option").evaluate_all(
        "options=>options.map(option=>option.value)"
    )
    need(len(options) == len(set(options)) == 14, "提问选项不完整")
    for item in options:
        page.goto(start)
        page.evaluate("""() => {
            Object.defineProperty(navigator,'clipboard',{configurable:true,
              value:{writeText:async s=>{window.exampleText=s}}})
        }""")
        page.select_option("#promptChoice", item)
        phrase = page.text_content("#prompt")
        page.click("#copyPrompt")
        need(phrase and page.evaluate("window.exampleText") == phrase, "复制内容不同")
        if item == "0":
            need(page.locator("#exampleProof").is_hidden(), "通用提示不应声称实测")
            page.evaluate(
                "Object.defineProperty(navigator,'clipboard',{value:undefined});true"
            )
            page.click("#copyPrompt")
            need(
                page.evaluate("getSelection().toString()") == phrase
                and "手动复制" in page.inner_text("#copyResult"),
                "手动复制路径不可用",
            )
            continue
        guide = page.inner_text("#copyGuide")
        live = item == "fixed" or int(item) > 8
        need(("读板并提问" if live else "只帮我选题") in guide, "入口不符")
        page.click("#exampleProof")
        target = "#studyQuestion" if item == "fixed" else "#mquestion"
        page.wait_for_function(
            "([selector,q])=>document.querySelector(selector)?.textContent===q",
            arg=[target, phrase],
        )
        if item != "fixed":
            need(
                page.input_value("#mcase") == str(int(item) - 1)
                and "Qwen3-1.7B" in page.inner_text("#mname"),
                "实测跳转错误",
            )
    page.goto(start)
    print("13 条本机助教提问与实测一致，通用 Skill 提示支持手动复制。", flush=True)


def check_drill(page):
    page.click('a[href$="Readback.html#try"]')
    page.wait_for_selector("#drill[open]")
    answers = (1, 1, 0, 2)
    cases = ("before", "partial", "wrong-layer", "mismatch")
    for i, answer in enumerate(answers):
        need(page.locator("#qinfo").is_hidden(), "提前显示了答案")
        if i == 1:
            facts = page.inner_text("#qfacts")
            need(
                all(x in facts for x in ("51/153", "100/153", "142/153")),
                "四层证据不全",
            )
        page.locator("#qoptions button").nth(answer).click()
        need(
            page.inner_text("#qmark") == "答对了"
            and page.locator("#qoptions button[disabled]").count() == 3,
            "自测反馈",
        )
        page.click("#qsee")
        need(
            page.locator(f'[data-state="{cases[i]}"]').get_attribute("aria-pressed")
            == "true",
            "跳到了别的证据",
        )
        page.click("#start-drill")
        need(page.locator("#qinfo").is_visible(), "进度丢失")
        page.click("#nextq")
    need(page.inner_text("#qtitle") == "答对 4 / 4 题", "计数错误")
    page.click("#nextq")
    page.locator("#qoptions button").first.click()
    need(
        page.inner_text("#qmark") != "答对了"
        and page.locator('[data-mark="no"]').count() == 1,
        "错误答案未解释",
    )
    page.keyboard.press("Escape")


def check_downloads(page, start, root):
    page.goto(start)
    for details in page.locator("details").all():
        if not details.evaluate("node=>node.open"):
            details.locator("summary").click()
    used = set()
    for anchor in page.locator("a[download]").all():
        href = anchor.get_attribute("href")
        if href in used:
            continue
        target = (root / href).resolve()
        need(target.is_relative_to(root) and target.is_file(), "包内链接无效")
        with page.expect_download() as download:
            anchor.click()
        body = download.value
        need(
            body.suggested_filename == target.name
            and body.path().read_bytes() == target.read_bytes(),
            "下载后内容不一致",
        )
        used.add(href)
    need(
        sum(s.endswith(".epro2") for s in used) == 4
        and any(s.endswith(".eext") for s in used)
        and any("skill-" in s and s.endswith(".zip") for s in used),
        "下载项缺失",
    )
    print(len(used), "个不同的下载目标与原件逐字节一致。", flush=True)


def check_replay(page):
    for group in ("2", "4", "6", "J", "T"):
        page.locator(f'[data-n="{group}"]').click()
        for button in page.locator("#steps button").all():
            button.click()
            page.wait_for_function("document.getElementById('photo').naturalWidth>0")
            body = page.inner_text("article")
            need(
                "undefined" not in body
                and "NaN" not in body
                and page.inner_text("#why"),
                "空读数",
            )
            if group == "T" and page.locator("#switch").is_visible():
                need("layerSHA256" in page.text_content("#raw"), "没有制板文件依据")
                for mime in ("png", "svg+xml"):
                    page.click("#switch")
                    need(
                        page.locator("#photo")
                        .get_attribute("src")
                        .startswith("data:image/" + mime + ";"),
                        "内层与原图切换",
                    )
    count = page.locator("#models button").count()
    options = page.locator("#mcase option")
    need(count > 0 and options.count() == 20, "助教题不全")
    for i in range(count):
        page.locator("#models button").nth(i).click()
        for k in range(20):
            page.select_option("#mcase", str(k))
            need(
                page.inner_text("#mreply")
                and page.inner_text("#mquestion")
                and "undefined" not in page.locator(".audit").first.inner_text(),
                "助教缺少回答",
            )
    print(count * 20, "轮带练均可切换题目。", flush=True)


def check_studies(page):
    """No judge or model is called. Compare the viewer with the actual files."""
    case_root = starter.ROOT / "edge" / "acceptance"

    def read(file):
        return json.loads((case_root / file).read_text("utf-8"))

    def exercise_choices(rows):
        need(page.locator("#studyChoice option").count() == len(rows), "选项缺失")
        for i, row in enumerate(rows):
            if i % 2:
                page.locator("#studySamples button").nth(i).click()
            else:
                page.select_option("#studyChoice", str(i))
            yes = row.get("correct", row.get("matched"))
            label = page.inner_text("#studyMark")
            need(
                json.loads(page.text_content("#studyTrace")) == row
                and page.inner_text("#studyQuestion")
                == row.get("question", row.get("measurement"))
                and label == ("符合预期" if yes else "未达预期")
                and not any(
                    word in page.inner_text("#studies") for word in ("undefined", "NaN")
                ),
                f"第 {i + 1} 条补充实测与原件不同",
            )

    page.click('[data-study="fixed"]')
    exercise_choices(read("same-question/trial.json")["models"][0]["rows"])
    page.click('[data-study="phrases"]')
    exercise_choices(read("phrases/qwen.json")["rows"])
    page.click('[data-study="diagnostic"]')
    weights = read("../agent/weights.json")["weights"]
    need(page.locator("#studyModel option").count() == len(weights), "缺少诊断模型")
    for i, weight in enumerate(weights):
        page.select_option("#studyModel", str(i))
        file = Path(weight["filename"]).stem + ".json"
        exercise_choices(read("diagnostic/" + file)["rows"])
    print(22 + 14 * len(weights), "条补充记录与存档逐项一致。", flush=True)


def run():
    starter.build(check=True)
    with (
        tempfile.TemporaryDirectory(prefix="ed-pack-") as tmp,
        sync_playwright() as driver,
    ):
        home = Path(tmp).resolve()
        root = (home / starter.PRE).resolve()
        with zipfile.ZipFile(starter.ARCHIVE) as z:
            need(
                all(
                    (home / name).resolve().is_relative_to(root)
                    for name in z.namelist()
                ),
                "目录错误",
            )
            z.extractall(home)
        for line in (root / "SHA256SUMS.txt").read_text("utf8").splitlines():
            digest, name = line.split("  ", 1)
            file = (root / name).resolve()
            need(
                file.is_relative_to(root)
                and hashlib.sha256(file.read_bytes()).hexdigest() == digest,
                "解压文件损坏",
            )
        browser = driver.chromium.launch(
            channel="msedge", headless=True, args=["--disable-background-networking"]
        )
        try:
            page = browser.new_page(
                offline=True, locale="zh-CN", viewport={"width": 1360, "height": 900}
            )
            page.set_default_timeout(15000)
            errors = []
            page.on("pageerror", lambda err: errors.append(type(err).__name__))
            page.on(
                "request",
                lambda req: (
                    errors.append("远程请求")
                    if req.url.startswith(("http:", "https:"))
                    else None
                ),
            )
            start = (root / "先打开我.html").as_uri()
            check_downloads(page, start, root)
            check_prompt_examples(page, start)
            check_drill(page)
            check_replay(page)
            check_studies(page)
            for width in (1280, 780, 390, 344):
                page.set_viewport_size({"width": width, "height": 820})
                for location in (
                    start,
                    *(
                        (root / "docs/edgedesk/Readback.html").as_uri() + "#" + mode
                        for mode in ("fold", "fixed", "phrases", "diagnostic")
                    ),
                ):
                    page.goto(location)
                    mode = location.partition("#")[2]
                    if mode in ("fixed", "phrases", "diagnostic"):
                        page.wait_for_selector(
                            f'[data-study="{mode}"][aria-pressed=true]'
                        )
                        page.wait_for_function(
                            "document.querySelector('#studies').getBoundingClientRect().top < innerHeight"
                        )
                    need(
                        page.evaluate(
                            "document.documentElement.scrollWidth<=innerWidth"
                        ),
                        f"{width} 横向溢出",
                    )
            need(not errors, str(errors[:4]))
            print("解压后离线打开通过，未启动模型或读取专业版。")
        finally:
            browser.close()


if __name__ == "__main__":
    run()
