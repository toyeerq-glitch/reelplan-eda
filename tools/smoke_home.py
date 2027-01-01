"""Optional local browser check for the public home page. Uses a clean Edge profile."""
from pathlib import Path
from urllib.parse import unquote, urlparse
import json

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs"
URL = (SITE / "index.html").as_uri()
LAB = (SITE / "lab.html").as_uri()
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


def check_project(page):
    """Open the downloadable project in Gull, then change only J2.3 in memory."""
    project = SITE / page.locator('a[download][href$=".epro2"]').get_attribute("href")
    page.locator(".hero-actions .btn-primary").click()
    page.get_by_role("button", name="彩屏工程", exact=True).click()
    with page.expect_file_chooser() as chooser:
        page.locator("#spi-read").click()
    chooser.value.set_files(project)
    page.wait_for_function('document.querySelector("#spi-status").textContent.includes("58/58")')
    need(page.locator('.pin-list [data-mismatch="false"]').count() == 8, "Eight matching pins")

    board = ROOT / "edge/gull/board/ED-02/pcb/GULL-ED-02.epcb2"
    rows = board.read_text(encoding="utf8").splitlines(keepends=True)
    edits = 0
    for i, row in enumerate(rows):
        if '"padNet":"SCLK"' not in row:
            continue
        header = json.loads(row.split("||", 1)[0])
        if header["type"] == "PAD_NET" and json.loads(header["id"])[2] == "3":
            rows[i] = row.replace('"padNet":"SCLK"', '"padNet":"MOSI"')
            edits += 1
    need(edits == 1, "Change only the connector clock in the test copy")
    page.locator("#spi-file").set_input_files({
        "name": "reversed-clock.epcb2", "mimeType": "application/octet-stream",
        "buffer": "".join(rows).encode("utf8"),
    })
    page.wait_for_function('document.querySelector("#spi-status").textContent.includes("57/58")')
    need(page.locator(".pin-list > div").nth(2).get_attribute("data-mismatch") == "true",
         "Gull must identify J2.3")


