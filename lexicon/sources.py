"""Read only the frozen inputs used by the preview. Fail before an import writes rows."""
import csv
import hashlib
import json

# Manifest checksum -> (release revision, independent final verification checksum).
FINAL_RELEASES = {
    "cb3cfb018044bedabb5bc4d341fc3fc9fd27e8e86ce2ee9aa1bce7d9f6d1a205": (
        "accepted3500-expansion-draft", "a24d277844c1b199e52335d61aab822e5d115cd4dfd84cc2789531aca2d42797"),
    "75749f6ad21c228da6d31c3aa6d505e8eb437330496b12faaa715011e17ec9ef": (
        "accepted4000-expansion-draft", "5427cb85b221935a9ea10ddc2898e68bb43628415e2da5560fbab4114591f856"),
    "a1b5ff1e7f2de08be268703019168b200c191619a7c21df09caabcb00165515d": (
        "accepted5000-expansion-draft", "be2d621fc96db65dd69329418e9a19410d40ec596ca15f1fb03bd2cc930d4189"),
}
COHORT_MANIFESTS = {
    "3ee58004b03804f916c4848de109c955e4a1699ba154818268b0d7564452f6c5",
    "7c8677483837a919e2429ee58a30edf8b4089c8d5a912e0ccb5a90e0839d8adb",
}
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
    raw = (exports / "manifest.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest not in COHORT_MANIFESTS and digest not in FINAL_RELEASES:
        raise ValueError("Checksum mismatch: manifest.json")
    manifest = json.loads(raw)
    if digest in COHORT_MANIFESTS:
        verification = manifest["files"]["receipt.json"]
        audit = read_json(exports / "receipt.json", verification)
        if (manifest["cohort"] != audit["cohort"] or manifest["graph_sha256"] != audit["graph_file_sha256"]
                or manifest["audited_new_nodes"] != audit["audited_new_nodes"]):
            raise ValueError("Noun cohort differs from its audit")
        verified_at = audit["at"]
        counts = manifest["counts"]
        baseline = exports
    else:
        campaign = exports.parent
        revision, verification = FINAL_RELEASES[digest]
        final = read_json(campaign / "independent-final/final.json", verification)
        if not final["passed"] or final["campaign_state"] != "complete" or manifest["revision"] != revision:
            raise ValueError("Expected the independently verified noun release")
        audit_file = campaign / "cohorts" / f"{final['cohort']:03}" / "receipt.json"
        audit = read_json(audit_file, final["latest_audit_sha256"])
        verified_at = final["verified_at"]
        counts = final["exports"]["xml"]
        baseline = campaign / "baseline/revision"
    for filename in ("synsets.jsonl", "csv/ukwn_pending_relations.csv", "csv/ukwn_evidence_links.csv"):
        check_file(exports / filename, manifest["files"][filename])
    with (exports / "synsets.jsonl").open(encoding="utf-8") as stream:
        nodes = [json.loads(line) for line in stream]
    ids = {n["id"] for n in nodes}
    if (len(nodes) != manifest["nodes"] or len(ids) != len(nodes) or any(n["pos"] != "n" for n in nodes)
            or not set(audit["new_node_ids"]) <= ids):
        raise ValueError("Invalid noun synset inventory")
    metadata = {**take(manifest, "revision rights_review expert_gold"), "exported_at": manifest["at"],
                "verified_at": verified_at, "manifest_sha256": digest, "verification_sha256": verification}
    return (nodes, metadata, counts, audit,
            read_json(baseline / "selection.json", SELECTION),
            read_json(baseline / "assessment-report.json", ASSESSMENTS))
