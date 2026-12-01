"""Version DOIs published for the explorer and verified data snapshots."""
import hashlib
import json
from datetime import date
from pathlib import Path

PUBLISHED = json.loads(Path(__file__).with_name("citations.json").read_text(encoding="utf-8"))


def snapshot_key(metadata):
    # One noun revision can be installed with different pilot and dictionary sources.
    identity = {k: metadata.get(k) for k in ("revision", "manifest_sha256", "verification_sha256", "resource_sha256")}
    identity["pilots"] = {p["revision"]: p["source_sha256"] for p in metadata.get("pilots", [])}
    encoded = json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def publications_for(metadata):
    records = PUBLISHED["datasets"].get(snapshot_key(metadata), []) + PUBLISHED["software"]
    return [
        {
            **record,
            "creators": [author["name"] for author in record["authors"]],
            "year": date.fromisoformat(record["publication_date"]).year,
            "url": "https://doi.org/" + record["doi"],
        }
        for record in records
    ]
