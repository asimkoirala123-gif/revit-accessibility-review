"""Standalone issue schedule for markup and model coordination."""
import csv
from html import escape

SCHEDULE_FIELDS = ("issue", "category", "location", "check", "state", "measured", "required", "unit",
                   "clause", "elements", "finding_key", "profile", "correction")


def findings_schedule_rows(findings):
    rows = []
    for finding in findings:
        state = finding["result"]
        if state not in ("Fail", "Unable to verify"):
            continue
        if finding.get("draft_comparison") == "Fail":
            state += " (draft comparison failed)"
        check = finding.get("check")
        if check is None:
            check = {"door": "Door clear opening", "ramp": "Ramp running slope", "turning": "Circular turning diameter"}.get(finding.get("kind"), "Review")
        measured, limit, unit = finding.get("measured"), finding.get("limit"), finding.get("unit", "")
        additional = finding.get("additional_limit")
        if additional and additional["result"] == "Fail":
            condition = additional["measurement"].split(" (")[0]
            check += " / " + condition
            measured, limit, unit = additional["measured"], additional["limit"], "mm"
        context = finding.get("context", {})
        kind = finding.get("kind")
        if kind == "ramp" or "ramp" in check.lower() or "landing" in check.lower():
            category = "Ramp"
        elif kind == "door" or "door" in check.lower():
            category = ("Entrance" if context.get("opening_role") == "main" or
                        context.get("approach") == "external_public" else "Door")
        elif kind == "turning":
            category = "Turning space"
        else:
            category = "Other"
        ids = finding.get("element_ids") or finding.get("unique_ids", [])
        rows.append({"category": category, "location": finding.get("location") or "", "check": check, "state": state,
                     "measured": measured, "required": limit, "unit": unit,
                     "clause": finding.get("clause", ""), "elements": ", ".join(str(value) for value in ids),
                     "finding_key": finding.get("key") or "", "profile": finding.get("profile_id", ""),
                     "correction": finding.get("evidence_issue") or finding.get("action") or ""})
    rows.sort(key=lambda r: (r["state"] != "Fail", r["location"], r["check"], r["elements"], r["finding_key"]))
    for number, row in enumerate(rows, 1):
        row["issue"] = number
    return rows


def schedule_cell(value):
    if value is None:
        return ""
    return format(value, ".6g") if isinstance(value, float) else str(value)


def safe_csv_value(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def attach_issue_schedule(report, stem, title, findings):
    try:
        report["issue_schedule"] = write_findings_schedule(stem, title, findings)
    except (OSError, ValueError, TypeError) as error:
        report["issue_schedule"] = []
        report["issue_schedule_error"] = str(error)


def write_findings_schedule(stem, title, findings):
    rows = findings_schedule_rows(findings)
    files = [stem.with_name(stem.name + "-issues").with_suffix(suffix) for suffix in (".csv", ".html")]
    with files[0].open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(SCHEDULE_FIELDS)
        for row in rows:
            writer.writerow([schedule_cell(safe_csv_value(row[field])) for field in SCHEDULE_FIELDS])
    headings = "".join("<th scope='col'>{}</th>".format(field.title()) for field in SCHEDULE_FIELDS)
    body = "".join("<tr>{}</tr>".format("".join("<td>{}</td>".format(
        escape(schedule_cell(row[field]))) for field in SCHEDULE_FIELDS)) for row in rows)
    notice = "{} failure or unresolved rows.".format(len(rows)) if rows else "No failure or unresolved rows in this run."
    with files[1].open("w", encoding="utf-8") as stream:
        stream.write("<!doctype html><html lang='en'><meta charset='utf-8'><title>Accessibility issue schedule</title>"
                     "<style>body{font:1rem system-ui;margin:2rem;color:#20242a}table{border-collapse:collapse}"
                     "th,td{text-align:left;vertical-align:top;border:1px solid #c4cbd2;padding:.45rem}</style>"
                     f"<h1>Accessibility issue schedule</h1><p>{escape(title)}</p><p>{notice}</p>"
                     f"<table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></html>")
    return [str(path) for path in files]

def create_revit_issue_schedule(doc, findings):
    """Save a review snapshot as a schedule without adding model parameters."""
    rows = [row for row in findings_schedule_rows(findings) if row["state"] == "Fail"]
    with DB.Transaction(doc, "Create accessibility issue schedule") as transaction:
        transaction.Start()
        try:
            schedule = DB.ViewSchedule.CreateSchedule(doc, DB.ElementId(DB.BuiltInCategory.OST_GenericModel))
            token = uuid4().hex[:8]
            schedule.Name = "UD Accessibility Issues " + token
            definition = schedule.Definition
            mark_id = DB.ElementId(DB.BuiltInParameter.ALL_MODEL_MARK)
            mark = definition.AddField(next(field for field in definition.GetSchedulableFields()
                                            if field.ParameterId == mark_id))
            definition.AddFilter(DB.ScheduleFilter(mark.FieldId, DB.ScheduleFilterType.Equal,
                                                   "Accessibility snapshot " + token))
            definition.ShowHeaders = False
            doc.Regenerate()
            header = schedule.GetTableData().GetSectionData(DB.SectionType.Header)
            columns = ("Type / check", "Location / profile", "Measured", "Required", "Element IDs", "Correction")
            for _ in columns[1:]:
                header.InsertColumn(header.LastColumnNumber)
            schedule.RefreshData()
            header = schedule.GetTableData().GetSectionData(DB.SectionType.Header)
            data = [columns]
            for row in rows:
                data.append((row["category"] + " / " + row["check"],
                             " | ".join(filter(None, (row["location"], row["profile"]))),
                            "{} {}".format(schedule_cell(row["measured"]), row["unit"]).strip(),
                            "{} {}".format(schedule_cell(row["required"]), row["unit"]).strip(),
                            row["elements"], row["correction"]))
            if not rows:
                data.append(("No verified failures", "", "", "", "", "See the external schedule for unresolved evidence."))
            for index, values in enumerate(data, 1):
                number = header.FirstRowNumber + index
                header.InsertRow(number)
                for offset, value in enumerate(values):
                    header.SetCellText(number, header.FirstColumnNumber + offset, value)
                header.SetRowHeightInPixels(number, 112 if index > 1 else 34)
            for offset, width in enumerate((270, 410, 115, 115, 160, 500)):
                header.SetColumnWidthInPixels(header.FirstColumnNumber + offset, width)
            if transaction.Commit() != DB.TransactionStatus.Committed:
                raise ValueError("Revit did not commit the issue schedule.")
        except Exception:
            if transaction.GetStatus() == DB.TransactionStatus.Started:
                transaction.RollBack()
            raise
    return {"id": str(schedule.Id), "name": schedule.Name, "listed_failures": len(rows)}
