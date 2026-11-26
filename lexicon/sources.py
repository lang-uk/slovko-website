"""Read only the frozen inputs used by the preview. Fail before an import writes rows."""
import csv
import hashlib
import json

REVISION = "accepted3500-expansion-draft"
MANIFEST = "cb3cfb018044bedabb5bc4d341fc3fc9fd27e8e86ce2ee9aa1bce7d9f6d1a205"
FINAL = "a24d277844c1b199e52335d61aab822e5d115cd4dfd84cc2789531aca2d42797"
SELECTION = "dd357df9c9d688ced7f31975a490e18729d96d1e2d0c469b65f06b711c19888a"
ASSESSMENTS = "550e858d08c2b08a32d273398b501adc1489e6a362451ac1d36c3010cb214100"


def check_file(path, digest):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
            raise ValueError(f"Checksum mismatch: {path.name}")
    return path


def read_json(path, digest):
    return json.loads(check_file(path, digest).read_bytes())


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            yield {key: None if value == r"\N" else value for key, value in row.items()}


def take(row, names):
    return {name: row.get(name) for name in names.split()}


def frozen_inputs(exports):
    campaign = exports.parent
    manifest = read_json(exports / "manifest.json", MANIFEST)
    final = read_json(campaign / "independent-final/final.json", FINAL)
    audit_file = campaign / "cohorts" / f"{final['cohort']:03}" / "receipt.json"
    audit = read_json(audit_file, final["latest_audit_sha256"])
    if not final["passed"] or final["campaign_state"] != "complete" or manifest["revision"] != REVISION:
        raise ValueError("Expected the completed, independently verified 3,500-concept release")
    for filename in ("synsets.jsonl", "csv/ukwn_pending_relations.csv", "csv/ukwn_evidence_links.csv"):
        check_file(exports / filename, manifest["files"][filename])
    with (exports / "synsets.jsonl").open(encoding="utf-8") as stream:
        nodes = [json.loads(line) for line in stream]
    if len(nodes) != 3500 or len({n["id"] for n in nodes}) != len(nodes) or any(n["pos"] != "n" for n in nodes):
        raise ValueError("Invalid noun synset inventory")
    baseline = campaign / "baseline/revision"
    return (nodes, manifest, final, audit,
            read_json(baseline / "selection.json", SELECTION),
            read_json(baseline / "assessment-report.json", ASSESSMENTS))
