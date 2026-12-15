# MIT License
#
# Copyright (c) 2026 Dmytro Chaplynskyi
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Convert Slovko public concept cards (JSONL) to one WN-LMF 1.3 lexicon. Stdlib only."""
import argparse
import json
import re
from pathlib import Path
from xml.etree import ElementTree as ET

SITE = "https://wordnet.lang.org.ua"
DTD = "https://globalwordnet.github.io/schemas/WN-LMF-1.3.dtd"
DC = "https://globalwordnet.github.io/schemas/dc/"
CUSTOM = {"near_synonym", "aspect_pair_ip", "aspect_pair_pi", "onset_of", "has_onset"}
# Noun and adjective cards expose both endpoints of a single stored assertion.
# Verb and adverb cards already have an outgoing edge for each direction.
INVERSES = {
    "near_synonym": "near_synonym", "antonym": "antonym", "similar": "similar",
    "hypernym": "hyponym", "instance_hypernym": "instance_hyponym",
    "domain_topic": "has_domain_topic", "holo_part": "mero_part",
    "holo_substance": "mero_substance", "holo_member": "mero_member",
}
INVERSES.update({v: k for k, v in INVERSES.items()})


def xml_id(kind, key):
    # Multiword noun IDs contain spaces, apostrophes and other non-Name characters.
    return f"slovko-{kind}-{key.encode('utf-8').hex()}"


def child(parent, tag, **attrs):
    return ET.SubElement(parent, tag, {k.replace("dc_", "dc:"): v for k, v in attrs.items() if v})


def add_examples(node, reading):
    for item in reading.get("evidence", []):
        if item.get("example"):
            witness = item.get("example_source") or {}
            work = item.get("quoted_work") or witness
            child(node, "Example", language="uk", dc_type=item["example_provenance"],
                  dc_creator=work.get("author") or item.get("attribution"),
                  dc_date=work.get("date"),
                  dc_title=work.get("title"), dc_source=work.get("url") or item.get("url") or item["source"],
                  dc_relation=item.get("url") if item.get("quoted_work") else None).text = item["example"]
    for text in reading.get("constructed_examples") or []:
        child(node, "Example", language="uk", dc_type="constructed").text = text


def add_relations(card, synset, senses):
    seen = set()
    for rel in card["relations"]:
        if rel.get("restricted"):
            continue
        kind = rel["type"]
        incoming = rel["direction"] == "incoming"
        if incoming:
            kind = INVERSES[kind]
        if rel.get("kind") == "synset" or rel.get("category") in {"troponymy", "hypernym"}:
            node = synset
            target = rel["other"].get("id") or rel["other"]["concept_id"]
        elif rel.get("kind") == "sense":
            local, other = rel["source_sense"], rel["target_sense"]
            if incoming:
                local, other = other, local
            node, target = senses[local], xml_id("s", other)
        else:
            node = senses[rel["local_sense"]]
            target = xml_id("s", rel["other"]["sense_id"])
        key = (node, kind, target)
        if key in seen:
            continue
        seen.add(key)
        subtype = kind if kind in CUSTOM else None
        if kind == "similar" and card["pos"] == "a":
            # WN-LMF similarity is symmetric. Keep the pilot's direction explicit.
            subtype = "head_to_satellite" if incoming else "satellite_to_head"
        child(node, node.tag + "Relation", target=target, relType="other" if kind in CUSTOM else kind,
              dc_type=subtype, dc_identifier=rel.get("claim_id") or rel.get("case_id"),
              dc_subject=rel.get("category"))


def add_card(lexicon, entries, card):
    key, pos = card["id"], card["pos"]
    claims = {r["claim_id"] for r in card.get("review", {}).get("claim_restrictions", [])}
    # An English structural reference on an adjective is not an ILI assertion.
    ili = next((a["identifier"] for a in card.get("alignments", [])
                if a["resource"] == "ili" and a["status"] == "active" and not a["restricted"]
                and a["identifier"] == card.get("ili")), "")
    status = "held" if card["held"] else "needs_review" if card["needs_review"] else "research"
    synset = ET.Element("Synset", id=key, partOfSpeech=pos, ili=ili, status=status)
    synset.set("dc:source", f"{SITE}/concept/{key}")
    if card.get("lexicalized") is not None:
        synset.set("lexicalized", str(card["lexicalized"]).lower())
    definitions = {d["source_sense_id"]: d for d in card.get("definitions", [])}
    senses = {}
    for reading in card["members"] if pos == "n" else card["readings"]:
        sid = reading["id"]
        original = reading.get("lexical_entry_id") or reading.get("entry_id")
        eid = xml_id("e", original or "ukadj-e-" + sid)
        if eid not in entries:
            entries[eid] = child(lexicon, "LexicalEntry", id=eid, dc_identifier=original)
            lemma = child(entries[eid], "Lemma", writtenForm=reading["lemma"], partOfSpeech=pos)
            if reading.get("aspect"):
                child(lemma, "Tag", category="aspect").text = reading["aspect"]
        elif entries[eid][0].get("writtenForm") != reading["lemma"]:
            raise ValueError(f"Inconsistent lemma for {original}")
        gloss = definitions.get(sid, {})
        restricted = f"membership:sense:{sid}" in claims or f"definition:{gloss.get('id')}" in claims
        sources = [e["url"] for e in reading.get("evidence", []) if e.get("url")]
        adverb = reading.get("adverb") or {}
        source = sources[0] if sources else None
        if adverb.get("scope") == "editorial_adverb":
            source = f"{SITE}/concept/{key}"
        corroboration = adverb.get("corroboration") or {}
        sense = child(entries[eid], "Sense", id=xml_id("s", sid), synset=key, dc_identifier=sid,
                      status="restricted" if restricted else reading.get("status"),
                      dc_description=reading.get("definition") or gloss.get("text"),
                      dc_source=source, dc_relation=corroboration.get("url"), dc_subject=reading.get("domain"))
        if reading.get("lexicalized") is not None:
            sense.set("lexicalized", str(reading["lexicalized"]).lower())
        senses[sid] = sense
    if senses:
        synset.set("members", " ".join(s.attrib["id"] for s in senses.values()))
    # Keep the site's main definition first. Sense-specific wording is on each Sense.
    primary = definitions.get(None, {})
    child(synset, "Definition", language="uk",
          status="restricted" if f"definition:{primary.get('id')}" in claims else None).text = card["definition"]
    add_relations(card, synset, senses)
    for item in card.get("examples", []):
        node = senses[item["sense_id"]] if item["sense_id"] else synset
        child(node, "Example", language=item["language"], dc_type=item["origin"],
              dc_source=item["url"] or item["source"], dc_creator=item["attribution"],
              dc_identifier=item["source_id"]).text = item["text"]
    for reading in card.get("readings", []):
        add_examples(senses[reading["id"]], reading)
    return synset


def export(source, target, version):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", version):
        raise ValueError("Provide a version such as 2026-12-13")
    root = ET.Element("LexicalResource", {"xmlns:dc": DC})
    lexicon = ET.SubElement(root, "Lexicon", id="slovko", label="Словко · Ukrainian WordNet",
                            language="uk", version=version, email="", url=SITE + "/",
                            license="urn:slovko:license:unassigned", status="research")
    lexicon.set("dc:rights", SITE + "/data-license")
    lexicon.set("dc:creator", "Dmytro Chaplynskyi")
    entries = {}
    with source.open(encoding="utf-8") as stream:
        synsets = [add_card(lexicon, entries, json.loads(line)) for line in stream]
    lexicon.extend(synsets)
    ids = {}
    for node in root.iter():
        if identifier := node.get("id"):
            if identifier in ids or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.-]*", identifier):
                raise ValueError(f"Invalid or duplicate ID {identifier}")
            ids[identifier] = node.tag
    if not entries:
        raise ValueError("No lexical entries")
    for tag in ("Synset", "Sense"):
        for rel in root.iter(tag + "Relation"):
            if ids.get(rel.get("target")) != tag:
                raise ValueError(f"Invalid {tag} target {rel.get('target')}")
    ET.indent(root)
    with target.open("xb") as stream:
        stream.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE LexicalResource SYSTEM "{DTD}">\n'.encode())
        ET.ElementTree(root).write(stream, encoding="utf-8")
        stream.write(b"\n")
    return len(synsets), sum(1 for _ in root.iter("Sense"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cards", type=Path)
    parser.add_argument("xml", type=Path)
    parser.add_argument("--version", required=True)
    args = parser.parse_args()
    total, senses = export(args.cards, args.xml, args.version)
    print(f"slovko:{args.version} — {total} synsets, {senses} senses")
