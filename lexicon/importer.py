"""Build a lossless lexical inventory plus a small search index for one frozen release."""
import json
from collections import Counter, defaultdict

from django.db import transaction

from .graph import HIERARCHY, navigation
from .models import Release, Synset, SynsetDetail
from .pilots import project_pilots
from .resources import ResourceIndex, build_evidence, source_link, web_url
from .search import UK_ORDER, index_fields, normalize
from .sources import FINAL, MANIFEST, csv_rows, frozen_inputs, take


def editorial_note(value):
    if value and any(marker in value for marker in ("/home/", "/tmp/", "response_file", "request_body")):
        return None
    return value


def example(row):
    provenance = row.get("provenance") or {}
    attribution = provenance.get("attribution")
    if isinstance(attribution, str):
        try:
            attribution = json.loads(attribution)
        except ValueError:
            pass
    url = web_url(provenance.get("url"))
    if isinstance(attribution, dict):
        url = url or web_url(attribution.get("url")) or web_url(attribution.get("uri"))
        names = [attribution.get(k) for k in ("author", "work", "ex_src", "title", "translator", "date", "source")]
        attribution = " · ".join(str(name) for name in names if name) or None
    source_id = provenance.get("source_id")
    fallback, _ = source_link(row["source"], str(source_id or ""))
    return {**take(row, "id language origin source sense_id synset_id text"),
            "source_id": source_id, "attribution": editorial_note(attribution), "url": url or fallback}


def member(row):
    entry = row["lexical_entry"]
    return {
        **take(row, "id lexical_entry_id sense_number status lexicalized lexicalization_status confidence_score"),
        "lemma": entry["lemma"], "pos": entry["pos"], "labels": row["labels"] or [],
        "entry_status": entry["status"], "note": editorial_note(row["note"]),
    }


def review_details(node, selection, assessments, restrictions):
    key = node["id"]
    hold = selection["release_audit_holds"].get(key, [])
    if isinstance(hold, dict):
        hold = [take(hold, "reason dimensions")]
    else:
        hold = [take(item, "reason verdict") for item in hold]
    return {
        "status": node["status"], "holds": hold, "assessments": assessments.get(key, []),
        "claim_restrictions": restrictions.get(key, []),
        "scoped_restrictions": selection["scoped_restrictions"].get(key, {}),
    }


def collect_assessments(report):
    assessments = {}
    for task in report["selected_assessments"]:
        for item in task["assessment"]["nodes"]:
            assessments[item["node_id"]] = [{
                **take(dimension, "dimension verdict rationale"),
                "claims": [take(c, "claim_id verdict rationale") for c in dimension["claims"]],
            } for dimension in item["dimensions"]]
    return assessments


def relations(nodes, senses, restrictions):
    edges = []
    seen = set()
    for node in nodes:
        for kind in ("synset", "sense"):
            for rel in node[kind + "_relations"]:
                claim = f"{kind}_relation:{rel['id']}"
                if claim in seen or rel["status"] == "superseded":
                    raise ValueError(f"Invalid active relation {claim}")
                seen.add(claim)
                source_sense = rel.get("source_sense_id")
                target_sense = rel.get("target_sense_id")
                source = senses[source_sense][0] if source_sense else rel["source_synset_id"]
                target = senses[target_sense][0] if target_sense else rel["target_synset_id"]
                edges.append({
                    **take(rel, "id status confidence_score note"), "claim_id": claim, "type": rel["rel_type"],
                    "kind": kind, "restricted": claim in restrictions, "source_id": source, "target_id": target,
                    "source_sense": source_sense, "target_sense": target_sense,
                    "source_lemma": senses[source_sense][1] if source_sense else None,
                    "target_lemma": senses[target_sense][1] if target_sense else None,
                })
    return edges


def pending_relations(exports):
    pending = defaultdict(list)
    for row in csv_rows(exports / "csv/ukwn_pending_relations.csv"):
        if row["resolution_state"] == "pending":
            pending[row["source_synset_id"]].append({
                **take(row, "kind rel_type source_sense_id target_pwn_id target_synset_id target_sense_id "
                            "target_lemma target_pos target_gloss resolution_state resolution_reason note"),
                "id": int(row["id"]), "confidence_score": float(row["confidence_score"]) if row["confidence_score"] else None,
            })
    return pending


