"""Publish a complete, independently checkable entrance review bundle."""

import hashlib
import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from uuid import uuid4


def digest_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    return digest.hexdigest()


def review_index(manifest):
    entries = []
    for model in manifest["models"]:
        if model["status"] == "Complete":
            detail = " · ".join(escape(item["name"]) + " " + str(item["score_pct"]) + "% for the measured checks"
                                for item in model["profiles"])
            files = " · ".join('<a href="{}">{}</a>'.format(quote(item["path"]),
                                escape(Path(item["path"]).suffix[1:].upper())) for item in model["artifacts"])
            detail += "<p>" + files + "</p>"
        else:
            detail = "<p>" + escape(model["error"]) + "</p>"
        entries.append("<article><h2>{}</h2><p><strong>{}</strong></p>{}</article>".format(
            escape(model["model"]), model["status"], detail))
    header = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Entrance review run</title>'
            '<style>body{font:16px/1.5 system-ui,sans-serif;color:#142438;background:#f4f7f8}'
            'main{max-width:760px;margin:28px auto;padding:16px}'
            'article{background:white;border:1px solid #cad5dd;padding:14px 18px;margin-block:12px}'
            'a{color:#164e81}h1,h2,p{margin:0 0 8px}@media print{body,article{background:white}}</style></head>')
    return header + ('<body><main><h1>Entrance review run</h1><p>{} · {}</p><p>{}</p>'
            '<p><a href="manifest.json">Manifest and SHA-256 checksums</a></p>{}</main></body></html>').format(
                escape(manifest["started_utc"]), manifest["status"], escape(manifest["selection"]),
                "".join(entries))


def write_review_run(root, selection, models, inspect, export, graph_hash):
    """Stage one model at a time, then expose a single indexed run."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    run_id = now.strftime("%Y%m%dT%H%M%S") + "Z-" + uuid4().hex[:10]
    destination = root / run_id
    manifest = {"version": 1, "run_id": run_id, "started_utc": now.isoformat(), "selection": selection,
                "graph_source_sha256": graph_hash, "models": []}
    reports = {}
    with TemporaryDirectory(prefix=".pending-", dir=str(root)) as temp:
        staging = Path(temp) / "run"
        staging.mkdir()
        for index, name in enumerate(models, 1):
            row = {"model": name}
            manifest["models"].append(row)
            phase = "Read model"
            try:
                data = inspect(name)
            except Exception as error:
                row.update(status="Failed", stage=phase, error="{}: {}".format(type(error).__name__, error))
                continue
            phase = "Write model reports"
            with TemporaryDirectory(prefix="model-", dir=temp) as scratch:
                try:
                    generated = export(data, scratch)
                    paths = [Path(path) for path in generated]
                    if ({path.suffix for path in paths} != {".html", ".json", ".csv"} or len(paths) != 3 or
                            any(path.parent != Path(scratch) for path in paths)):
                        raise ValueError("Expected an HTML, JSON and CSV in this model's staging folder.")
                    subdirectory = "model-{}".format(index)
                    artifacts = [{"path": subdirectory + "/" + path.name, "sha256": digest_file(path),
                                  "bytes": path.stat().st_size} for path in paths]
                    # Rename a completed model folder. The parent run is still private.
                    Path(scratch).rename(staging / subdirectory)
                except Exception as error:
                    row.update(status="Failed", stage=phase, error="{}: {}".format(type(error).__name__, error))
                    continue
            row.update(status="Complete", artifacts=artifacts, saved_rvt_sha256=data["saved_rvt_sha256"],
                       model_modified=data["model_modified"], revit=data["revit"], profiles=[
                           {key: profile[key] for key in ("id", "name", "score_pct", "passed", "failed", "unable", "total")}
                           for profile in data["profiles"]])
            reports[name] = data
        count = len(reports)
        manifest["status"] = "Complete" if count == len(models) else "Partial" if count else "Failed"
        manifest["index"] = "index.html"
        index = staging / manifest["index"]
        index.write_text(review_index(manifest), encoding="utf-8")
        manifest["index_sha256"] = digest_file(index)
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        staging.rename(destination)
    return destination, manifest, reports
