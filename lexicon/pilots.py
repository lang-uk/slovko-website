"""Project the frozen research collections into the shared search index."""
import json
from collections import Counter, defaultdict

from .models import Synset, SynsetDetail
from .resources import source_link, web_url
from .search import index_fields
from .sources import check_file, read_json

EXPORTS = {
    "v": ("verb5000_20261215", "f410273c899130efac58ba2b1d2c9e939ad347bd10a75badf730fbbe47f0eda4"),
    "a": ("adj5000_20261215", "ea560e8e15766dcf08240040be8285429f5e347c9ff10e9e588683e90a170218"),
    "r": ("adv5000_finish_20261221", "3cdae58329c714466e74f9921a0142a89cbc640dc7a8f207dddf108b088c7b20"),
}


def read_inputs(root, pos):
    folder, manifest_digest = EXPORTS[pos]
    exports = root / folder / "exports"
    manifest = read_json(exports / "manifest.json", manifest_digest)
    files = {}
    if pos == "r":
        review_files = ["accepted.jsonl"]
        while (parent := "baseline/" + review_files[-1]) in manifest["files"]:
            review_files.append(parent)
        names = ["graph.jsonl", "evidence.jsonl", *review_files]
        inputs = {name: manifest["files"][name] for name in names}
    else:
        inputs = manifest["website_inputs"]
    for name, digest in inputs.items():
        path = check_file(exports / name, digest)
        with path.open(encoding="utf-8") as stream:
            files[name] = [json.loads(line) for line in stream] if name.endswith(".jsonl") else json.load(stream)
    if pos == "r":
        # Earlier reviews establish the left/right order of an existing pair.
        reviews = [row for name in reversed(review_files) for row in files[name]]
        published = {row["id"] for row in reviews}
        files["vote_candidates"] = {}
        for review_file in review_files:
            # Resolve an unpublished target in the same batch as the vote that named it.
            targets = {v["target"] for row in files[review_file] for v in row["relation_votes"].values() if v["target"]}
            unpublished = targets - published
            if not unpublished:
                continue
            name = review_file.removesuffix("accepted.jsonl") + "candidates.jsonl"
            inputs[name] = manifest["files"][name]
            with check_file(exports / name, inputs[name]).open(encoding="utf-8") as stream:
                candidates = [row for row in map(json.loads, stream) if row["id"] in unpublished]
            if len(candidates) != len(unpublished) or {row["id"] for row in candidates} != unpublished:
                raise ValueError("Missing or repeated adverb vote candidate")
            for candidate in candidates:
                item = {"id": candidate["id"], "lemma": candidate["lemma"]}
                if files["vote_candidates"].setdefault(item["id"], item) != item:
                    raise ValueError("Conflicting adverb vote candidate")
        files["accepted.jsonl"] = reviews
    return files, manifest, {"manifest.json": manifest_digest, **inputs}


def citation(source, key, line, selector, text):
    source = {"sum16": "sum", "wik": "ukwikt", "mphdict_synsets": "mph", "poluha": "pol"}.get(source, source)
    url, _ = source_link(source, str(next(iter(key.values()))))
    return {"source": source, "key": key, "line": line, "selector": selector, "text": text, "url": url}


def endpoint(concept_id, reading):
    return {"concept_id": concept_id, "sense_id": reading["id"], "lemma": reading["lemma"]}


def example_source(anchor, sense):
    witness = anchor["example_source"]
    url = web_url(witness["url"])
    if not url or witness["selector"] != anchor["example_selector"]:
        raise ValueError(f"Invalid independent example source for {sense}")
    ref = {**witness, "url": url}
    example = anchor["example"]
    if example.get("work"):
        ref.update(author=example["author"], title=example["work"], date=example.get("date"))
    return ref


