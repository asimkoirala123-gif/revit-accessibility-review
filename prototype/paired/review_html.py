"""Add a print-friendly action list to the existing graphical report."""

REVIEW_STYLE = """
.actions{margin-top:18px;padding:14px 18px;border:1px solid var(--line);background:white;border-radius:8px}
.actions ul{margin:5px 0;padding-inline-start:22px}.actions li{margin-block:5px}
.data-links{margin-top:14px}
@media print{
  body{background:white;color:black;font-size:10.5pt}
  main{padding:0;max-width:none}article{border:0;padding:8px 0}
  .heading{break-after:avoid}.plan{height:85px;break-inside:avoid}
  tr{break-inside:avoid}.scroll{overflow:visible}.data-links{display:none}
  a{color:inherit}h2,h3{break-after:avoid}
}
"""


def review_html(data):
    items = []
    for profile in data["profiles"]:
        for row in profile["findings"]:
            if row["result"] == "Pass":
                continue
            target = profile["id"] + "-" + row["check"]
            label = "{} · {} · {}".format(profile["id"].upper(), row["result"], row["label"])
            items.append('<li><a href="#{}">{}</a> · {}</li>'.format(
                escape(target), escape(label), escape(row["action"])))
    actions = "<ul>" + "".join(items) + "</ul>" if items else "<p>No failed or unresolved dimensions.</p>"
    front = ('<nav class="data-links" aria-label="Evidence files"><a href="../index.html">Run summary</a>'
             ' · <a href="../manifest.json">Checksums and manifest</a></nav>'
             '<section class="actions"><h2>Findings to review</h2>' + actions + "</section>")
    report = graphical_report(data)
    return report.replace("</style>", REVIEW_STYLE + "</style>", 1).replace(
        "</header>", "</header>" + front, 1)
