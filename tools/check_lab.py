"""Compare real browser calculations for the public RP-I mini lab with the Python engines."""

import argparse
from copy import deepcopy
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from lab_input import ROOT, DEST, source, data
from reelplan.desk.review import review
from reelplan.files import load_json
from reelplan.scan import inspect_scans


def require(ok, message):
    if not ok:
        raise ValueError(message)


def scan_status():
    bundle = load_json(ROOT / "examples/desk/order.json")
    checks = [c for c in bundle["scans"]["checks"] if c["job"] == "I"]
    gap = deepcopy(checks[-1])
    gap["id"] = "none"
    gap["readings"] = [r for r in gap["readings"] if r["slot"] != 3]
    found = {}
    for check in checks + [gap]:
        result = inspect_scans(bundle["problem"], bundle["plan"],
                               dict(schema=bundle["scans"]["schema"], checks=[check]))
        found[check["id"]] = result["history"][0]["status"]
    return found


def compare(page):
    expected = scan_status()
    matrix = list(product([0, 1], [1, 3, 10, 17, 58, 999, 1000000], [3, 4, 5, 6], expected))
    rows = page.evaluate("args => args.map(item => tryReel(reelSample, ...item))", matrix)
    require(len(rows) == len(matrix), "浏览器漏算")
    controls = {}
    for (version, quantity, slots, check_id), row in zip(matrix, rows):
        code = "change" if version else "indicator"
        key = (code, quantity, slots)
        if key not in controls:
            controls[key] = review({"sample": code, "options": {"quantity": quantity, "slots": slots}})
        reference = controls[key]
        trial = reference["trial"]
        old = (trial["previous"] or trial["current"])["demand"]
        new = trial["current"]["demand"]
        case = str((key, check_id))
        require(row["scan"] == expected[check_id], case + " 扫码状态不同")
        require(row["quantity"] == quantity and row["capacity"] == slots and
                row["revision"] == reference["meta"]["revision"], case + " 选择条件不同")
        require(row["kinds"] == len(new) and row["deficit"] == max(0, len(new) - slots)
                and (row["deficit"] > 0) == (trial["current"]["status"] == "infeasible"),
                case + " 槽位计算不同")
        require({r["part"]: r["now"] for r in row["demand"] if r["now"]} == new
                and {r["part"]: r["before"] for r in row["demand"] if r["before"]} == old,
                case + " 用量不同")
        require({r["part"] for r in row["missing"]} == new.keys() - old.keys(),
                case + " 缺料不同")
        if trial["previous_plan"] is not None:
            require(bool(row["missing"]) == (trial["previous_plan"]["code"] == "missing_part"),
                    case + " 试算回放不同")
        require(row["changed"] == ([c["ref"] for c in reference["delta"]["changes"]] if version else []),
                case + " 改料位号不同")
        require([p["ref"] for p in row["target"]] == ["R1", "R2"], "旧盘位号不全")
        for p in row["target"]:
            original = reference["rows"][p["ref"]]
            require(original["part"] == p["now"]["part"] and
                    original["x_mm"] == p["x"] and original["y_mm"] == p["y"] and
                    original["bom_lines"] == [p["now"]["line"]] and original["pnp_lines"] == [p["line"]],
                    case + " 原表行号或位置不同")
    print(f"{len(rows)} 组浏览器试算与核对台、排程和扫码结果一致。")


def exercise(page, temp):
    for size in (1440, 1024, 768, 390, 360, 320):
        page.set_viewport_size({"width": size, "height": 850})
        for version, slots, scan, state in (
            ("v1", "5", "I-02", "block"), ("v0", "3", "I-02", "block"),
            ("v0", "5", "I-02", ""), ("v0", "5", "none", "ask"),
            ("v1", "4", "none", "block"), ("v0", "4", "I-01", "block"),
        ):
            page.locator("#" + version).click()
            page.locator("#slots").select_option(slots)
            page.locator("#reading").select_option(scan)
            summary = page.locator("#mobile")
            require((summary.get_attribute("class") or "") == state, "移动摘要应取最严重的结论")
            require("第 3 槽" in summary.text_content(), "移动摘要未说明扫码范围")
        page.locator("#v0").click()
        page.locator("#reading").select_option("I-01")
        page.locator("#boards").fill("1000000")
        page.locator("#slots").select_option("4")
        status = page.locator("#decisions").inner_text()
        require("料号不符" in status and "旧单列出本版全部料号" in status, "旧扫码与用料应分别显示")
        page.locator("#v1").click()
        page.locator("#reading").select_option("none")
        page.locator("#slots").select_option("5")
        status = page.locator("#decisions").inner_text()
        require(all(s in status for s in ["待复扫", "旧单缺料", "容量足够"]), "漏扫或改料漏报")
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth"), str(size) + " 页面溢出")
        require(page.locator(".scroll").evaluate("e=>e.scrollWidth<=e.clientWidth+1"), str(size) + " 用量表溢出")
        for invalid in ("0", "1.2", "1000001", ""):
            page.locator("#boards").fill(invalid)
            require(not page.locator("#result").is_visible() and page.locator("#problem").is_visible(),
                    "无效板数应隐藏旧结果和下载按钮")
        page.locator("#reset").click()
    page.locator("#boards").fill("17")
    with page.expect_download() as download:
        page.locator("#save").click()
    location = temp / "result.json"
    download.value.save_as(location)
    payload = load_json(location)
    require(payload["source"] == data()["source"] and payload["trial"]["deficit"] == 1
            and payload["trial"]["missing"][0]["now"] == 17, "导出不等于操作结果")
    print("六种宽度、边界板数、切换、复位和下载均通过。")


def main():
    from playwright.sync_api import sync_playwright
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--browser", help="Chromium executable")
    browser_path = args.parse_args().browser
    require(DEST.read_bytes() == source().encode(), "网页输入与工程原表不符")
    errors = []
    with TemporaryDirectory() as temp, sync_playwright() as drivers:
        browser = drivers.chromium.launch(executable_path=browser_path)
        try:
            page = browser.new_page(locale="zh-CN")
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on("request", lambda r: errors.append("unexpected URL") if not
                    r.url.startswith(("file:", "blob:", "data:")) else None)
            page.set_default_timeout(5000)
            page.goto((DEST.parent / "try.html").as_uri())
            page.locator("#result").wait_for()
            compare(page)
            exercise(page, Path(temp))
            require(not errors, str(errors))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