def lexical_cards(files):
    rows = files["graph.jsonl"]
    entries = {row["sense"]: row for row in rows if row["kind"] == "entry"}
    evidence = {row["id"]: row for row in files["evidence.jsonl"]}
    by_evidence = {row["evidence"]: endpoint(row["synset"], {"id": row["sense"], "lemma": row["lemma"]})
                   for row in entries.values()}
    cards = {}
    for node in rows:
        if node["kind"] != "synset":
            continue
        readings = []
        for sense in node["members"]:
            entry = entries[sense]
            record = evidence[entry["evidence"]]
            anchor = record["anchor"]
            ref = citation(anchor["source"], {"id": anchor["id"]}, anchor["line"], anchor["selector"], anchor["definition"])
            if anchor["source"] == "sum11":
                # The TSV row identifies the evidence. Its public lookup uses the headword.
                ref["url"] = web_url(anchor["url"])
            if anchor.get("scope") == "adverb_registration_only":
                # The grammatical record attests the part of speech, not the editorial gloss.
                if anchor["definition"] is not None or record.get("scope") != "editorial_adverb":
                    raise ValueError(f"Unexpected grammatical evidence for {sense}")
                ref["key"]["lemma"] = anchor["lemma"]
                if anchor["source"] in ("vesum", "vesum_base"):
                    ref["url"], _ = source_link("vesum", anchor["lemma"])
                elif anchor["source"] == "grammar":
                    ref["url"] = "https://github.com/LinguisticAndInformationSystems/mphdict"
                else:
                    raise ValueError(f"Unknown grammatical source for {sense}")
            example = anchor.get("example")
            if example:
                ref["example"] = example.get("ex_text") or example["text"]
                ref["attribution"] = example.get("ex_src") or " · ".join([example["author"], example["title"]])
                ref["example_selector"] = anchor["example_selector"]
                ref["example_provenance"] = "attested"
                if anchor.get("example_source"):
                    ref["example_source"] = example_source(anchor, sense)
            refs = [ref]
            if target := anchor.get("synonym_reference"):
                target_ref = citation(target["source"], {"id": target["id"], "lemma": target["lemma"]},
                                      target["line"], target["selector"], target["definition"])
                target_ref["url"] = web_url(target["url"])
                refs.append(target_ref)
            readings.append({
                "id": sense, "entry_id": entry["id"], "lemma": entry["lemma"], "definition": entry["definition"],
                **({"aspect": entry["aspect"]} if "aspect" in entry else {}), "domain": entry["domain"], "evidence": refs,
                "grammar": record["grammar"], "corpus": record["corpus"],
                "source_sense_number": None if anchor["source"] == "mphdict_synsets" else anchor.get("sense_id"),
                "constructed_examples": record.get("constructed_examples", []),
            })
        cards[node["id"]] = {"definition": node["definition"], "readings": readings}
    return cards, by_evidence


def verb_graph(files):
    cards, by_evidence = lexical_cards(files)
    supplementary = defaultdict(list)
    for row in files["supplementary-evidence.jsonl"]:
        ref = citation(row["source"], {"id": row["id"]}, row["line"], row["selector"], None)
        supplementary[row["request"]].append({**ref, "value": row["value"], "role": row["role"]})

    cases = {}
    for row in files["decisions.jsonl"]:
        case_id = row["request"]
        cases[case_id] = {
            "id": case_id, "status": row["status"], "classification": row["outcome"],
            "tested_relation": row.get("tested_relation"),
            "left": by_evidence[row["source"]], "right": by_evidence[row["target"]],
            "review_note": row["review_b"]["rationale"], "resolution": row["resolution"],
            "evidence": supplementary[case_id],
        }
        if "left" in row:
            # The reviewers' left/right order can differ from the accepted edge direction.
            cases[case_id]["verb_review"] = {
                "left": by_evidence[row["left"]], "right": by_evidence[row["right"]],
                "review_a": row["review_a"], "review_b": row["review_b"], "aspect_check": row.get("aspect_check"),
            }

    edges = defaultdict(list)
    for row in files["graph.jsonl"]:
        origin = row["id"] if row["kind"] == "synset" else row["synset"]
        for rel in row["relations"]:
            case = cases[rel["request"]]
            left, right = case["left"], case["right"]
            if origin == right["concept_id"]:
                left, right = right, left
            expected = right["concept_id"] if row["kind"] == "synset" else right["sense_id"]
            if case["status"] != "accepted" or origin != left["concept_id"] or rel["target"] != expected:
                raise ValueError(f"Inconsistent verb relation {rel['request']}")
            edges[origin].append({
                "case_id": case["id"], "category": rel["category"], "type": rel["relation"],
                "direction": "outgoing", "local_sense": left["sense_id"], "other": right,
            })
    return cards, edges, cases


