"""Integration checks for an actual, extracted Slovko dataset ZIP. See the repository README."""
import argparse
import hashlib
import json
import os
import sqlite3
import tempfile
import zipfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from lxml import etree

from lexicon.data_policy import EXAMPLE, EXAMPLE_CONCEPT

CONTENTS = {
    "README.md", "DATA-RIGHTS.md", "OPEN-ENGLISH-WORDNET-LICENSE.md", "PRINCETON-WORDNET-LICENSE.txt",
    "openapi.json", "release.json", "concepts.jsonl", "slovko.sqlite3", "slovko.xml",
}


def unpack(bundle, folder):
    with zipfile.ZipFile(bundle) as archive:
        contents = CONTENTS.copy()
        if "RELEASE-NOTES.md" in archive.namelist():
            contents.add("RELEASE-NOTES.md")
            assert b"(RELEASE-NOTES.md)" in archive.read("README.md")
        assert sorted(archive.namelist()) == sorted(contents | {"SHA256SUMS"})
        archive.extractall(folder)
    lines = (folder / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    checksums = {name: sha for sha, name in (line.split("  ") for line in lines)}
    assert checksums.keys() == contents and len(lines) == len(contents)
    for name, sha in checksums.items():
        with (folder / name).open("rb") as file:
            assert hashlib.file_digest(file, "sha256").hexdigest() == sha, name


def check_xml(xml, dtd_path, empty):
    import wn.lmf
    import wn.validate

    with dtd_path.open("rb") as source:
        dtd = etree.DTD(source)
    parser = etree.XMLParser(no_network=True, resolve_entities=False)
    doc = etree.parse(xml, parser)
    dtd.assertValid(doc)
    dc = "{https://globalwordnet.github.io/schemas/dc/}"
    quote, = [e for e in doc.iter("Example") if e.text == EXAMPLE["example"]]
    assert quote.get(dc + "creator") == EXAMPLE["quoted_work"]["author"]
    assert quote.get(dc + "source") == EXAMPLE["quoted_work"]["url"]
    assert quote.get(dc + "title") == EXAMPLE["quoted_work"]["title"]
    assert quote.get(dc + "relation") == EXAMPLE["url"]
    lexicon, = wn.lmf.load(xml, progress_handler=None)["lexicons"]
    report = wn.validate.validate(lexicon, progress_handler=None)
    # Unnamed noun concepts are intentional. Reject every other error or warning.
    warnings = {k: set(v["items"]) for k, v in report.items() if v["items"]}
    assert warnings == ({"W301": empty} if empty else {}), {k: len(v) for k, v in warnings.items()}
    return lexicon["version"]


def check_cards(folder, db, uk):
    meta = json.loads((folder / "release.json").read_text(encoding="utf-8"))
    citations = [r for r in meta["publications"] if r["kind"] == "dataset"]
    query = """SELECT s.id, s.pos, s.lemmas, s.definition, d.payload
               FROM lexicon_synset s JOIN lexicon_synsetdetail d ON d.synset_id = s.id ORDER BY s.id"""
    by_id = {synset.id: synset for synset in uk.synsets()}
    totals = Counter()
    senses = 0
    with (folder / "concepts.jsonl").open(encoding="utf-8") as source:
        for row, line in zip(db.execute(query), source, strict=True):
            key, pos, lemmas, definition, raw = row
            card = json.loads(line)
            payload = json.loads(raw)
            assert (card["id"], card["pos"], card["lemmas"]) == (key, pos, json.loads(lemmas)), key
            assert card["dataset_citations"] == citations and card["revision"] == payload["revision"], key
            synset = by_id.pop(key)
            assert synset.pos == pos and synset.definition() == definition == card["definition"], key
            assert sorted(synset.lemmas()) == sorted(card["lemmas"]), key
            alignments = {a["identifier"] for a in card.get("alignments", []) if a["resource"] == "ili"
                          and a["status"] == "active" and not a["restricted"]}
            assert ({synset.ili} if synset.ili else set()) == alignments, key
            assert {s.id for s in synset.hypernyms()} == {p["id"] for p in card["parents"] if not p["restricted"]}, key
            assert {s.id for s in synset.hyponyms()} == {p["id"] for p in card["children"] if not p["restricted"]}, key
            field = "members" if pos == "n" else "readings"
            expected = {(m["id"], m["lemma"]) for m in payload[field]}
            assert expected == {(m["id"], m["lemma"]) for m in card[field]}, key
            members = synset.senses()
            assert expected == {(s.metadata()["identifier"], s.word().lemma()) for s in members}, key
            for sense in members:
                sid = sense.metadata()["identifier"]
                adverb = next((r.get("adverb") for r in card.get("readings", []) if r["id"] == sid), None)
                if adverb and adverb.get("scope") == "editorial_adverb":
                    assert sense.metadata()["source"] == f"https://wordnet.lang.org.ua/concept/{key}"
                    assert sense.metadata()["relation"] == adverb["corroboration"]["url"]
                actual = {(r.subtype if r.name == "other" else r.name, target.metadata()["identifier"])
                          for r, target in sense.relations(data=True).items()}
                links = set()
                for rel in card["relations"]:
                    if rel.get("kind") == "sense" and not rel["restricted"]:
                        left, right = rel["source_sense"], rel["target_sense"]
                        if sid in (left, right):
                            links.add((rel["type"], right if sid == left else left))
                    elif rel.get("local_sense") == sid and rel["type"] not in {"hypernym", "hyponym"}:
                        links.add((rel["type"], rel["other"]["sense_id"]))
                assert actual == links, (key, sid)
            if key == EXAMPLE_CONCEPT:
                for item in (card, payload):
                    evidence = item["readings"][0]["evidence"][0]
                    assert evidence["example"] == EXAMPLE["example"] and evidence["quoted_work"] == EXAMPLE["quoted_work"]
            totals[pos] += 1
            senses += len(expected)
    assert not by_id
    assert totals == {"n": meta["stats"]["nodes"], **{p["pos"]: p["concepts"] for p in meta["pilots"]}}
    assert senses == len(uk.senses()) == meta["stats"]["members"] + sum(p["senses"] for p in meta["pilots"])
    print(f"Verified {sum(totals.values())} synsets, {senses} senses and both hierarchy directions. {dict(totals)}")


def verify(bundle, dtd, temp):
    os.environ["WN_DATA_DIR"] = str(temp / "wn")
    import wn

    folder = temp / "data"
    unpack(bundle, folder)
    db_path = folder / "slovko.sqlite3"
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        empty = {r[0] for r in db.execute("SELECT id FROM lexicon_synset WHERE pos='n' AND json_array_length(lemmas)=0")}
        xml = folder / "slovko.xml"
        version = check_xml(xml, dtd, empty)
        wn.add(xml, progress_handler=None)
        uk = wn.Wordnet(lexicon=f"slovko:{version}")
        print(f"WN-LMF 1.3, wn {wn.__version__}, slovko:{version}. {len(empty)} expected W301 warnings.")
        check_cards(folder, db, uk)
        assert {s.id for s in uk.synsets("лист", pos="n")} == {
            "ukwn-04195686-n", "ukwn-06636668-n", "ukwn-13173519-n",
        }
        white, = uk.synset("ukadj-white-colour").senses()
        links = {(r.subtype or r.name, target.word().lemma()) for r, target in white.relations(data=True).items()}
        assert {("near_synonym", "білосніжний"), ("antonym", "чорний")} <= links
        assert EXAMPLE["example"] in uk.synset(EXAMPLE_CONCEPT).senses()[0].examples()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable checks")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--dtd", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as scratch:
        verify(args.bundle, args.dtd, Path(scratch).resolve())
