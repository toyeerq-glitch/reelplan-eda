"""Optional local browser check for the public home page. Uses a clean Edge profile."""
from pathlib import Path
from urllib.parse import unquote, urlparse
import json

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs"
URL = (SITE / "index.html").as_uri()
WIDTHS = (1440, 1280, 1081, 1080, 1024, 861, 860, 768, 641, 640, 430, 421, 420, 390, 375, 320)
STAGES = {"before": ("idle", "partial-open"), "wrong-layer": ("fault", "partial-split"),
          "after": ("idle", "ok"), "reopened": ("idle", "ok")}


def need(value, description):
    if not value:
        raise ValueError(description)


def check_stage(page, stage):
    raw = ROOT / "edge/acceptance/hands_on/6" / (stage + ".json")
    row = json.loads(raw.read_text("utf8"))
    for key, value in {
        "wire": row["ratlines"], "drc": row["pcbDrcGroups"], "reason": row["reason"],
        "layers": " + ".join("L" + str(n) for n in row["stack"]["layersUsed"]),
        "pads": f'{row["padsMatched"]}/{row["expectedPads"]}',
    }.items():
        need(page.locator("#" + key).inner_text() == str(value), stage + " " + key)
    need(page.locator("button[aria-pressed=true]").get_attribute("data-stage") == stage, stage)
    first, third = STAGES[stage]
    need(page.locator(".layer-row").evaluate_all("els=>els.map(e=>e.dataset.state)") ==
         [first, "idle", third, "idle", "idle", "idle"], "Layer indicators")
    need(page.locator("#source").get_attribute("href").endswith("/" + raw.name), "Record")
    need(page.locator("#stage-file").inner_text() == raw.name, "Record label")
    path = f"media/edgedesk/{stage}.png"
    need(page.locator("#board").get_attribute("src") ==
         page.locator("#board-full").get_attribute("href") == path, "Canvas")
    page.evaluate("document.getElementById('board').decode()")


def main():
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page(reduced_motion="reduce", locale="zh-CN")
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(URL)
        page.evaluate("async()=>{for(const i of document.images){i.loading='eager';await i.decode()}}")
        need(page.locator('img[src$=".webp"]').count() == 3, "Three renderings")
        for a in page.locator("a[href],img[src],link[href],script[src]").all():
            link = a.get_attribute("href") or a.get_attribute("src")
            loc = urlparse(link)
            if loc.scheme:
                need(loc.scheme == "https" and loc.hostname == "github.com", link)
            elif loc.path:
                path = (SITE / unquote(loc.path)).resolve()
                need(path.is_relative_to(SITE) and path.exists(), link)
            elif loc.fragment:
                need(page.locator("#" + loc.fragment).count() == 1, link)
        for w in WIDTHS:
            page.set_viewport_size({"width": w, "height": 800})
            need(page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
                [...document.querySelectorAll('a,button,dd,dt')].every(e=>{
                  const r=e.getBoundingClientRect();
                  return !r.width || e.matches('.skip-link') ||
                    (r.left>=-0.5 && r.right<=innerWidth+0.5 && e.scrollWidth<=e.clientWidth+1);
                })"""), f"Control overflow at {w}")
            if w in (1440, 1024, 768, 390, 320):
                for stage in [*STAGES, "wrong-layer"]:
                    page.locator(f'button[data-stage="{stage}"]').click()
                    check_stage(page, stage)
        for key, expected in [("Home", "before"), ("ArrowLeft", "reopened"),
                              ("ArrowRight", "before"), ("End", "reopened")]:
            page.keyboard.press(key)
            check_stage(page, expected)
        page.close()
        static = browser.new_page(java_script_enabled=False)
        static.goto(URL)
        need(static.locator(".switcher").is_hidden() and static.locator("#layers").inner_text()
             == "L1 + L3" and static.locator("#board-full").is_visible(), "Static evidence")
        browser.close()
    need(not errors, str(errors))
    print("首页通过 16 种宽度、4 阶段真实记录与剖面、键盘切换和无脚本检查")


if __name__ == "__main__":
    main()