def check_harbor(browser, errors):
    page = browser.new_page(reduced_motion="reduce", locale="zh-CN")
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(6500)
    page.goto(URL)
    need("海鸥桌面屏" in page.title(), "Gull title")
    need("#嘉立创EDA AI生态热身赛" in page.locator("footer").inner_text(), "Topic")
    page.evaluate("async()=>{for(const i of document.images){i.loading='eager';await i.decode()}}")
    for a in page.locator("a[href],img[src],source[src],link[href],script[src],video[poster]").all():
        link = a.get_attribute("href") or a.get_attribute("src") or a.get_attribute("poster")
        loc = urlparse(link)
        if loc.scheme:
            need(loc.scheme == "https" and loc.hostname == "github.com", link)
        elif loc.path:
            path = (SITE / unquote(loc.path)).resolve()
            need(path.is_relative_to(SITE) and path.exists(), link)
            if loc.fragment and path.name == "lab.html":
                need(f'id="{loc.fragment}"' in path.read_text(encoding="utf8"), link)
        elif loc.fragment:
            need(page.locator("#" + loc.fragment).count() == 1, link)
    for w in WIDTHS:
        page.set_viewport_size({"width": w, "height": 800})
        need(page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
            [...document.querySelectorAll('a,button,dd,dt,h1,h2')].every(e=>{
              const r=e.getBoundingClientRect();
              return !r.width || e.matches('.skip-link') ||
                 (r.left>=-0.5 && r.right<=innerWidth+0.5 && e.scrollWidth<=e.clientWidth+2);
            })"""), f"Gull controls at {w}")
        if w not in (1440, 1024, 768, 390, 320):
            continue
        for scene in ("day", "dawn", "night", "dusk"):
            page.locator(f'[data-scene-target="{scene}"]').click()
            active = page.locator(".hero-device.is-active")
            need(active.get_attribute("src") == f"media/harbor/{scene}.webp", scene)
            need(page.locator('[role=radio][aria-checked=true]').get_attribute("data-scene-target")
                 == scene, "Selected light")
        page.keyboard.press("ArrowRight")
        need(page.locator("#scene-status").inner_text() == "星夜", "Light keyboard")
        for name in ("reminder", "dusk", "budget"):
            page.locator(f'[data-screen-target="{name}"]').click()
            need(page.locator("[data-screen-item].is-active").get_attribute("data-screen-item")
                 == name, "Face " + name)
        page.keyboard.press("End")
        need(page.locator("[role=tab][aria-selected=true]").get_attribute("data-screen-target")
             == "dusk", "Screen keyboard")
        page.locator("[data-inspect-board]").click()
        page.locator("#ed02-inspector[open]").wait_for()
        page.locator(".inspect-board-img").evaluate("el=>el.decode()")
        data = page.evaluate("ed02Nets")
        need(len(data) == page.locator("[data-net]").count() == 10, "ED-02 signals")
        for key, net in data.items():
            page.locator(f'[data-net="{key}"]').click()
            need(page.locator("[data-net][aria-pressed=true]").get_attribute("data-net") == key, key)
            pins = page.locator(".inspect-pad-group").evaluate_all("""els=>Object.fromEntries(
                els.map(el=>{const c=el.querySelector("circle");return [el.dataset.pad,
                [+c.getAttribute("cx"),+c.getAttribute("cy")]]}))""")
            traces = page.locator(".inspect-svg-core line").evaluate_all("""els=>els.map(el=>
                ['x1','y1','x2','y2','stroke-width'].map(k=>+el.getAttribute(k)))""")
            need(pins == net["pads"] and traces == net["lines"], f"Board overlay {key}")
            need(page.evaluate("""() => {
              const d = document.querySelector('#ed02-inspector');
              const b = d.querySelector('.inspect-board-img').getBoundingClientRect();
              const s = d.querySelector('.inspect-board-svg').getBoundingClientRect();
              return d.scrollWidth <= d.clientWidth+1 && Math.abs(s.width-b.width*2/3)<1 &&
                Math.abs(s.left-(b.left+b.width/6))<1 &&
                Math.abs(s.top-(b.top+b.height*362/1781))<1 &&
                Math.abs(s.height-b.height*1056/1781)<1;
            }"""), f"ED-02 registration {key} at {w}")
        page.keyboard.press("Home")
        need(page.locator("[data-net][aria-pressed=true]").get_attribute("data-net")
             == "3V3", "Board keyboard")
        page.keyboard.press("Escape")
        need(page.locator("#ed02-inspector[open]").count() == 0, "Close board")
        need(page.evaluate("document.activeElement.matches('[data-inspect-board]')"), "Board focus")
    need(not page.locator(".orbit-movie").count(), "Reduced motion")
    for key in ("pixels", "fit"):
        page.evaluate("id => { location.hash = id }", key)
        page.wait_for_function("id => document.getElementById(id).open", arg=key)
        need(page.locator(f"#{key} img").first.is_visible(), key)
    check_project(page)
    page.close()
    static = browser.new_page(java_script_enabled=False)
    static.goto(URL)
    need(static.locator(".swatch-bar").is_hidden() and
         static.locator('.hero-actions a[download]').is_visible() and
         static.locator('a[download][href$=".epro2"]').is_visible() and
         static.locator('.inspect-launch').is_hidden(), "Static project")
    static.close()


def main():
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        check_harbor(browser, errors)
        page = browser.new_page(reduced_motion="reduce", locale="zh-CN")
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(LAB)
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
        static.goto(LAB)
        need(static.locator(".switcher").is_hidden() and static.locator("#layers").inner_text()
             == "L1 + L3" and static.locator("#board-full").is_visible(), "Static evidence")
        browser.close()
    need(not errors, str(errors))
    print("海鸥屏与实验室通过 16 种宽度、10 个网络、4 阶段记录、键盘切换和无脚本检查")


if __name__ == "__main__":
    main()
