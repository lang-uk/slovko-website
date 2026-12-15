"""Build a local ZIP from an installed website snapshot. Never writes to the source database."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path

from lexicon.data_policy import public_detail
from scripts.export_wordnet import export

ROOT = Path(__file__).resolve().parents[1]
NOTICES = ("DATA-RIGHTS.md", "OPEN-ENGLISH-WORDNET-LICENSE.md", "PRINCETON-WORDNET-LICENSE.txt")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def public_database(source, target):
    """Apply the website's quotation policy, including to bytes on old SQLite pages."""
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp, \
            closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db, \
            closing(sqlite3.connect(Path(tmp) / "copy.db")) as copy:
        db.backup(copy)
        tables = {row[0] for row in copy.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if tables != {"django_migrations", "sqlite_sequence", "lexicon_release",
                      "lexicon_synset", "lexicon_synsetdetail"}:
            raise ValueError(f"Unexpected website schema: {tables}")
        with copy:
            for key, raw in copy.execute("SELECT synset_id, payload FROM lexicon_synsetdetail"):
                original = json.loads(raw)
                public = public_detail(original)
                if public != original:
                    copy.execute("UPDATE lexicon_synsetdetail SET payload=? WHERE synset_id=?", (encode(public), key))
        copy.execute("VACUUM INTO ?", (str(target),))


def public_cards(folder):
    """Use the actual API serializer (including defaults, review notes and version-specific citations)."""
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    os.environ["SLOVKO_DB"] = str(folder / "slovko.sqlite3")
    import django
    django.setup()
    from django.db import connections
    from django.test import Client, override_settings

    from lexicon.models import Release, Synset, SynsetDetail

    client = Client(HTTP_HOST="localhost")

    def get(path):
        response = client.get(f"/api/v1/{path}")
        if response.status_code != 200:
            raise ValueError(f"{path} returned {response.status_code}")
        return response.json()

    with override_settings(PUBLIC_EDITION=True):
        Release.objects.get()  # Exactly one installed snapshot.
        meta = get("dataset")
        expected = {"n": meta["stats"]["nodes"], **{p["pos"]: p["concepts"] for p in meta["pilots"]}}
        if expected.keys() != set("nvar") or SynsetDetail.objects.count() != sum(expected.values()):
            raise ValueError("Expected a complete four-part snapshot")
        for name, data in (("release", meta), ("openapi", get("openapi.json"))):
            (folder / f"{name}.json").write_text(encode(data) + "\n", encoding="utf-8")
        counts = Counter()
        with (folder / "concepts.jsonl").open("w", encoding="utf-8", newline="\n") as out:
            for key in Synset.objects.order_by("id").values_list("id", flat=True).iterator():
                card = get("synsets/" + key)
                if card["id"] != key:
                    raise ValueError(f"Wrong concept for {key}")
                out.write(encode(card) + "\n")
                counts[card["pos"]] += 1
        if counts != expected:
            raise ValueError(f"Coverage mismatch: {counts} != {expected}")
    connections.close_all()
    return meta, counts


def archive(folder, output, stamp):
    files = sorted(folder.iterdir())
    sums = folder / "SHA256SUMS"
    sums.write_text("".join(f"{digest(path)}  {path.name}\n" for path in files), encoding="utf-8")
    with zipfile.ZipFile(output, "x") as bundle:
        for path in [*files, sums]:
            info = zipfile.ZipInfo(path.name, (stamp.year, stamp.month, stamp.day, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            with bundle.open(info, "w") as dest, path.open("rb") as src:
                shutil.copyfileobj(src, dest)


def build(source, notices, folder, stamp, release_notes=None, zenodo_record=None):
    for name in NOTICES:
        shutil.copyfile(notices / name, folder / name)
    public_database(source, folder / "slovko.sqlite3")
    meta, counts = public_cards(folder)
    total, senses = export(folder / "concepts.jsonl", folder / "slovko.xml", stamp.isoformat())
    if total != sum(counts.values()) or senses != meta["stats"]["members"] + sum(p["senses"] for p in meta["pilots"]):
        raise ValueError("XML coverage differs from the release inventory")
    guide = (ROOT / "docs" / "DATA.md").read_text(encoding="utf-8")
    heading = (f"**slovko:{stamp}** · Понять — {total:,} · Значень слів — {senses:,}\n\n"
               f"Іменники — {counts['n']:,} · дієслова — {counts['v']:,} · прикметники — {counts['a']:,} · "
               f"прислівники — {counts['r']:,}.\n\n").replace(",", "\u202f")
    title, body = guide.split("\n\n", 1)
    if release_notes:
        shutil.copyfile(release_notes, folder / "RELEASE-NOTES.md")
        heading += "[Що змінилося у випуску · Release notes](RELEASE-NOTES.md)\n\n"
    if zenodo_record:
        if not re.fullmatch(r"[1-9][0-9]*", zenodo_record):
            raise ValueError("Expected a numeric Zenodo version record ID")
        doi = f"10.5281/zenodo.{zenodo_record}"
        heading += (f"**Як цитувати · Citation**\n\nDmytro Chaplynskyi ({stamp.year}). "
                    f"*Словко (Slovko) — набір даних українського WordNet* ({stamp}). "
                    f"Zenodo. [{doi}](https://doi.org/{doi})\n\n")
    (folder / "README.md").write_text(f"{title}\n\n{heading}{body}", encoding="utf-8")
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path, help="New directory for the ZIP and unpacked data")
    parser.add_argument("--date", required=True, type=date.fromisoformat, help="Snapshot date and lexicon version")
    parser.add_argument("--notices", required=True, type=Path, help="Directory with the three reviewed rights notices")
    parser.add_argument("--release-notes", type=Path, help="Markdown notes to include in the archive")
    parser.add_argument("--zenodo-record", help="Reserved version record ID for the citation inside the ZIP")
    args = parser.parse_args()
    dest = args.output.resolve()
    dest.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        folder = Path(tmp) / "data"
        folder.mkdir()
        total = build(args.database, args.notices, folder, args.date, args.release_notes, args.zenodo_record)
        bundle = Path(tmp) / f"slovko-wordnet-{args.date}-{total}.zip"
        archive(folder, bundle, args.date)
        folder.rename(dest / "data")
        result = bundle.rename(dest / bundle.name)
        print(f"{digest(result)}  {result}")


if __name__ == "__main__":
    main()