def project(exports, resources_root, pilots_root=None):
    nodes, manifest, final, audit, selection, report = frozen_inputs(exports)
    senses = {m["id"]: (n["id"], m["lexical_entry"]["lemma"]) for n in nodes for m in n["members"]}
    if len(senses) != sum(len(n["members"]) for n in nodes):
        raise ValueError("Duplicate sense ID")
    restrict = selection["claim_restrictions"]
    edges = relations(nodes, senses, restrict)
    by_node = defaultdict(list)
    restricted_pairs = set()
    for edge in edges:
        src, dst = edge["source_id"], edge["target_id"]
        by_node[src].append((edge, dst, "outgoing"))
        if src != dst:
            by_node[dst].append((edge, src, "incoming"))
        if edge["type"] in HIERARCHY and edge["restricted"]:
            restricted_pairs.add(frozenset((src, dst)))
    ids = {n["id"] for n in nodes}
    if by_node.keys() - ids:
        raise ValueError("Dangling relation endpoint")
    parents, children, paths = navigation(ids, edges, audit["navigation"])
    terms, refs = {}, {}
    for node in nodes:
        definitions = node["definitions"]
        gloss = next((d["text"] for d in definitions if d["language"] == "uk" and not d["source_sense_id"]), definitions[0]["text"])
        lemmas = [m["lexical_entry"]["lemma"] for m in node["members"]]
        key = node["id"]
        terms[key] = (gloss, lemmas)
        refs[key] = {"id": key, "label": lemmas[0] if lemmas else gloss, "label_kind": "lemma" if lemmas else "description"}
    evidence = build_evidence(csv_rows(exports / "csv/ukwn_evidence_links.csv"))
    pending = pending_relations(exports)
    assessments = collect_assessments(report)
    restrictions = defaultdict(list)
    for claim, notes in restrict.items():
        for note in notes:
            restrictions[note["node_id"]].append({**take(note, "dimension verdict rationale"), "claim_id": claim})
    pilot_summaries, pilot_details, pilots = project_pilots(pilots_root) if pilots_root is not None else ([], [], [])
    resource = ResourceIndex.load(resources_root, nodes, [d.payload for d in pilot_details])
    for summary, detail in zip(pilot_summaries, pilot_details, strict=True):
        card = detail.payload
        card["dictionary_entries"] = resource.dictionary_entries(summary.lemmas, summary.pos)
        for reading in card["readings"]:
            if reference := reading.get("reference"):
                wikidata = {}
                resource.add_pwn_wikidata(wikidata, reference["id"], reference["ili"])
                records = resource.related_records(reference["ili"], wikidata)
                reference["related_records"] = records
                if records:
                    summary.search_text += " " + normalize(" ".join(r["identifier"] for r in records))
    summaries, details = [], []
    entries = set()
    link_counts = Counter()
    dictionary_counts = Counter()
    stats = Counter(nodes=len(nodes), connected=len(paths), disconnected=len(nodes) - len(paths),
                    members=len(senses), synset_relations=sum(e["kind"] == "synset" for e in edges),
                    sense_relations=sum(e["kind"] == "sense" for e in edges))
    for node in nodes:
        key = node["id"]
        definition, lemmas = terms[key]
        members = [member(m) for m in node["members"]]
        entries.update(m["lexical_entry_id"] for m in members)
        review = review_details(node, selection, assessments, restrictions)
        held = bool(review["holds"])
        alignments = resource.alignments(node, restrict)
        link_counts.update({link["resource"] for link in alignments})
        dictionary = resource.dictionary_entries(lemmas, "n")
        dictionary_counts.update({entry["source"] for entry in dictionary})
        needs_review = bool(held or restrictions[key] or node["status"] != "reviewed" or
                            any(m["status"] != "reviewed" for m in members) or
                            any(a["status"] == "needs_scope_review" for a in alignments))
        examples = [example(e) for e in node["examples"]]
        definitions = [take(d, "id language text source_sense_id confidence_score") for d in node["definitions"]]
        stats.update(with_members=int(bool(lemmas)), without_members=int(not lemmas), held=int(held),
                     needs_review=int(needs_review), definitions=len(definitions), examples=len(examples),
                     pending_relations=len(pending[key]), evidence_records=len(evidence[key]))
        path = paths.get(key, [])
        summary = Synset(
            **refs[key], definition=definition, lemmas=lemmas, connected=bool(path),
            held=held, needs_review=needs_review, depth=len(path) - 1 if path else None,
            **index_fields(key, refs[key]["label"], lemmas,
                           [*(d["text"] for d in definitions), *(a["identifier"] for a in alignments)]),
        )
        summaries.append(summary)

        def neighbors(ids):
            return [{**refs[other], "restricted": frozenset((key, other)) in restricted_pairs}
                    for other in sorted(ids, key=lambda i: (normalize(refs[i]["label"]).translate(UK_ORDER), i))]

        details.append(SynsetDetail(synset_id=key, payload={
            **take(node, "pos node_role lexicalized lexicalization_status artificial version confidence_score ili"),
            "note": editorial_note(node["note"]), "revision": manifest["revision"],
            "members": members, "definitions": definitions, "examples": examples, "review": review,
            "parents": neighbors(parents[key]), "children": neighbors(children[key]),
            "root_path": [refs[i] for i in path],
            "relations": [{**edge, "other": refs[other], "direction": direction} for edge, other, direction in by_node[key]],
            "pending_relations": pending[key], "alignments": alignments, "dictionary_entries": dictionary,
            "evidence": evidence[key],
        }))
    stats["entries"] = len(entries)
    if (stats["nodes"], stats["connected"], stats["disconnected"]) != (3500, 3125, 375):
        raise ValueError("Coverage differs from the independently verified release")
    counts = final["exports"]["xml"]
    for metric, expected in (("members", "senses"), ("entries", "entries"), ("definitions", "definitions"), ("examples", "examples")):
        if stats[metric] != counts[expected]:
            raise ValueError(f"Lexical inventory mismatch: {metric}")
    metadata = {
        "revision": manifest["revision"], "exported_at": manifest["at"], "verified_at": final["verified_at"],
        "manifest_sha256": MANIFEST, "verification_sha256": FINAL, "resource_sha256": resource.versions,
        "expert_gold": manifest["expert_gold"], "rights_review": manifest["rights_review"],
        "root": refs[audit["navigation"]["root"]], "stats": dict(stats), "pilots": pilots,
        "resource_coverage": dict(link_counts), "dictionary_coverage": dict(dictionary_counts),
    }
    return summaries + pilot_summaries, details + pilot_details, metadata


def import_release(exports, resources_root=None, pilots_root=None):
    summaries, details, metadata = project(exports, resources_root, pilots_root)
    # Readers see one complete projection, including during a repeat import.
    with transaction.atomic():
        SynsetDetail.objects.all().delete()
        Synset.objects.all().delete()
        Release.objects.all().delete()
        Synset.objects.bulk_create(summaries, batch_size=100)
        SynsetDetail.objects.bulk_create(details, batch_size=100)
        Release.objects.create(revision=metadata["revision"], metadata=metadata)
    return metadata
