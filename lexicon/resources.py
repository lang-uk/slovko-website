"""Version-specific external references. Dictionary headword matches carry no sense claim."""
import bz2
import hashlib
import json
import re
from collections import defaultdict
from urllib.parse import quote, urlencode, urlsplit

import yaml

from .search import normalize
from .sources import check_file, take

PWN_RELEASE = "https://github.com/omwn/omw-data/releases/tag/v1.4"
ULIF = "https://lcorp.ulif.org.ua/dictua/"
INPUTS = {
    "pwn": ("sources/pwn/parsed/pwn_synsets.jsonl", "dd6a0defc30e5de23ed74484d686e0a2f0d416addee2f9dafadd1c270f31a941"),
    "wikidata": ("sources/pwn/parsed/pwn_wikidata_mappings.jsonl", "47a55ade170fc9b19fe71b5cfa415aeab217450edb002ebadf8db61d1f8654b1"),
    "sum": ("sources/sum/parsed/sum_16.jsonlines.bz2", "7e2bb83de24e193a939a21e2b90b87e191c8cf547e22e5ff9a9f5921185b3ec4"),
    "ulif": ("sources/ulif/parsed/ulif_full.jsonl.bz2", "c1ac8864d9f7d4c3285efb249891ac243d59917b297284c0806d9ca1a920addd"),
    "vesum": ("sources/vesum/parsed/vesum.jsonl.bz2", "54c5f1e23679df7c1ad2d97aa60da15e0116eba8d5b8470eeb1c1b19aabd55be"),
}
OEWN_HASH = "cd8bd8990d5686eef37742adc2fb2b7a0eda5c1dbccafb5383d4a0c7e4ce5fae"
OEWN_ADJ_HASH = "ad5a6e3cfee8b3d50c896e6bd9a6fd6882de8e11fc72bb02012ebe5e17f1d6e2"
DICTIONARY_POS = {"n": "noun", "v": "verb", "a": "adj", "r": "adv"}


def web_url(value):
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme in ("http", "https") and parts.hostname and not parts.username and not parts.password:
            return value
    except ValueError:
        pass
    return None


def source_link(source, key):
    if not key:
        return None, None
    direct = web_url(key)
    if direct:
        return direct, "record"
    if source == "sum" and key.isdecimal():
        return "https://sum20ua.com/Entry/index?wordid=" + key, "record"
    if source == "wikidata" and re.fullmatch(r"Q[1-9]\d*", key):
        return "https://www.wikidata.org/wiki/" + key, "record"
    lemma = key.rsplit("_", 1)[0]
    if source == "vesum":
        return "https://vesum.nlp.net.ua/?" + urlencode({"w": lemma}), "lookup"
    if source == "ulif":
        return ULIF, "resource"
    if source == "ukwikt" and lemma:
        return "https://uk.wiktionary.org/wiki/" + quote(lemma, safe=""), "lookup"
    if source == "pwn":
        return PWN_RELEASE, "resource"
    return None, None


def build_evidence(rows):
    evidence = defaultdict(list)
    for row in rows:
        url, kind = source_link(row["source_name"], row["source_key"])
        excerpt = json.loads(row["excerpt"])
        evidence[row["entity_id"]].append({
            **take(row, "source_name source_key source_table source_record_id source_resolution role"),
            "id": int(row["id"]), "field": excerpt.get("field"), "detail": excerpt.get("detail"),
            "url": url, "link_kind": kind,
        })
    return evidence