def adjective_graph(files):
    graph = files["results/graph.json"]
    evidence = files["inputs/evidence.json"]["readings"]
    reference = files["inputs/reference.json"]["nodes"]
    ends, cards = {}, {}
    for slug, node in graph["nodes"].items():
        source = evidence[slug]
        refs = [
            {**citation(r["source"], r["key"], r["line"], r["selector"], r["text"]),
             **{k: r[k] for k in ("example", "attribution", "example_selector", "example_provenance") if k in r}}
            for r in source["refs"]
        ]
        reading = {"id": slug, "lemma": source["lemma"], "definition": source.get("gloss_uk", refs[0]["text"]),
                   "evidence": refs, **{k: source[k] for k in ("source_sense_number", "constructed_examples",
                                                              "domain", "grammar", "corpus") if k in source}}
        ref = reference.get(slug)
        if node["pwn_id"]:
            if not ref or ref["id"] != node["pwn_id"]:
                raise ValueError(f"Inconsistent adjective reference {slug}")
            reading["reference"] = {k: ref[k] for k in ("id", "ili", "lemmas", "definition")}
        key = "ukadj-" + slug
        ends[slug] = endpoint(key, reading)
        cards[key] = {"definition": reading["definition"], "readings": [reading]}
    cases = {}
    for row in [*files["results/decisions.json"], *files["results/holds.json"]]:
        outcome = row["classification"]
        cases[row["id"]] = {
            "id": row["id"], "status": {"hold": "pending", "separate": "separate"}.get(outcome, "accepted"),
            "classification": outcome, "left": ends[row["left"]], "right": ends[row["right"]],
            "reason": row["reason"], "probe": row["probe"], "domain": row["cluster"],
        }
    edges = defaultdict(list)
    for row in graph["edges"]:
        case = cases[row["case"]]
        left, right = ends[row["source"]], ends[row["target"]]
        if case["status"] != "accepted" or case["left"] != left or case["right"] != right:
            raise ValueError(f"Inconsistent adjective relation {case['id']}")
        for local, other, direction in ((left, right, "outgoing"), (right, left, "incoming")):
            edges[local["concept_id"]].append({
                "case_id": case["id"], "category": "adjective", "type": row["type"],
                "direction": direction, "local_sense": local["sense_id"], "other": other,
            })
    return cards, edges, cases


def adverb_pair(left_id, right_id, kind):
    first, second = sorted((left_id, right_id))
    return f"{first}.{kind}.{second}"


