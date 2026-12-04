"""Self-contained graphical report built from Revit top-face coordinates."""

from html import escape

STYLE = """
:root{color-scheme:light;--ink:#142438;--muted:#46586a;--line:#cad5dd;--paper:#f4f7f8;--good:#156155;--bad:#962b29;--pending:#755011}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:1150px;margin:auto;padding:32px 20px 60px}h1,h2,h3,p{margin:0 0 10px}header p,.meta{color:var(--muted)}
article{background:white;border:1px solid var(--line);border-radius:14px;margin-top:20px;padding:20px}
.heading{display:flex;justify-content:space-between;align-items:start;gap:12px;flex-wrap:wrap}
.score{font-weight:700;background:#eaf1f5;padding:5px 10px;border-radius:7px}
.plan{position:relative;height:160px;background:#f1f5f8;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.part{position:absolute;border:2px solid currentColor;border-radius:2px;background:color-mix(in srgb,currentColor 20%,white)}
.key{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 18px}.key a{padding:3px 7px;border:1px solid currentColor;border-radius:4px;font-size:.92rem}
.pass{color:var(--good)}.fail{color:var(--bad)}.pending{color:var(--pending)}
table{border-collapse:collapse;width:100%;text-align:left}th,td{padding:9px 7px;border-bottom:1px solid var(--line);vertical-align:top}
tbody tr:target{outline:3px solid #405fae;outline-offset:-2px;background:#edf3ff}
.scroll{overflow:auto}a{color:#164e81}a:focus-visible{outline:3px solid #405fae;outline-offset:2px}
.manual{margin-top:16px}.manual ul{margin:6px 0 0;padding-left:23px}
@media(max-width:670px){main{padding:16px 10px}article{padding:12px}.plan{height:110px}}
"""
PARTS = (("ramp", "Ramp"), ("landing", "Top landing"), ("open_leaf", "Open door"),
         ("stop", "Door stop"), ("sill", "Threshold"))


def display(value, unit):
    return "—" if value is None else "{:,.2f}".format(value).rstrip("0").rstrip(".") + ("%" if unit == "%" else " mm")


def css_status(status):
    return {"Pass": "pass", "Fail": "fail", "Unable to verify": "pending"}[status]


def plan(evidence, profile):
    prefix = profile["id"]
    points = [point for role in evidence.values() if role for point in role["top_vertices_mm"]]
    if not points:
        return "<p>Plan unavailable. No supported geometry was found.</p>"
    xmin, xmax = min(p[0] for p in points), max(p[0] for p in points)
    ymin, ymax = min(p[1] for p in points), max(p[1] for p in points)
    if xmax <= xmin or ymax <= ymin:
        return "<p>Plan unavailable. Geometry has no usable plan extent.</p>"
    shapes, links = [], []
    for role, label in PARTS:
        item = evidence.get(role)
        if not item:
            continue
        rows = [row for row in profile["findings"] if row["role"] == ("open_leaf" if role == "stop" else role)]
        sample = min(rows, key=lambda r: ("Fail", "Unable to verify", "Pass").index(r["result"]))
        status, key = css_status(sample["result"]), prefix + "-" + sample["check"]
        vertices = item["top_vertices_mm"]
        xs, ys = [v[0] for v in vertices], [v[1] for v in vertices]
        left, width = (min(xs) - xmin) / (xmax - xmin), (max(xs) - min(xs)) / (xmax - xmin)
        top, height = (ymax - max(ys)) / (ymax - ymin), (max(ys) - min(ys)) / (ymax - ymin)
        description = "{} · {} · Revit {}".format(label, sample["result"], item["element_id"])
        style = "left:{:.3f}%;top:{:.3f}%;width:{:.3f}%;height:{:.3f}%".format(
            3 + 94 * left, 10 + 80 * top, max(0.6, 94 * width), max(1.8, 80 * height))
        shapes.append('<a class="part {}" href="#{}" style="{}" aria-label="{}" title="{}"></a>'.format(
            status, key, style, escape(description), escape(description)))
        links.append('<a class="{}" href="#{}">{}</a>'.format(status, key, escape(description)))
    return ('<p class="meta">Plan from measured faces · approach from left · axes scaled separately</p>'
            '<div class="plan" role="group" aria-label="Entrance plan with element links">'
            + "".join(shapes) + '</div><nav class="key" aria-label="Plan legend">' + "".join(links) + "</nav>")


def graphical_report(data):
    sections = []
    for profile in data["profiles"]:
        rows = []
        for row in profile["findings"]:
            target = row["comparison"] + " " + display(row["limit"], row["unit"])
            if row["limit"] is None:
                target = "Requires review"
            clause = '<a href="{}">{}</a>'.format(escape(row["source"]), escape(row["clause"]))
            if row["check"] == "threshold_height_mm" and profile["id"] == "usa":
                clause += ' · <a href="{}">Changes in level</a>'.format(escape(ADA_LEVEL))
            rows.append('<tr id="{}-{}"><th scope="row">{}<br><small>Revit {}</small></th>'
                        '<td>{}</td><td>{}<br>{}</td><td class="{}"><strong>{}</strong></td><td>{}</td></tr>'.format(
                            profile["id"], row["check"], escape(row["label"]), escape(", ".join(row["element_ids"]) or "—"),
                            display(row["measured"], row["unit"]), escape(target), clause, css_status(row["result"]),
                            escape(row["result"]), escape(row["action"])))
        manual = "".join("<li>" + escape(item) + "</li>" for item in profile["manual_review"])
        sections.append('<article><div class="heading"><div><h2>{}</h2><p>{}</p></div>'
                        '<p class="score">{}% · {}/{} dimensional checks pass</p></div>'
                        '<p class="meta">{} failed · {} unable to verify · {} manual review areas</p>{}'
                        '<div class="scroll"><table><thead><tr><th scope="col">Check</th><th scope="col">Measured</th>'
                        '<th scope="col">Comparison</th><th scope="col">Finding</th><th scope="col">What to change</th>'
                        '</tr></thead><tbody>{}</tbody></table></div><div class="manual"><h3>Manual review</h3>'
                        '<ul>{}</ul></div></article>'.format(
                            escape(profile["name"]), escape(profile["status"]), profile["score_pct"], profile["passed"],
                            profile["total"], profile["failed"], profile["unable"], len(profile["manual_review"]),
                            plan(data["evidence"], profile), "".join(rows), manual))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Entrance accessibility</title>'
            '<style>' + STYLE + '</style></head><body><main><header><h1>Entrance accessibility</h1><p>'
            + escape(data["model"]) + " · " + escape(data["run_utc"]) + "</p><p>" + escape(data["scope"])
            + '</p></header>' + "".join(sections) + "</main></body></html>")
