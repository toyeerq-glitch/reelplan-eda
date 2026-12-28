"""Human-readable work instructions. This file never drives machinery."""

import csv
import io


def _safe(value):
    # Prevent interpretation as a spreadsheet expression. Raw IDs remain in JSON.
    s = str(value)
    return "'" + s if s.lstrip().startswith(("'", "=", "+", "-", "@", "＝", "＋", "－", "＠")) else s


def action_csv(problem, plan):
    output = io.StringIO(newline="")
    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(["步骤", "工单", "板号", "版次", "配置", "板面", "动作", "起始槽", "末槽",
                     "料号", "核对盘码", "本批需求件", "位号", "装入计数"])
    jobs = {j["id"]: j for j in problem["jobs"]}
    feeders = problem["machine"]["feeders"]
    for step, row in enumerate(plan["steps"], 1):
        job = jobs[row["job"]]
        for key, label in (("unload", "卸下"), ("keep", "保留"), ("load", "装入")):
            for item in row[key]:
                part, slot = item["part"], item["slot"]
                spec = feeders[part]
                refs = [p["ref"] for p in job.get("placements", ()) if p["part"] == part]
                line = [step, job["id"], *[job.get(f, "") for f in ("board", "revision", "variant", "side")],
                        label, slot, slot + spec["width"] - 1, part, spec["code"],
                        job["needs"].get(part, 0) if key != "unload" else "",
                        " ".join(refs) if key != "unload" else "", int(key == "load")]
                writer.writerow([_safe(cell) for cell in line])
    return output.getvalue()