def adverb_graph(files):
    cards, ends = lexical_cards(files)
    evidence = {row["id"]: row for row in files["evidence.jsonl"]}
    by_sense = {end["sense_id"]: key for key, end in ends.items()}
    accepted = files["accepted.jsonl"]
    if len(accepted) != len(ends) or {row["id"] for row in accepted} != ends.keys():
        raise ValueError("Expected exactly one accepted review per adverb reading")
    cases = {}
    for row in accepted:
        key = row["id"]
        source = evidence[key]
        local = ends[key]
        reading, = cards[local["concept_id"]]["readings"]
        if row["relation"] and row["relation"]["target"] not in ends:
            raise ValueError(f"Accepted adverb relation has no published target for {key}")
        votes = {}
        for reviewer, vote in row["relation_votes"].items():
            target, kind = vote["target"], vote["type"]
            if target is not None and target not in ends:
                votes[reviewer] = {**vote, "target": None, "candidate_target": files["vote_candidates"][target]}
                continue
            votes[reviewer] = {**vote, "target": ends[target] if target else None}
            if target is None:
                continue
            pair = adverb_pair(key, target, kind)
            if pair not in cases:
                cases[pair] = {"id": pair, "status": "pending", "classification": kind, "tested_relation": kind,
                               "left": local, "right": ends[target]}
            if row["relation"] == {"target": target, "type": kind}:
                cases[pair]["status"] = "accepted"
        reading["adverb"] = {
            **{field: source[field] for field in ("sense_selector", "homonym", "usage_labels", "ambiguity", "derivation")},
            **{field: source[field] for field in ("scope", "supporting_adjective") if field in source},
            "sum_pos": source.get("sum_pos", ""),
            "dictionary_pos": source.get("dictionary_pos"),
            "review_rationales": {"a": row["rationale_a"], "b": row["rationale_b"]}, "relation_votes": votes,
        }
        if source.get("scope") == "editorial_adverb":
            # Retain the second reference without reproducing another passage.
            other = source["corroboration"]
            reading["adverb"]["corroboration"] = {
                **example_source(other, reading["id"]), "attribution": other["example"]["ex_src"],
            }

    edges = defaultdict(list)
    seen = set()
    for entry in files["graph.jsonl"]:
        if entry["kind"] != "entry":
            continue
        key = entry["evidence"]
        for link in entry["relations"]:
            target, kind = by_sense[link["target"]], link["relation"]
            pair = adverb_pair(key, target, kind)
            if cases[pair]["status"] != "accepted" or (pair, key) in seen:
                raise ValueError(f"Inconsistent adverb relation {pair}")
            seen.add((pair, key))
            edges[entry["synset"]].append({"case_id": pair, "category": "adverb", "type": kind,
                                           "direction": "outgoing", "local_sense": entry["sense"], "other": ends[target]})
    if len(seen) != 2 * sum(c["status"] == "accepted" for c in cases.values()):
        raise ValueError("Accepted adverb relations must occur on both senses")
    return cards, edges, cases


def project_pilots(root):
    summaries, details, pilots = [], [], []
    for pos, project in (("v", verb_graph), ("a", adjective_graph), ("r", adverb_graph)):
        files, manifest, digests = read_inputs(root, pos)
        revision = manifest["revision"]
        cards, edges, cases = project(files)
        senses = sum(len(c["readings"]) for c in cards.values())
        if (len(cards), senses) != (manifest["concepts"], manifest["senses"]):
            raise ValueError(f"Projected inventory disagrees with {revision}")
        tested = defaultdict(list)
        for case in cases.values():
            for key in {case["left"]["concept_id"], case["right"]["concept_id"]}:
                tested[key].append(case)
        counts = Counter(case["status"] for case in cases.values())
        pilots.append({
            "pos": pos, "revision": revision, "concepts": len(cards),
            "senses": senses, "decisions": counts, "review": "model_reviewed",
            "source_sha256": digests,
        })
        for key, card in cards.items():
            readings = card["readings"]
            lemmas = [r["lemma"] for r in readings]
            terms = [card["definition"]]
            for reading in readings:
                terms.extend([reading["id"], reading["definition"], reading.get("entry_id", "")])
                terms.extend(e["text"] for e in reading["evidence"] if e["text"] is not None)
                if ref := reading.get("reference"):
                    terms.extend([ref["id"], ref["ili"]])
            summaries.append(Synset(
                id=key, pos=pos, label=lemmas[0], label_kind="lemma", lemmas=lemmas,
                definition=card["definition"], connected=None, held=False,
                needs_review=any(c["status"] == "pending" for c in tested[key]),
                **index_fields(key, lemmas[0], lemmas, terms),
            ))
            payload = {"pos": pos, "revision": revision, "readings": readings, "relations": edges[key],
                       "decisions": tested[key], "parents": [], "children": [], "root_path": []}
            for edge in edges[key]:
                if edge["type"] in {"hypernym", "hyponym"}:
                    field = "parents" if edge["type"] == "hypernym" else "children"
                    other = edge["other"]["concept_id"]
                    payload[field].append({"id": other, "label": cards[other]["readings"][0]["lemma"],
                                           "label_kind": "lemma", "restricted": False})
            details.append(SynsetDetail(synset_id=key, payload=payload))
    return summaries, details, pilots
