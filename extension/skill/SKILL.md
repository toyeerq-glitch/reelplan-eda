---
name: edgedesk
description: Help beginners turn a desk badge idea into an editable Pico H and four-pin OLED carrier in 嘉立创 EDA 专业版, customize silkscreen and Chinese screen text, verify a live PCB against a physical display pinout, or collect missing data for unsupported custom boards. Use for EdgeDesk, 节奏名牌, 新手端侧小屏, 四针 OLED 接反检查, and the official EDA CLI or Agent workflow.
---

# EdgeDesk

Use the bundled scripts from this skill directory. Respond in the user's language. Default to the interactive local panel, without a remote service or API key.

## Translate a request

Keep the user's words intact in --idea. The optional --candidate file is UTF-8 JSON with only name, tag, a, b and icon. Use exact quotations for the first four. Omit anything not explicitly stated. An icon may be orbit, chip or sprout. Never pass commands, credentials or circuit parameters. Candidate text is advisory.

For a local conversation with no connected editor, write a new file and give the user a clickable link.

    python -B -X utf8 scripts/edgedesk.py panel --idea "名字是小叶，丝印 LEAF，状态是专注和休息" --out MyBoard.html

This action only prepares a local HTML file. The panel evaluates the request when opened. It does not establish a connection or create a routed PCB on its own.

For a verified, already connected Pro CLI session, substitute its actual ID for SID.

    python -B -X utf8 scripts/edgedesk.py plan --session SID --idea "名字是小叶，丝印 LEAF，状态是专注和休息" --out NewBoard.html
    python -B -X utf8 scripts/edgedesk.py help --session SID --name check

Use the official easyeda-cli skill for client selection, doctor and session inspection. Never guess the target session. In a matching visible window with the native extension installed and activated, use the following to display the panel directly.

    python -B -X utf8 scripts/edgedesk.py open --session SID --idea "给我的桌面做一块名牌"

An init or plan call can register the session-only tools. A session registration is not an installed extension. If open is unavailable, return the local panel. Never change external-interaction permissions or sign in for the user.

## Decide what can be built

- CONFIRM_SCREEN means the ED–01 reference is a possible starting point. It does not mean the physical display is known. Make clear the reference requires an original Pico H, Micro-USB and a 3.3 V SSD1306 128 × 64 module with four 2.54 mm I²C pins. The user checks voltage, outline, pin pitch and markings.
- NEED_SPECS is a design hold. For example, a 46 mm round AMOLED with a 31-pin FPC needs exact drawings, connector side, pin table, supplies, sequence, SoC, antenna and programming information. Export the checklist in the panel. Do not substitute the four-pin board.
- Face the display toward the viewer, with the pin row at the top. GV is GND, VCC, SCL, SDA. VG is VCC, GND, SCL, SDA. If the order is unknown or unsupported, request a clear photo or the exact manufacturer's drawing. Do not infer from screen color, price or online examples.
- Show the unconnected layout and the calibration paper first. Let a human check physical clearance, USB orientation, pin order and button placement. Never automate their confirmation boxes. Changing text, icon, learned rhythm, or order invalidates the previous approval. Never write into a user’s existing project. No production order is part of this workflow.

## Check the actual display connector

Use only markings the user independently read from the real module or its drawing, with the screen facing the user and pins up. Never infer them from the PCB, name, example or saved project. Pass the four markings verbatim. Example for a training fixture only.

    python -B -X utf8 scripts/edgedesk.py checkScreen --session SID --markings "VCC GND SCL SDA"

A HOLD with liveCheck false means that no board comparison was made. If a live comparison produces a snapshot, use the returned order and snapshot for locate. Rerun after changes. Never report measured hardware compatibility.

## Check a board

After the user explicitly supplies the module order, open the target PCB tab. The example below assumes a confirmed GV module. Substitute the actual order and snapshot from the same session.

    python -B -X utf8 scripts/edgedesk.py check --session SID --order GV
    python -B -X utf8 scripts/edgedesk.py locate --session SID --order GV --snapshot ACTUAL_SNAPSHOT --ref J1

The check reads the active PCB. The locate action selects and zooms to an existing designator. Re-read after any board or net change. Exit status 3 means a hold. Missing inputs or an unavailable client are not successful checks. PCB_CHECKED covers the PCB only. For the full personalized package use the extracted root and the independently confirmed order. This command applies only to a GV module.

    python -B -X utf8 verify/verify.py --order GV

For an unconnected layout package append --layout to the verify.py command. Keep LAYOUT_ONLY separate from a routed board. A current routed package report contains 25 file digests. Compare it to the extracted root in the local panel. A five-file record covers the EDA originals only.

Describe the actual readback, DRC groups, ratlines and limits. The draft should have 24 ratlines. A finished reference has 58 pads, including 28 intentionally unused, and zero ratlines. Treat those as targets and never substitute them for a fresh result. A clean editor result does not prove hardware bring-up. A browser can optionally fit two rhythm centroids before export. The RP2040 runs inference and can learn again with the two on-board buttons. Use the packaged skin.bin and rhythm.bin together. Any large-model replies run on the computer and reach the screen as pixels.
