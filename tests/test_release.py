import json
import os
from graphlib import CycleError
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase

from lexicon.graph import navigation
from lexicon.importer import import_release
from lexicon.models import Release, Synset
from lexicon.resources import source_link, web_url
from lexicon.schemas import Detail
from lexicon.search import SUMMARY_FIELDS, normalize

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "slovko"
SOURCE = Path(os.environ.get("SLOVKO_ROOT", DEFAULT_ROOT))
EXPORTS = Path(os.environ.get("SLOVKO_EXPORTS", SOURCE / "experiments/expansion/campaigns/accepted3500-astra-20261125/exports"))
ROOT = "ukwn-00001740-n"
BASE = "/api/v1"


class DemoSemanticsTests(SimpleTestCase):
    def test_ukrainian_normalization(self):
        self.assertEqual(normalize("  ОБ’Є́КТ  "), "об'єкт")
        self.assertNotEqual(normalize("ґрати"), normalize("грати"))
        self.assertNotEqual(normalize("їжак"), normalize("іжак"))

    def test_diamond_inverse_and_island(self):
        def edge(src, dst, kind):
            return {"source_id": src, "target_id": dst, "type": kind}
        edges = [
            edge("r", "a", "hyponym"), edge("b", "r", "hypernym"),
            edge("c", "a", "instance_hypernym"), edge("b", "c", "instance_hyponym"),
            edge("i", "j", "hyponym"), edge("j", "r", "near_synonym"),
        ]
        audit = {"root": "r", "connected_ids": ["r", "a", "b", "c"], "normalized_edges": 5}
        parents, children, paths = navigation("rabcij", edges, audit)
        self.assertEqual(parents["c"], {"a", "b"})
        self.assertEqual(children["i"], {"j"})
        self.assertEqual(paths["c"], ["r", "a", "c"])
        self.assertNotIn("j", paths)
        # A cycle outside the primary tree must also stop import.
        with self.assertRaises(CycleError):
            navigation("rabcij", edges + [edge("j", "i", "hyponym")], audit)

    def test_record_lookup_and_dictionary_home_have_different_semantics(self):
        self.assertEqual(source_link("sum", "114"), ("https://sum20ua.com/Entry/index?wordid=114", "record"))
        self.assertEqual(source_link("vesum", "сон_noun")[1], "lookup")
        self.assertEqual(source_link("ulif", "сон_noun")[1], "resource")
        self.assertIsNone(web_url("file:///tmp/example"))


class ReleaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Use a new Django test DB. A missing release is a setup error, never an empty success.
        import_release(EXPORTS, SOURCE)

    def lookup(self, query="", **params):
        response = self.client.get(BASE + "/synsets", {"q": query, **params})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def detail(self, key, suffix=""):
        response = self.client.get(f"{BASE}/synsets/{key}{suffix}")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_every_record_matches_the_frozen_lexical_inventory_and_navigation(self):
        with (EXPORTS / "synsets.jsonl").open() as stream:
            original = {n["id"]: n for n in map(json.loads, stream)}
        expected_parents = defaultdict(set)
        expected_children = defaultdict(set)
        for node in original.values():
            for e in node["synset_relations"]:
                src, dst = e["source_synset_id"], e["target_synset_id"]
                if e["rel_type"] in ("hypernym", "instance_hypernym"):
                    expected_parents[src].add(dst)
                    expected_children[dst].add(src)
                elif e["rel_type"] in ("hyponym", "instance_hyponym"):
                    expected_parents[dst].add(src)
                    expected_children[src].add(dst)
        audit = json.loads((EXPORTS.parent / "cohorts/022/receipt.json").read_text())["navigation"]
        connected = set(audit["connected_ids"])
        self.assertSetEqual(set(Synset.objects.values_list("id", flat=True)), set(original))
        for row in Synset.objects.select_related("record").iterator():
            d = Detail.model_validate({**{k: getattr(row, k) for k in SUMMARY_FIELDS}, **row.record.payload})
            n = original[d.id]
            with self.subTest(concept=d.id):
                self.assertEqual([m.id for m in d.members], [m["id"] for m in n["members"]])
                self.assertEqual(d.lemmas, [m["lexical_entry"]["lemma"] for m in n["members"]])
                self.assertEqual([(e.text, e.source_sense_id) for e in d.definitions],
                                 [(e["text"], e["source_sense_id"]) for e in n["definitions"]])
                self.assertEqual([(e.id, e.text, e.origin) for e in d.examples],
                                 [(e["id"], e["text"], e["origin"]) for e in n["examples"]])
                self.assertEqual({e.id for e in d.parents}, expected_parents[d.id])
                self.assertEqual({e.id for e in d.children}, expected_children[d.id])
                self.assertEqual(d.connected, d.id in connected)
                path = [r.id for r in d.root_path]
                if d.connected:
                    self.assertEqual((path[0], path[-1]), (ROOT, d.id))
                    for parent, child in zip(path, path[1:]):
                        self.assertIn(parent, expected_parents[child])
                else:
                    self.assertEqual(path, [])
                self.assertEqual(d.ili, n["ili"])
                self.assertEqual([(a.identifier, a.status) for a in d.alignments if a.resource == "pwn"],
                                 [(r["ref_value"], r["resolution_status"]) for r in n["cross_refs"]])

    def test_coverage_filters_and_every_disconnected_id(self):
        meta = self.client.get(BASE + "/dataset").json()
        self.assertFalse(meta["expert_gold"])
        self.assertEqual(meta["rights_review"], "deferred")
        self.assertEqual(meta["dictionary_coverage"], {"sum": 1949, "vesum": 2473, "ulif": 2440})
        stats = meta["stats"]
        self.assertEqual((stats["nodes"], stats["members"], stats["definitions"], stats["examples"]), (3500, 3793, 7213, 2634))
        for scope, total in {"all": 3500, "members": 3046, "empty": 454, "disconnected": 375, "connected": 3125, "held": 11, "review": 28}.items():
            self.assertEqual(self.lookup(filter=scope, limit=1)["total"], total)
        ids = []
        for offset in range(0, 375, 100):
            batch = self.lookup(filter="disconnected", offset=offset, limit=100)
            self.assertTrue(all(not n["connected"] for n in batch["items"]))
            ids.extend(n["id"] for n in batch["items"])
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(ids), set(Synset.objects.filter(connected=False).values_list("pk", flat=True)))
        for key in ids:
            self.assertEqual(self.lookup(key, limit=1)["items"][0]["id"], key)
        description = self.lookup("Фізичний простір", filter="disconnected")
        self.assertIn("ukwn-00029306-n", [n["id"] for n in description["items"]])

    def test_lookup_ranking_identifiers_and_senses(self):
        hit = self.lookup("  ЛИ́СТ ")
        self.assertEqual(hit["exact_total"], 2)
        self.assertGreater(hit["total"], hit["exact_total"])
        self.assertEqual({n["id"] for n in hit["items"][:2]}, {"ukwn-04195686-n", "ukwn-13173519-n"})
        self.assertEqual(len({n["definition"] for n in hit["items"][:2]}), 2)
        for variant in ["звʼязок", "ЗВ’ЯЗОК", "зв'язок"]:
            self.assertEqual(self.lookup(variant)["exact_total"], 3)
        for key in [ROOT, "i35545", "Q35120", "omw-en31-00001740-n", "oewn-00001740-n"]:
            self.assertEqual(self.lookup(key)["items"][0]["id"], ROOT)
        self.assertEqual(self.lookup("робота")["exact_total"], 5)
        self.assertEqual(self.lookup("робота", filter="disconnected")["exact_total"], 3)
        self.assertEqual(self.lookup("ukwn-00576778-n", filter="connected")["items"], [])
        self.assertEqual(self.lookup("щооооооооооооо")["total"], 0)

    def test_typed_relations_pending_mappings_and_dictionary_evidence(self):
        left = self.detail("ukwn-02777507-n")
        right = self.detail("ukwn-04493701-n")
        edge = next(r for r in left["relations"] if r["type"] == "near_synonym")
        inverse = next(r for r in right["relations"] if r["claim_id"] == edge["claim_id"])
        self.assertEqual((edge["direction"], inverse["direction"]), ("outgoing", "incoming"))
        self.assertEqual(edge["target_lemma"], "дрібниця")
        self.assertNotIn(edge["target_lemma"], left["lemmas"])
        root = self.detail(ROOT)
        links = {r["resource"]: r for r in root["alignments"]}
        self.assertEqual(links["wikidata"]["identifier"], "Q35120")
        self.assertEqual(links["oewn"]["via"], "i35545")
        self.assertEqual(links["pwn"]["words"], ["entity"])
        self.assertEqual({e["source"] for e in self.detail("ukwn-04195686-n")["dictionary_entries"]}, {"sum","ulif","vesum"})
        self.assertTrue(any(e["source_name"] == "vesum" for e in root["evidence"]))
        mixed = self.detail("ukwn-00002137-n")
        self.assertIsNone(mixed["ili"])
        self.assertNotIn("ili", [r["resource"] for r in mixed["alignments"]])
        self.assertIn("needs_scope_review", [r["status"] for r in mixed["alignments"]])
        self.assertTrue(mixed["pending_relations"])
        self.assertTrue(all(r["resolution_state"] == "pending" for r in mixed["pending_relations"]))
        held = self.detail("ukwn-02401652-n")
        self.assertTrue(held["held"])
        self.assertTrue(held["review"]["holds"])
        self.assertTrue(all(r["restricted"] for r in held["alignments"]))
        self.assertFalse(any(r["status"] == "derived" for r in held["alignments"]))

    def test_read_only_api_paging_errors_and_openapi(self):
        self.assertEqual(self.lookup(offset=3500)["items"], [])
        for params in [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"filter": "unknown"}, {"q": "a" * 201}]:
            self.assertEqual(self.client.get(BASE + "/synsets", params).status_code, 422)
        self.assertEqual(self.client.get(BASE + "/synsets/unknown").status_code, 404)
        self.assertEqual(self.client.post(BASE + "/synsets").status_code, 405)
        nav = self.detail("ukwn-04195686-n", "/navigation")
        self.assertEqual(nav["parents"][0]["label"], "артефакт")
        self.assertEqual(set(nav), {"parents", "children", "root_path"})
        schema = self.client.get(BASE + "/openapi.json").json()
        operations = [op for path in schema["paths"].values() for op in path.values()]
        self.assertEqual({op["operationId"] for op in operations}, {"getDataset", "searchSynsets", "getSynset", "getNavigation"})
        self.assertTrue(all(op.get("description") and op.get("summary") for op in operations))
        self.assertContains(self.client.get(BASE + "/docs"), "/static/ninja/swagger-ui-bundle.js")
        self.assertNotIn("node_modules", self.client.get(BASE + "/docs").content.decode())

    def test_integrity_failure_and_interrupted_replace_preserve_release(self):
        before = Release.objects.get().metadata
        with TemporaryDirectory() as folder:
            exports = Path(folder)
            (exports / "manifest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                import_release(exports)
        with patch("lexicon.importer.project", return_value=([], [], before)), \
             patch.object(Release.objects, "create", side_effect=RuntimeError("interrupted")):
            with self.assertRaisesRegex(RuntimeError, "interrupted"):
                import_release(EXPORTS)
        self.assertEqual(Synset.objects.count(), 3500)
        self.assertEqual(self.detail(ROOT)["label"], "сутність")
        self.assertEqual(Release.objects.get().metadata, before)


class EmptyPreviewTests(TestCase):
    def test_not_imported_is_explicit(self):
        for endpoint in ["/dataset", "/synsets", "/synsets/missing", "/synsets/missing/navigation"]:
            self.assertEqual(self.client.get(BASE + endpoint).status_code, 503)
