"""Materialize the website's lexical inputs from a single audited Slovko cohort."""
import argparse
import errno
import gzip
import hashlib
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def check(path, expected):
    if sha256(path) != expected:
        raise ValueError(f"Checksum mismatch: {path}")


def export(cohort, output, receipt_sha256, freeze_sha256):
    campaign = cohort.parents[1]
    receipt = cohort / "receipt.json"
    check(receipt, receipt_sha256)
    audit = json.loads(receipt.read_bytes())
    if cohort.name != f"{audit['cohort']:03d}" or not audit["inherited_lexical_claims_unchanged"]:
        raise ValueError("Cohort or inherited lexical inventory differs from its audit")
    graph_path = cohort / Path(audit["graph_path"]).name
    check(graph_path, audit["graph_file_sha256"])
    opener = gzip.open if graph_path.suffix == ".gz" else open
    with opener(graph_path, "rb") as stream:
        raw = stream.read()
    if hashlib.sha256(raw).hexdigest() != audit["graph_raw_sha256"]:
        raise ValueError("Uncompressed graph differs from the audit")
    graph = json.loads(raw)
    del raw
    if not graph["integrity_passed"]:
        raise ValueError("Stored graph failed its integrity checks")

    # Use the same active rows, grouping and CSV encoding as the campaign's final export.
    freeze = campaign / "freeze.json"
    check(freeze, freeze_sha256)
    code = campaign / "code"
    sealed = json.loads(freeze.read_bytes())["files"]
    for name in ("expansion/common.py", "noun_pilot/export_formats.py", "noun_pilot/package.py",
                 "noun_pilot/inheritance.py", "noun_pilot/export_schema.json", "noun_pilot/export_schema_v2.json"):
        relative = "code/experiments/" + name
        check(campaign / relative, sealed[relative])
    sys.path.insert(0, str(code))
    from experiments.expansion.common import active
    from experiments.noun_pilot.export_formats import render_csv, snapshot_schema, synset_records, write_jsonl

    tables = active(graph["tables"])
    nodes = list(synset_records(tables))
    ids = {node["id"] for node in nodes}
    added = set(audit["new_node_ids"])
    if (len(ids) != len(nodes) or len(ids) != audit["total_nodes"] or
            len(added) != audit["audited_new_nodes"] or not added <= ids):
        raise ValueError("Snapshot inventory differs from the cohort receipt")

    _, schema = snapshot_schema(graph["tables"])
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "exports"
        (stage / "csv").mkdir(parents=True)
        write_jsonl(stage / "synsets.jsonl", nodes)
        for table in ("ukwn_pending_relations", "ukwn_evidence_links"):
            data = render_csv(tables[table], schema["tables"][table])
            (stage / "csv" / f"{table}.csv").write_text(data, encoding="utf-8", newline="")
        shutil.copyfile(receipt, stage / "receipt.json")
        for name in ("selection.json", "assessment-report.json"):
            shutil.copyfile(campaign / "baseline/revision" / name, stage / name)
        manifest = {
            "revision": f"{campaign.name}-cohort-{cohort.name}", "at": audit["at"],
            "expert_gold": False, "rights_review": "deferred", "nodes": len(nodes),
            "cohort": audit["cohort"], "audited_new_nodes": len(added),
            "graph_sha256": audit["graph_file_sha256"], "freeze_sha256": freeze_sha256,
            "counts": {key: len(tables["ukwn_" + table]) for key, table in (
                ("senses", "senses"), ("entries", "lexical_entries"),
                ("definitions", "definitions"), ("examples", "examples"))},
            "files": {str(path.relative_to(stage)): sha256(path) for path in stage.rglob("*") if path.is_file()},
        }
        (stage / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        try:
            stage.rename(output)
        except OSError as error:
            if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
            # A concurrent or previous build can already have published these exact bytes.
            check(output / "manifest.json", sha256(stage / "manifest.json"))
            for name, digest in manifest["files"].items():
                check(output / name, digest)
    print(f"{len(nodes)} nouns, {len(added)} audited additions; manifest {sha256(output / 'manifest.json')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cohort", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--receipt-sha256", required=True)
    parser.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    export(args.cohort.resolve(), args.output.resolve(), args.receipt_sha256, args.freeze_sha256)