class ResourceIndex:
    def __init__(self):
        self.pwn = {}
        self.oewn = defaultdict(list)
        self.wikidata = defaultdict(list)
        self.dictionary = defaultdict(list)
        self.versions = {}

    @classmethod
    def load(cls, root, nodes, pilot_cards=()):
        index = cls()
        if root is None:
            return index
        paths = {name: check_file(root / path, digest) for name, (path, digest) in INPUTS.items()}
        index.versions = {name: digest for name, (_, digest) in INPUTS.items()}
        pwn_ids = {ref["ref_value"] for node in nodes for ref in node["cross_refs"]}
        ilis = {node["ili"] for node in nodes if node["ili"]}
        wanted = {(normalize(m["lexical_entry"]["lemma"]), "noun") for n in nodes for m in n["members"]}
        for card in pilot_cards:
            for reading in card["readings"]:
                wanted.add((normalize(reading["lemma"]), DICTIONARY_POS[card["pos"]]))
                if ref := reading.get("reference"):
                    pwn_ids.add(ref["id"])
                    ilis.add(ref["ili"])
        with paths["pwn"].open(encoding="utf-8") as stream:
            for line in stream:
                pwn = json.loads(line)
                if pwn["id"] in pwn_ids:
                    index.pwn[pwn["id"]] = pwn
        # YAML IDs belong to OEWN. Only an explicit ILI relates the two releases.
        wanted_ilis = ilis | {p.get("ili") for p in index.pwn.values()}
        index.load_oewn(root, "noun", "oewn", OEWN_HASH, wanted_ilis)
        if pilot_cards:
            index.load_oewn(root, "adj", "oewn_adjectives", OEWN_ADJ_HASH, wanted_ilis)
        with paths["wikidata"].open(encoding="utf-8") as stream:
            for line in stream:
                item = json.loads(line)
                if item.get("ili") in ilis:
                    index.wikidata[item["ili"]].append(item)
                key = "omw-en31-" + item.get("pwn_id", "")
                if key in pwn_ids:
                    index.wikidata[key].append(item)
        lemmas = {lemma for lemma, _ in wanted}
        for name in ("sum", "vesum", "ulif"):
            with bz2.open(paths[name], "rt", encoding="utf-8") as stream:
                for line in stream:
                    entry = json.loads(line)
                    lemma = normalize(entry["lemma"])
                    pos = None if name == "sum" else entry.get("pos")
                    if lemma not in lemmas or (name != "sum" and (lemma, pos) not in wanted):
                        continue
                    key = str(entry["word_id"]) if name == "sum" else entry["lemma"] + "_" + pos
                    url, kind = source_link(name, key)
                    index.dictionary[lemma, pos].append({
                        "source": name, "key": key, "headword": entry.get("headword", entry["lemma"]),
                        "gender": entry.get("gender"), "pos": entry.get("pos"), "url": url, "link_kind": kind,
                    })
        return index

    def load_oewn(self, root, pos, name, expected_digest, wanted_ilis):
        digest = hashlib.sha256()
        for path in sorted((root / "_ext/english-wordnet/src/yaml").glob(pos + ".*.yaml")):
            source = path.read_bytes()
            digest.update(path.name.encode() + b"\0" + source)
            loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
            for key, entry in yaml.load(source, Loader=loader).items():
                if entry.get("ili") and entry["ili"] in wanted_ilis:
                    self.oewn[entry["ili"]].append({"id": "oewn-" + key, **take(entry, "members definition wikidata")})
        if digest.hexdigest() != expected_digest:
            raise ValueError(f"Unexpected Open English WordNet {pos} snapshot")
        self.versions[name] = expected_digest

    def dictionary_entries(self, lemmas, pos):
        return [
            {"lemma": lemma, **entry} for lemma in dict.fromkeys(lemmas)
            for part in (None, DICTIONARY_POS[pos]) for entry in self.dictionary[normalize(lemma), part]
        ]

    def add_pwn_wikidata(self, wiki_by_id, key, ili):
        for item in self.wikidata[key]:
            if not item.get("ili") or item["ili"] == ili:
                wiki_by_id[item["qid"]] = (item, key)

    def alignments(self, node, restrictions):
        links = []
        wiki_by_id = {}
        ili = node["ili"]
        global_hold = node["status"] == "needs_alignment_review"
        for ref in node["cross_refs"]:
            key = ref["ref_value"]
            claim = f"alignment:{ref['id']}"
            restricted = claim in restrictions
            pwn = self.pwn.get(key, {})
            # Wikidata's P8814 formatter opens the corresponding OEWN page.
            # Use that deep link only when the English entries share an ILI.
            counterpart = self.oewn.get(pwn.get("ili"), [])
            url = PWN_RELEASE
            link_kind = "resource"
            if len(counterpart) == 1:
                url = "https://en-word.net/id/" + counterpart[0]["id"]
                link_kind = "counterpart"
            links.append({
                "resource": "pwn", "identifier": key, "claim_id": claim, "via": None,
                "status": ref["resolution_status"], "restricted": restricted,
                "url": url, "link_kind": link_kind, "words": pwn.get("lemmas", []), "gloss": pwn.get("definition"),
            })
            if ref["resolution_status"] == "active" and not restricted and not global_hold:
                self.add_pwn_wikidata(wiki_by_id, key, pwn.get("ili"))
        if ili:
            claim = "alignment:ili:" + node["id"]
            restricted = claim in restrictions
            links.append({
                "resource": "ili", "identifier": ili, "claim_id": claim, "via": None,
                "status": "active", "restricted": restricted,
                "url": "https://globalwordnet.github.io/cili/" + ili, "link_kind": "record", "words": [], "gloss": None,
            })
            if restricted or global_hold:
                ili = None
        return links + self.related_records(ili, wiki_by_id)

    def related_records(self, ili, wiki_by_id):
        links = []
        if ili:
            for entry in self.oewn[ili]:
                key = entry["id"]
                links.append({
                    "resource": "oewn", "identifier": key, "via": ili, "claim_id": None,
                    "status": "derived", "restricted": False, "url": "https://en-word.net/id/" + key,
                    "link_kind": "record", "words": entry["members"], "gloss": " ".join(entry["definition"]),
                })
                qids = entry["wikidata"] or []
                if isinstance(qids, str):
                    qids = [qids]
                for qid in qids:
                    wiki_by_id.setdefault(qid, ({"qid": qid}, key))
            for item in self.wikidata[ili]:
                wiki_by_id[item["qid"]] = (item, ili)
        for qid, (item, via) in sorted(wiki_by_id.items()):
            url, kind = source_link("wikidata", qid)
            links.append({
                "resource": "wikidata", "identifier": qid, "via": via, "claim_id": None,
                "status": "derived", "restricted": False, "url": url, "link_kind": kind,
                "words": [], "gloss": None, "uk_wikipedia": item.get("uk_wikipedia"), "en_wikipedia": item.get("en_wikipedia"),
            })
        return links
