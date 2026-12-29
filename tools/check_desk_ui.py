"""Optional Playwright check. Only a new browser context and a temporary loopback port are used."""

import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reelplan.desk.app import make_server, render_kit
from reelplan.files import fingerprint
from reelplan.desk.review import review, verify_record
from reelplan.desk.localdraft import configured


def exercise(page, folder, url, local):
    def click(selector):
        page.locator(selector).first.click()

    def visible(selector):
        page.locator(selector).first.wait_for(state="visible")

    def check_text(selector, value):
        page.locator(selector).filter(has_text=value).first.wait_for(state="visible")

    def download(selector, dest):
        with page.expect_download() as task:
            click(selector)
        target = folder / dest
        task.value.save_as(target)
        return target

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "水平溢出"

    def choose(code):
        click('[data-act="cases"]')
        click(f'[data-act="case"][data-value="{code}"]')
        page.locator("#modal").wait_for(state="hidden")
        check_text("h1", review({"sample": code})["title"])

    page.goto(url)
    check_text("#issues", "充电的交付范围")
    fits()
    click('[data-act="pin"][data-ref="U1"]')
    check_text(".focuspart .id", "U1")
    click('[data-act="part"]')
    check_text("#modal-title", "U1")
    page.keyboard.press("Escape")
    click('[data-act="fit"]')
    click('#modal [data-value="pcb"]')
    visible("#modal .canvas img")
    click('#modal [data-value="sch"]')
    click('#modal [data-value="plot"]')
    click('#modal [data-act="close"]')
    click('[data-value="onboard"]')
    check_text("#issues .block strong", "缺少板载依据")
    click('[data-value="external"]')
    check_text("#issues", "交付物待补齐")
    click('.demand [data-act="options"]')
    page.locator("#ev").fill("客户提供模块，清单待签收")
    page.locator("#separate").fill("J1=另列手焊")
    click('#optionsForm [type="submit"]')
    check_text("#issues", "资料待复核")
    page.locator("#needle").fill("C124375")
    assert page.locator("#tablearea tbody tr").count() == 1
    click("#tablearea .jump")
    check_text("#modal-title", "J1")
    page.keyboard.press("Escape")

    choose("change")
    click('[data-tab="diff"]')
    check_text("#view", "missing_part")
    check_text("#view", "槽位不足")
    # The same controls also appear inside a modal, above an existing form.
    click('.cardfoot [data-act="options"]')
    form = page.locator("#optionsForm")
    assert page.locator("#oldSeparate").is_hidden()
    assert page.evaluate("new Set([...document.querySelectorAll('[id]')].map(x=>x.id)).size === "
                         "document.querySelectorAll('[id]').length"), "non-unique ids"
    form.locator("#baselineMode").select_option("distinct")
    form.locator("#oldSeparate").fill("J1=基准版另列手焊")
    form.get_by_label("可用槽位").fill("7")
    form.get_by_label("生产板数").fill("23")
    form.get_by_label("试算板面").select_option("Bottom")
    click('#optionsForm [type="submit"]')
    page.locator("#modal").wait_for(state="hidden")
    inline = page.locator("#trialForm")
    assert inline.get_by_label("可用槽位").input_value() == "7", "stale modal slot count"
    assert inline.get_by_label("生产板数").input_value() == "23", "stale modal quantity"
    assert inline.get_by_label("试算板面").input_value() == "Bottom", "stale modal side"
    click('[data-tab="pass"]')
    other = download('[data-act="json"]', "changed-parameters.json")
    verify_record({"sample": "change", "options": {"slots": 7, "quantity": 23, "side": "Bottom",
                                                   "previous_separate": {"J1": "基准版另列手焊"}}},
                  json.loads(other.read_text("utf8")))
    click('[data-tab="diff"]')
    click('.cardfoot [data-act="options"]')
    assert form.locator("#oldSeparate").input_value() == "J1=基准版另列手焊"
    form.locator("#baselineMode").select_option("shared")
    click('#optionsForm [type="submit"]')
    page.locator("#modal").wait_for(state="hidden")
    inline.get_by_label("试算板面").select_option("Top")
    inline.get_by_label("生产板数").fill("10")
    inline.get_by_label("可用槽位").fill("5")
    click('[data-act="trial"]')
    page.locator(".tile .seen").nth(1).wait_for()
    check_text("#view", "missing_part")
    click('[data-tab="pass"]')
    file = download('[data-act="json"]', "check.json")
    verify_record({"sample": "change", "options": {"slots": 5}}, json.loads(file.read_text("utf8")))
    file = download('[data-act="txt"]', "handoff.txt")
    assert "RP-R0603-1K-ALT" in file.read_text("utf8")
    exported = download('[data-act="html"]', "single.html")

    choose("mismatch")
    check_text("#notice", "模拟故障")
    check_text("#issues", "中网络拆分")
    choose("sensor")
    choose("indicator")

    # Separate raw JSON strings preserve the duplicate-key check in the server.
    click('[data-act="import"]')
    cases = ROOT / "examples/desk"
    page.locator("#fileCurrent").set_input_files(cases / "indicator-a2.json")
    page.locator("#filePrev").set_input_files(cases / "indicator.json")
    page.locator("#need").fill("R1=RP-R0603-1K")
    click("#importForm details summary")
    package = json.loads((cases / "order.json").read_text("utf8"))
    # Simulated bound scan for the upload path. The embedded demo stays unbound.
    package["scans"].update(problem_sha256=fingerprint(package["problem"]),
                            plan_sha256=fingerprint(package["plan"]))
    for key, obj in package.items():
        location = folder / (key + ".json")
        location.write_text(json.dumps(obj), encoding="utf8")
        page.locator("#file" + key.capitalize()).set_input_files(location)
    page.locator("#importSeparate").fill("J1=手工焊接")
    click('#importForm [type="submit"]')
    check_text("h1", "RP-I")
    check_text("#issues", "R1")
    click('[data-tab="diff"]')
    check_text("#view", "原始料号")
    check_text("#orderTrace", "I-01")
    check_text("#orderTrace", "I-02")
    check_text("#orderTrace", "R2")
    click('[data-act="import"]')
    click('[data-value="tables"]')
    doc = json.loads((cases / "sensor.json").read_text("utf8"))
    page.locator("#board").fill("SENSOR-TEST")
    page.locator("#rev").fill("R8")
    for name, key, enc in (("fileBom", "bom", "utf-16"), ("filePnp", "pnp", "utf-8-sig")):
        path = folder / (key + ".tsv")
        path.write_bytes(doc[key].encode(enc))
        page.locator("#" + name).set_input_files(path)
    page.locator("#need").fill("C1=RP-C0603-100N")
    click('#importForm [type="submit"]')
    check_text("h1", "SENSOR-TEST")
    check_text("#notice", "手动导入")
    print("PASS  5 cases, component lookup, rules, old plan, JSON import, BOM/PnP import, exports")

    choose("airlight")
    click("#model")
    visible("#agree")
    assert page.locator("#runAI").is_disabled()
    if local:
        assert page.locator("#modelPick").input_value() == "local-gguf"
        page.locator("#agree").check()
        click("#runAI")
        page.locator("#aiCard .question").first.wait_for(timeout=292000)
        draft = download('[data-act="draft"]', "draft.json")
        assert len(json.loads(draft.read_text("utf8"))["draft"]) == 4
        print("PASS  4 live offline model drafts")
        click("#model")
        page.locator("#modelPick").select_option("deepseek-flash")
    visible("#apiKey")
    assert "C124375" not in page.locator("#modelBody").inner_text()
    page.locator("#apiKey").fill("artificial-test-value")
    page.keyboard.press("Escape")
    click("#model")
    assert page.locator("#apiKey").input_value() == ""
    page.keyboard.press("Escape")

    page.goto(exported.as_uri())
    check_text("#env", "离线记录")
    file = download('[data-act="json"]', "offline-check.json")
    verify_record({"sample": "change", "options": {"slots": 5}}, json.loads(file.read_text("utf8")))
    click('[data-tab="diff"]')
    check_text("#view", "missing_part")
    assert page.locator(".tile .seen").count() == 2
    assert not page.locator("#model").is_visible()
    kit = folder / "kit.html"
    kit.write_text(render_kit(), encoding="utf8")
    page.goto(kit.as_uri())
    check_text("#issues", "充电的交付范围")
    for w in [1440, 1024, 768, 390, 360]:
        page.set_viewport_size({"width": w, "height": 850})
        fits()
        for tab in ("diff", "pass", "home"):
            click(f'[data-tab="{tab}"]')
            fits()
    click('[data-tab="diff"]')
    click('[data-act="tryChange"]')
    check_text("#view", "missing_part")
    fits()
    click('[data-act="cases"]')
    click("#modal .select-card:last-child")
    check_text("#notice", "模拟故障")
    fits()
    print("PASS  model preview, no cloud request, static report and offline kit, 5 widths")


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", help="optional Chromium executable")
    parser.add_argument("--llama-completion", type=Path)
    parser.add_argument("--gguf", type=Path)
    args = parser.parse_args()
    runtime = configured(args.llama_completion, args.gguf)
    with TemporaryDirectory() as tmp, make_server(0, runtime) as server, sync_playwright() as driver:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = driver.chromium.launch(executable_path=args.browser)
        errors = []
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 960}, locale="zh-CN")
            page.set_default_timeout(7000)
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: errors.append("unexpected URL") if not
                    r.url.startswith((url, "file:", "blob:", "data:")) else None)
            exercise(page, Path(tmp), url, bool(runtime))
            assert not errors, errors
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    main()
