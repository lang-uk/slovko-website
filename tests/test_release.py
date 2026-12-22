import hashlib
import json
import os
import re
from graphlib import CycleError
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

from django.test import SimpleTestCase, TestCase, override_settings

from lexicon.citations import publications_for, snapshot_key
from lexicon.graph import navigation
from lexicon.importer import import_release
from lexicon.models import Release, Synset
from lexicon.resources import source_link, web_url
from lexicon.schemas import Detail
from lexicon.search import SUMMARY_FIELDS, normalize
from lexicon.sources import frozen_inputs, read_json

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "slovko"
SOURCE = Path(os.environ.get("SLOVKO_ROOT", DEFAULT_ROOT))
LAUNCH_EXPORTS = SOURCE / "experiments/expansion/campaigns/accepted3500-astra-20261125/exports"
PREVIOUS_NOUNS = SOURCE / "experiments/expansion/campaigns/accepted4000-astra-20261203/exports"
FINAL_NOUNS = SOURCE / "experiments/expansion/campaigns/accepted5000-astra-20261215/exports"
EXPORTS = Path(os.environ.get("SLOVKO_EXPORTS", FINAL_NOUNS))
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
        import_release(EXPORTS, SOURCE, SOURCE / "experiments")

    @override_settings(PUBLIC_EDITION=True)
    def test_public_sitemap_and_launch_feed(self):
        origin = "https://wordnet.lang.org.ua"
        self.assertContains(self.client.get("/robots.txt"), "Sitemap: " + origin + "/sitemap.xml")
        with override_settings(PUBLIC_EDITION=False):
            self.assertContains(self.client.get("/robots.txt"), "Disallow: /")
        xml = ET.fromstring(self.client.get("/sitemap.xml").content)
        locations = [e.text for e in xml.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        concepts = {origin + "/concept/" + key for key in Synset.objects.values_list("id", flat=True)}
        self.assertEqual(len(concepts), 20000)
        self.assertEqual(len(locations), len(set(locations)))
        self.assertEqual(set(locations), concepts | {origin + path for path in (
            "/", "/about", "/browse", "/data-guide", "/data-license", "/news/launch/",
        )})
        feed = self.client.get("/feed.xml")
        atom = {"a": "http://www.w3.org/2005/Atom"}
        root = ET.fromstring(feed.content)
        self.assertEqual(root.find("a:link[@rel='hub']", atom).get("href"), "https://pubsubhubbub.appspot.com/")
        self.assertEqual(root.find("a:link[@rel='self']", atom).get("href"), origin + "/feed.xml")
        self.assertEqual(root.find("a:entry/a:link", atom).get("href"), origin + "/news/launch/")
        launch = self.client.get("/news/launch/")
        self.assertContains(launch, 'lang="en"')
        self.assertContains(launch, "Словко відкриває український WordNet")

    @override_settings(PUBLIC_EDITION=True)
    def test_languages_share_concepts_and_keep_distinct_page_urls(self):
        origin = "https://wordnet.lang.org.ua"
        path = "/concept/ukwn-04195686-n"
        for prefix, lang, other, home, other_home in [
            ("", "uk", "en", "Словко", "/en"), ("/en", "en", "uk", "Slovko", ""),
        ]:
            response = self.client.get(prefix + path, {"pos": "n", "q": "лист"}, HTTP_ACCEPT_LANGUAGE=other)
            self.assertEqual(response.headers["Content-Language"], lang)
            self.assertContains(response, f'<html lang="{lang}">')
            self.assertContains(response, f'rel="canonical" href="{origin}{prefix}{path}"')
            self.assertContains(response, f'hreflang="{other}" href="{origin}{other_home}{path}"')
            self.assertContains(response, f'href="{other_home}{path}?pos=n&amp;q=%D0%BB%D0%B8%D1%81%D1%82"')
            graph = response.context["json_ld"]
            webpage, crumbs, term = json.loads(graph)["@graph"]
            self.assertEqual((webpage["inLanguage"], webpage["url"]), (lang, origin + prefix + path))
            self.assertEqual(crumbs["itemListElement"][0]["name"], home)
            self.assertEqual(term["@id"], origin + path + "#term")
            self.assertIn("Плоский виріб", term["description"])
            self.assertContains(response, f'<div class="memorial" lang="{lang}" data-nosnippet>', count=1)
            self.assertContains(response, "Дарини Недозим" if lang == "uk" else "Daryna Nedozym", count=1)
            date = "2 грудня 2026 року" if lang == "uk" else "2 December 2026"
            self.assertContains(response, f'<time datetime="2026-12-02">{date}</time>', count=1)
        missing = self.client.get("/en/concept/no-such-concept")
        self.assertContains(missing, "Concept not found", status_code=404)
        self.assertEqual(missing.headers["X-Robots-Tag"], "noindex, follow")
        self.assertContains(self.client.get("/en/browse?q=word&offset=-1"), "Check your search parameters", status_code=400)

    @override_settings(PUBLIC_EDITION=True)
    def test_offline_examples_follow_the_open_archive_in_both_languages(self):
        info = self.client.get(BASE + "/dataset").json()
        archive = max((p for p in info["publications"] + info["archived_datasets"]
                       if p["kind"] == "dataset" and p["files_access"] == "open" and p.get("download_url")),
                      key=lambda p: p["publication_date"])
        snippets = []
        for prefix, title in (("", "Як працювати з даними"), ("/en", "Using the data")):
            path = prefix + "/data-guide"
            for source in ("/", "/about", "/api/v1/docs"):
                self.assertContains(self.client.get(prefix + source), f'href="{path}"')
            response = self.client.get(path)
            self.assertNotIn("X-Robots-Tag", response)
            self.assertContains(response, f'<h1>{title}</h1>')
            self.assertContains(response, f'rel="canonical" href="https://wordnet.lang.org.ua{path}"')
            self.assertContains(response, f'href="{archive["download_url"]}"')
            self.assertContains(response, f'href="{archive["url"]}"')
            self.assertContains(response, f'href="{archive["release_notes_url"]}"')
            self.assertContains(response, "WN-LMF 1.3")
            self.assertContains(response, "W301")
            self.assertContains(response, 'download="export_wordnet.py"')
            self.assertContains(response, 'sqlite3 -readonly slovko.sqlite3')
            self.assertContains(response, f'concepts.jsonl slovko.xml --version {archive["version"]}')
            self.assertContains(response, 'wn.add("slovko.xml")')
            self.assertContains(response, f'wn.Wordnet(lexicon="slovko:{archive["version"]}")')
            self.assertContains(response, 'concept.hypernyms()')
            self.assertContains(response, f'href="{prefix}/concept/ukwn-04195686-n"')
            snippets.append(re.findall(r'<pre.*?>(.*?)</pre>', response.content.decode(), re.S))
        self.assertEqual(snippets[0], snippets[1])

    @override_settings(PUBLIC_EDITION=True)
    def test_discovery_and_api_documentation_in_english(self):
        origin = "https://wordnet.lang.org.ua"
        self.assertContains(self.client.get("/robots.txt"), "Sitemap: " + origin + "/en/sitemap.xml")
        loc = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
        english = {e.text for e in ET.fromstring(self.client.get("/en/sitemap.xml").content).iter(loc)}
        ukrainian = {e.text for e in ET.fromstring(self.client.get("/sitemap.xml").content).iter(loc)}
        self.assertEqual(english, {url.replace(origin, origin + "/en", 1) for url in ukrainian})
        feed = ET.fromstring(self.client.get("/en/feed.xml").content)
        self.assertEqual(feed.get("{http://www.w3.org/XML/1998/namespace}lang"), "en")
        self.assertEqual(feed.find("{*}entry/{*}link").get("href"), origin + "/en/news/launch/")
        docs = self.client.get("/en/api/v1/docs")
        self.assertContains(docs, "/en/api/v1/openapi.json")
        self.assertContains(docs, "/static/ninja/swagger-ui-bundle.js")
        en = self.client.get("/en/api/v1/openapi.json").json()
        uk = self.client.get(BASE + "/openapi.json").json()
        self.assertEqual(en["info"]["title"], "Slovko API")
        self.assertEqual(uk["info"]["title"], "Словко · API")
        self.assertEqual(en["paths"].keys(), uk["paths"].keys())
        self.assertEqual(en["components"]["schemas"].keys(), uk["components"]["schemas"].keys())
        for path, routes in uk["paths"].items():
            self.assertEqual(en["paths"][path]["get"]["operationId"], routes["get"]["operationId"])
            self.assertNotEqual(en["paths"][path]["get"]["summary"], routes["get"]["summary"])
            self.assertEqual(en["paths"][path]["get"]["responses"], routes["get"]["responses"])
        self.assertEqual(en["components"]["schemas"]["PartOfSpeech"]["enum"], uk["components"]["schemas"]["PartOfSpeech"]["enum"])

    @override_settings(PUBLIC_EDITION=True)
    def test_concepts_and_search_are_readable_without_scripts(self):
        response = self.client.get("/concept/ukwn-04195686-n", {"q": "лист"})
        self.assertContains(response, 'rel="canonical" href="https://wordnet.lang.org.ua/concept/ukwn-04195686-n"')
        self.assertContains(response, "Плоский виріб")
        self.assertContains(response, 'href="/concept/ukwn-00022119-n">артефакт')
        self.assertNotIn("X-Robots-Tag", response.headers)
        pilot = self.client.get("/concept/ukv40-ss-v19")
        self.assertContains(pilot, 'href="/concept/ukv40-ss-v20">написати')
        results = self.client.get("/browse", {"q": "лист"})
        self.assertContains(results, 'href="/concept/ukwn-13173519-n"')
        self.assertContains(results, 'href="/concept/ukwn-04195686-n"')
        self.assertContains(results, 'href="/concept/ukwn-06636668-n"')
        self.assertIn("noindex", results.headers["X-Robots-Tag"])
        self.assertContains(self.client.get("/browse", {"filter": "disconnected"}), "Знайдено понять — 743.")
        missing = self.client.get("/concept/missing")
        self.assertContains(missing, "Поняття не знайдено", status_code=404)
        self.assertIn("noindex", missing.headers["X-Robots-Tag"])

    def test_concept_json_ld_safely_round_trips_lexical_text(self):
        sense = "слово & <опис> «а»"
        definition = "Зразок із позначенням </script>."
        Synset.objects.filter(pk=ROOT).update(label=sense, lemmas=[sense], definition=definition)
        html = self.client.get("/concept/" + ROOT).content.decode()
        script = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        self.assertIsNotNone(script)
        graph = json.loads(script.group(1))["@graph"]
        term = next(item for item in graph if item["@type"] == "DefinedTerm")
        self.assertEqual((term["name"], term["description"]), (sense, definition))
        self.assertNotContains(self.client.get("/concept/missing"), "application/ld+json", status_code=404)

    def test_deep_pages_load_the_same_bundle_as_the_built_homepage(self):
        with TemporaryDirectory() as directory, override_settings(FRONTEND_DIST=Path(directory)):
            dist = Path(directory)
            (dist / "index.html").write_text('<script type="module" src="/assets/new.js"></script>'
                                             '<link rel="stylesheet" href="/assets/new.css">')
            (dist / ".vite").mkdir()
            (dist / ".vite/manifest.json").write_text('{"index.html":{"file":"assets/old.js"}}')
            for url in ("/", "/index.html", "/slovko-3000-20261031.html", "/concept/ukwn-04195686-n", "/browse", "/about"):
                page = self.client.get(url)
                self.assertContains(page, 'src="/assets/new.js"')
                self.assertContains(page, 'href="/assets/new.css"')
                self.assertNotContains(page, "old.js")

    def lookup(self, query="", **params):
        response = self.client.get(BASE + "/synsets", {"q": query, **params})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_dois_identify_the_archived_data_and_software(self):
        release = Release.objects.get().metadata
        response = self.client.get(BASE + "/dataset")
        self.assertEqual(response.status_code, 200)
        catalog = response.json()
        software, = catalog["publications"]
        latest, previous, launch = catalog["archived_datasets"]
        self.assertEqual([r["concepts"] for r in catalog["archived_datasets"]], [18575, 10080, 3558])
        self.assertEqual(latest["version"], "2026-12-15")
        self.assertEqual(latest["download_url"], "https://zenodo.org/records/25255780/files/slovko-wordnet-2026-12-15-18575.zip?download=1")
        self.assertEqual(latest["release_notes_url"], "https://zenodo.org/records/25255780/files/RELEASE-NOTES.md?download=1")
        records = [latest, previous, launch, software]
        self.assertEqual([(r["kind"], r["doi"], r["files_access"], r["license"]) for r in records], [
            ("dataset", "10.5281/zenodo.25255780", "open", None),
            ("dataset", "10.5281/zenodo.25028497", "open", None),
            ("dataset", "10.5281/zenodo.24724244", "restricted", None),
            ("software", "10.5281/zenodo.24724246", "open", "MIT"),
        ])
        about = self.client.get("/about")
        self.assertContains(about, "Архів даних · 10\xa0080 понять")
        self.assertContains(about, "Архів даних · 18\xa0575 понять")
        self.assertContains(about, "Цей випуск даних поки що не має DOI.")
        self.assertContains(about, "На сайті доступно 20\xa0000 понять.")
        self.assertNotContains(about, "Завантажити повний набір даних із Zenodo")
        self.assertContains(about, f'href="{latest["download_url"]}">Завантажити ZIP із Zenodo · 2026-12-15</a>')
        self.assertContains(about, f'href="{latest["release_notes_url"]}">Зміни у випуску</a>', count=1)
        self.assertContains(about, "https://lang.org.ua/uk/contacts/")
        download = previous["download_url"]
        self.assertEqual(download, "https://zenodo.org/records/25028497/files/slovko-wordnet-2026-12-10-10080.zip?download=1")
        self.assertContains(about, f'href="{download}">Завантажити ZIP із Zenodo · 2026-12-10</a>', count=1)
        self.assertIsNone(launch["download_url"])
        self.assertContains(about, 'href="/data-license">Ліцензія даних і цитати</a>')
        for r, expected_date in zip(records, ["2026-12-15", "2026-12-10", "2026-12-01", "2026-12-01"], strict=True):
            self.assertEqual(r["authors"], [{"name": "Chaplynskyi, Dmytro", "url": "https://orcid.org/0009-0000-0869-0999"}])
            self.assertEqual(r["creators"], [r["authors"][0]["name"]])
            self.assertEqual((r["publication_date"], r["year"]), (expected_date, 2026))
            self.assertContains(about, f'href="https://doi.org/{r["doi"]}"')
            if r != latest:
                self.assertIsNone(r["release_notes_url"])
        # Exercise the download behavior for an exact match between Zenodo publications.
        with patch.dict("lexicon.citations.PUBLISHED", datasets={snapshot_key(release): [latest]}):
            self.assertContains(self.client.get("/about"),
                                f'href="{latest["download_url"]}">Завантажити повний набір даних із Zenodo</a>')
            for change in ({"pilots": []}, {"resource_sha256": {}}, {"manifest_sha256": "different"}):
                self.assertEqual([r["kind"] for r in publications_for({**release, **change})], ["software"])
        with patch("lexicon.citations.PUBLISHED", {"datasets": {}, "software": []}):
            self.assertEqual(self.client.get(BASE + "/dataset").json()["publications"], [])
            self.assertNotContains(self.client.get("/about"), "Як цитувати Словко")

    def test_card_cites_only_its_exact_dataset_snapshot(self):
        catalog = self.client.get(BASE + "/dataset").json()
        latest, previous, dataset = catalog["archived_datasets"]
        software, = catalog["publications"]
        for key in (ROOT, "ukv40-ss-vx9198", "ukadj-ax5626", "ukadv-ss-av5850", "ukadv-ss-avf22992"):
            self.assertEqual(self.detail(key)["dataset_citations"], [])
            self.assertNotContains(self.client.get("/concept/" + key), "https://doi.org/")

        # Recreate the launch identity from its independently verified nouns and two original pilots.
        release = Release.objects.get()
        _, launch_nouns, *_ = frozen_inputs(LAUNCH_EXPORTS)
        launch = []
        launch_folders = {"v": "verb40_20261125", "a": "adj_clusters_20261125"}
        for pilot in release.metadata["pilots"]:
            if pilot["pos"] not in launch_folders:
                continue
            folder = launch_folders[pilot["pos"]]
            digests = {name: hashlib.sha256((SOURCE / "experiments" / folder / name).read_bytes()).hexdigest()
                       for name in pilot["source_sha256"] if name != "manifest.json"}
            launch.append({**pilot, "revision": folder, "source_sha256": digests})
        release.metadata = {**release.metadata, **launch_nouns, "pilots": launch}
        release.save(update_fields=["metadata"])
        historical_about = self.client.get("/about")
        self.assertContains(historical_about, 'href="https://lang.org.ua/uk/contacts/"')
        self.assertContains(historical_about, latest["download_url"])
        self.assertContains(historical_about, previous["download_url"])
        self.assertNotContains(historical_about, "Завантажити повний набір даних із Zenodo")
        for key in (ROOT, "ukv40-ss-v19", "ukadj-white-colour"):
            self.assertEqual(self.detail(key)["dataset_citations"], [dataset])
            card = self.client.get("/concept/" + key)
            self.assertContains(card, f'href="{dataset["url"]}"')
            self.assertNotContains(card, software["doi"])
        release.metadata = {**release.metadata, "resource_sha256": {}}
        release.save(update_fields=["metadata"])
        self.assertEqual(self.detail(ROOT)["dataset_citations"], [])
        card = self.client.get("/concept/" + ROOT)
        self.assertNotContains(card, "https://doi.org/")
        self.assertNotContains(card, "Набір даних для цитування")
        unmatched = self.client.get("/about")
        self.assertContains(unmatched, software["doi"])
        self.assertContains(unmatched, "Цей випуск даних поки що не має DOI.")
        self.assertContains(unmatched, 'href="https://lang.org.ua/uk/contacts/"')
        self.assertNotContains(unmatched, "Завантажити повний набір даних із Zenodo")

    def detail(self, key, suffix=""):
        response = self.client.get(f"{BASE}/synsets/{key}{suffix}")
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_proposed_license_and_source_verified_quotation(self):
        meta = self.client.get(BASE + "/dataset").json()
        proposal = meta["data_license"]
        self.assertEqual((proposal["status"], proposal["identifier"], proposal["scope"]),
                         ("proposed", "CC-BY-4.0", "slovko_original_contributions"))
        self.assertEqual(meta["rights_review"], "deferred")
        self.assertIsNone(meta["archived_datasets"][0]["license"])
        key = "ukadv-ss-av0863"
        reading, = self.detail(key)["readings"]
        quote, = reading["evidence"]
        self.assertEqual(quote["example"], "боїшся оступитись чи ненароком ударити глечиком об дерево")
        self.assertEqual((reading["source_sense_number"], quote["attribution"], quote["example_selector"]),
                         (2, "(Є. Гуцало)", "/synsets/1/examples/2"))
        work = quote["quoted_work"]
        self.assertEqual((work["author"], work["title"]), ("Євген Гуцало", "Княжа гора"))
        self.assertEqual(work["url"], "https://www.ukrlib.com.ua/books/printit.php?page=10&tid=822")
        original = Synset.objects.get(pk=key).record.payload["readings"][0]["evidence"][0]["example"]
        self.assertIn(quote["example"], original)
        self.assertGreater(len(original), len(quote["example"]))
        self.assertIsNone(self.detail("ukadv-ss-av0003")["readings"][0]["evidence"][0]["quoted_work"])
        for prefix, title, terms in (("", "Ліцензія даних і цитати", "deed.uk"), ("/en", "Data license and quotations", "")):
            policy = self.client.get(prefix + "/data-license")
            self.assertContains(policy, f"<h1>{title}</h1>")
            self.assertContains(policy, f'href="{proposal["url"]}{terms}"')
            self.assertContains(policy, f'href="{proposal["princeton_wordnet_license_url"]}"')
            self.assertContains(policy, f'href="{prefix}/concept/{key}"')
            for page in (policy, self.client.get(prefix + "/concept/" + key)):
                self.assertContains(page, quote["example"])
                self.assertNotContains(page, original)
                self.assertContains(page, f'cite="{work["url"].replace("&", "&amp;")}"')
                self.assertContains(page, f'href="{quote["url"]}"')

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
        final = (EXPORTS.parent / "independent-final/final.json").read_bytes()
        self.assertEqual(Release.objects.get().metadata["verification_sha256"], hashlib.sha256(final).hexdigest())
        verification = json.loads(final)
        self.assertTrue(verification["passed"])
        receipt = (EXPORTS.parent / "cohorts" / f"{verification['cohort']:03}" / "receipt.json").read_bytes()
        self.assertEqual(hashlib.sha256(receipt).hexdigest(), verification["latest_audit_sha256"])
        audit = json.loads(receipt)
        self.assertTrue(audit["inherited_lexical_claims_unchanged"])
        with (PREVIOUS_NOUNS / "synsets.jsonl").open() as stream:
            baseline = {json.loads(line)["id"] for line in stream}
        self.assertTrue(baseline.isdisjoint(audit["new_node_ids"]))
        self.assertEqual(set(original), baseline | set(audit["new_node_ids"]))
        connected = set(audit["navigation"]["connected_ids"])
        self.assertCountEqual(audit["quality"]["prior_root_connected_gained_ids"], ["ukwn-00182630-n", "ukwn-06086637-n"])
        election = self.detail("ukwn-00182630-n")
        self.assertEqual([p["label"] for p in election["root_path"]],
                         ["сутність", "подія", "дія", "вибір", "голосування", "вибори"])
        genomics = self.detail("ukwn-06086637-n")
        self.assertEqual([p["label"] for p in genomics["root_path"][-3:]],
                         ["генетика", "молекулярна генетика", "геноміка"])
        nouns = Synset.objects.filter(pos="n")
        self.assertSetEqual(set(nouns.values_list("id", flat=True)), set(original))
        for row in nouns.select_related("record").iterator():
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
        self.assertEqual(meta["dictionary_coverage"], {"sum": 2799, "vesum": 3536, "ulif": 3481})
        stats = meta["stats"]
        self.assertEqual((stats["nodes"], stats["members"], stats["definitions"], stats["examples"]), (5000, 5654, 10574, 4698))
        for scope, total in {"all": 5000, "members": 4423, "empty": 577, "disconnected": 743, "connected": 4257, "held": 11, "review": 28}.items():
            self.assertEqual(self.lookup(filter=scope, pos="n", limit=1)["total"], total)
        ids = []
        for offset in range(0, stats["disconnected"], 100):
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
        self.assertEqual(hit["exact_total"], 3)
        self.assertGreater(hit["total"], hit["exact_total"])
        self.assertEqual({n["id"] for n in hit["items"][:3]}, {"ukwn-04195686-n", "ukwn-06636668-n", "ukwn-13173519-n"})
        self.assertEqual(len({n["definition"] for n in hit["items"][:3]}), 3)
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

    def test_import_matches_the_joint_certificate(self):
        proof = read_json(SOURCE / "experiments/pos5000_20261215/verified-20000.json",
                          "60a1478f7e86039c70523d79071b015480ab4750407e48cefe722dd026cc6365")
        self.assertTrue(proof["verified"])
        meta = Release.objects.get().metadata
        parts = proof["parts_of_speech"]
        self.assertEqual(meta["verification_sha256"], parts["nouns"]["receipt_sha256"])
        self.assertEqual(meta["manifest_sha256"], parts["nouns"]["manifest_sha256"])
        self.assertEqual(meta["stats"]["members"], parts["nouns"]["senses"])
        self.assertEqual(meta["stats"]["nodes"], parts["nouns"]["synsets"])
        for pilot in meta["pilots"]:
            part = parts[{"a": "adjectives", "r": "adverbs", "v": "verbs"}[pilot["pos"]]]
            self.assertEqual(pilot["source_sha256"]["manifest.json"], part["manifest_sha256"])
            self.assertEqual((pilot["revision"], pilot["concepts"], pilot["senses"]),
                             (part["revision"], part["synsets"], part["senses"]))

    def test_pilot_search_coverage_and_stable_identifiers(self):
        meta = self.client.get(BASE + "/dataset").json()
        self.assertEqual(self.lookup(limit=1)["total"], 20000)
        self.assertEqual(meta["stats"]["members"] + sum(p["senses"] for p in meta["pilots"]), 20655)
        expected = {"v": (5000, 5001, {"accepted": 1945, "rejected": 28, "pending": 592}),
                    "a": (5000, 5000, {"accepted": 1734, "separate": 9, "pending": 610}),
                    "r": (5000, 5000, {"accepted": 2370, "pending": 1145})}
        self.assertEqual({p["pos"]: (p["concepts"], p["senses"], p["decisions"]) for p in meta["pilots"]}, expected)
        for p in meta["pilots"]:
            hits = self.lookup(pos=p["pos"], limit=100)
            self.assertEqual(hits["total"], p["concepts"])
            self.assertTrue(all(h["connected"] is None and h["pos"] == p["pos"] for h in hits["items"]))
            self.assertEqual(self.lookup(pos=p["pos"], filter="disconnected")["total"], 0)
        white = self.lookup("БІ́ЛИЙ", pos="a")
        self.assertEqual(white["exact_total"], 3)
        self.assertEqual({h["id"] for h in white["items"][:3]}, {"ukadj-white-colour", "ukadj-white-hair", "ukadj-ax0135"})
        self.assertEqual(self.lookup("шепотіти")["items"][0]["id"], "ukv40-ss-v12")
        self.assertEqual(self.lookup("ukv40-s-v16")["items"][0]["id"], "ukv40-ss-v11")
        self.assertEqual(self.lookup("i2223", pos="a")["items"][0]["id"], "ukadj-white-colour")

    def test_pilot_cards_preserve_readings_case_endpoints_and_directions(self):
        for pos, expected_edges in (("v", 3888), ("a", 3468), ("r", 4740)):
            total = self.lookup(pos=pos, limit=1)["total"]
            ids = [h["id"] for offset in range(0, total, 100)
                   for h in self.lookup(pos=pos, offset=offset, limit=100)["items"]]
            cards = {key: self.detail(key) for key in ids}
            self.assertEqual(len(cards), total)
            seen = Counter()
            for card in cards.values():
                self.assertEqual(card["root_path"], [])
                self.assertTrue(all(r["evidence"] for r in card["readings"]))
                if pos == "r":
                    reading, = card["readings"]
                    self.assertEqual(set(reading["adverb"]["review_rationales"]), {"a", "b"})
                    self.assertEqual(set(reading["adverb"]["relation_votes"]), {"a", "b"})
                accepted = {c["id"] for c in card["decisions"] if c["status"] == "accepted"}
                for e in card["relations"]:
                    self.assertIn(e["case_id"], accepted)
                    self.assertIn(e["local_sense"], {r["id"] for r in card["readings"]})
                    other = e["other"]
                    self.assertIn((other["sense_id"], other["lemma"]),
                                  {(r["id"], r["lemma"]) for r in cards[other["concept_id"]]["readings"]})
                    seen[e["case_id"]] += 1
            self.assertEqual(sum(seen.values()), expected_edges)
            self.assertEqual(set(seen.values()), {2})
        written = self.detail("ukv40-ss-v19")
        self.assertEqual({e["source"] for e in written["dictionary_entries"]}, {"sum", "vesum", "ulif"})
        self.assertTrue(all(e["pos"] == "verb" for e in written["dictionary_entries"] if e["source"] != "sum"))
        self.assertEqual((written["readings"][0]["aspect"], written["relations"][0]["type"]),
                         ("imperfective", "simple_aspect_ip"))
        self.assertEqual(self.detail(written["relations"][0]["other"]["concept_id"])["readings"][0]["aspect"], "perfective")
        speech = self.detail("ukv40-ss-v11")
        self.assertEqual(speech["lemmas"], ["говорити", "казати"])
        self.assertTrue(all(e["local_sense"] == "ukv40-s-v11" for e in speech["relations"]))
        whisper = self.detail("ukv40-ss-v12")
        self.assertEqual((whisper["relations"][0]["type"], whisper["relations"][0]["category"]), ("hypernym", "troponymy"))
        self.assertEqual(self.detail(whisper["id"], "/navigation")["parents"][0]["id"], speech["id"])
        self.assertEqual(self.detail("ukv40-ss-v35")["relations"][0]["type"], "onset_of")
        snow = self.detail("ukadj-snow-white")
        self.assertEqual(snow["readings"][0]["reference"]["ili"], "i2215")
        english = snow["readings"][0]["reference"]["related_records"]
        self.assertTrue(any(e["resource"] == "oewn" and e["via"] == "i2215" for e in english))
        white = self.detail("ukadj-white-colour")
        self.assertTrue(all(e["pos"] == "adj" for e in white["dictionary_entries"] if e["source"] != "sum"))
        head = next(e for e in snow["relations"] if e["type"] == "similar")
        self.assertEqual((head["direction"], head["other"]["lemma"]), ("outgoing", "ахроматичний"))
        self.assertEqual(self.detail(head["other"]["concept_id"])["relations"][0]["direction"], "incoming")
        icy = self.detail("ukadj-icy-feeling")
        self.assertTrue(icy["needs_review"])
        self.assertFalse(icy["relations"])
        self.assertIn("pending", {c["status"] for c in icy["decisions"]})

    def test_expanded_readings_preserve_reviewed_glosses_and_example_provenance(self):
        fresh = self.detail("ukadj-ax0001")
        reading = fresh["readings"][0]
        self.assertEqual((fresh["definition"], reading["definition"]), ("Який недавно виник або який недавно створили.",) * 2)
        self.assertEqual((reading["source_sense_number"], reading["corpus"]["pos"]), (1, "ADJ"))
        citation, = reading["evidence"]
        self.assertNotEqual(citation["text"], fresh["definition"])
        self.assertEqual((citation["example"], citation["attribution"], citation["example_selector"], citation["example_provenance"]),
                         ("Бунін читав свої нові оповідання", "(М. Коцюбинський)", "/synsets/0/examples/1", "attested"))
        self.assertEqual(fresh["relations"][0]["other"]["concept_id"], "ukadj-ax0492")
        editorial = self.detail("ukadj-heavy-weight")["readings"][0]
        self.assertIn("Важку валізу довелося піднімати вдвох.", editorial["constructed_examples"])
        self.assertIsNone(editorial["evidence"][0]["example"])
        self.assertEqual(self.detail("ukv40-ss-vx0023", "/navigation")["parents"][0]["id"], "ukv40-ss-v11")
        pending = self.detail("ukv40-ss-vx0126")
        case = next(c for c in pending["decisions"] if c["id"] == "rel-vx0126-v31")
        self.assertEqual((case["status"], case["tested_relation"]), ("pending", "hypernym"))
        self.assertFalse(any(r["case_id"] == case["id"] for r in pending["relations"]))

    def test_adverbs_preserve_senses_citations_and_reviewed_links(self):
        pilots = self.client.get(BASE + "/dataset").json()["pilots"]
        sources = next(p["source_sha256"] for p in pilots if p["pos"] == "r")
        manifest = json.loads((SOURCE / "experiments/adv5000_finish_20261221/exports/manifest.json").read_text())
        review_files = ["baseline/" * depth + "accepted.jsonl" for depth in range(11)]
        for name in ["baseline/" * 6 + "candidates.jsonl", *review_files]:
            self.assertEqual(sources[name], manifest["files"][name])
        hits = self.lookup("раніше", pos="r")
        self.assertEqual(hits["exact_total"], 4)
        self.assertEqual(len({hit["definition"] for hit in hits["items"][:4]}), 4)
        past = self.detail("ukadv-ss-av0003")
        links = {(e["type"], e["other"]["lemma"]) for e in past["relations"]}
        self.assertEqual(links, {("antonym", "нині"), ("near_synonym", "давно")})
        record = self.detail("ukadv-ss-av0033")
        reading, = record["readings"]
        quote, = reading["evidence"]
        self.assertEqual(quote["example_provenance"], "attested")
        self.assertTrue(quote["attribution"] and quote["example"])
        self.assertEqual((reading["grammar"]["pos_code"], reading["corpus"]["pos"]), ("присл", "ADV"))
        base = reading["adverb"]["derivation"][0]
        self.assertEqual((base["lemma"], base["url"]), ("ПРИБЛИ́ЗНИЙ", "https://sum20ua.com/Entry/index?wordid=90390"))
        self.assertEqual(set(reading["adverb"]["review_rationales"]), {"a", "b"})
        self.assertEqual({e["source"] for e in record["dictionary_entries"]}, {"sum", "vesum", "ulif"})
        self.assertTrue(all(e["pos"] == "adv" for e in record["dictionary_entries"] if e["source"] != "sum"))

    def test_new_adverbs_keep_distinct_dictionary_references_and_unpublished_votes(self):
        reading, = self.detail("ukadv-ss-av5850")["readings"]
        primary, synonym = reading["evidence"]
        self.assertEqual((primary["source"], primary["key"], primary["example_selector"]),
                         ("sum11", {"id": 125344}, "/blocks/2/example"))
        self.assertEqual(synonym["key"], {"id": 125343, "lemma": "щомиті"})
        self.assertTrue(primary["url"].startswith("https://sum11.wdbk.org/"))
        self.assertNotEqual(primary["url"], synonym["url"])
        self.assertIsNone(synonym["example"])
        wiki, = self.detail("ukadv-ss-av4594")["readings"]
        self.assertEqual((wiki["evidence"][0]["source"], wiki["adverb"]["dictionary_pos"]), ("ukwikt", "adverb"))
        card = self.detail("ukadv-ss-av4668")
        adverb = card["readings"][0]["adverb"]
        self.assertEqual(adverb["derivation"][0]["source"], "sum11")
        vote = adverb["relation_votes"]["a"]
        self.assertEqual(vote["candidate_target"], {"id": "av5697", "lemma": "помісячно"})
        self.assertIsNone(vote["target"])
        self.assertFalse(card["relations"])
        self.assertFalse(card["decisions"])

    def test_editorial_adverb_keeps_grammar_and_both_independent_sources(self):
        card = self.detail("ukadv-ss-avr06827")
        self.assertEqual(card["label"], "фінансово")
        reading, = card["readings"]
        item, = reading["evidence"]
        self.assertEqual((item["source"], item["text"]), ("grammar", None))
        self.assertEqual(item["example_source"]["outlet"], "pravda.com.ua")
        adverb = reading["adverb"]
        self.assertEqual(adverb["scope"], "editorial_adverb")
        self.assertEqual(adverb["supporting_adjective"]["lemma"], "фінансовий")
        self.assertEqual(adverb["corroboration"]["source"], "ukwiki")
        self.assertTrue(adverb["corroboration"]["revision"])
        self.assertNotIn("ex_text", adverb["corroboration"])
        self.assertEqual(self.detail("ukadv-ss-avf0004")["readings"][0]["adverb"]["scope"], "editorial_adverb_phrase")
        rada = self.detail("ukadv-ss-avr07317")["readings"][0]["adverb"]["corroboration"]
        self.assertEqual((rada["source"], rada["tag"]), ("rada", "ADV"))

    def test_kobza_keeps_the_document_metadata_and_both_source_links(self):
        card = self.detail("ukadv-ss-avf22992")
        self.assertEqual(card["label"], "споглядально")
        reading, = card["readings"]
        item, = reading["evidence"]
        first = item["example_source"]
        other = reading["adverb"]["corroboration"]
        self.assertEqual((first["shard"], first["row"], first["id"]), (22, 783011, "022/783011"))
        self.assertEqual(first["selector"], item["example_selector"])
        self.assertEqual(other["id"], "016/634295")
        self.assertNotIn("ex_text", other)
        self.assertTrue(reading["adverb"]["ambiguity"]["witness_sources"])
        page = self.client.get("/concept/" + card["id"])
        for ref in (first, other):
            self.assertEqual(ref["source"], "kobza")
            self.assertTrue(ref["origin"] and ref["original_id"] and ref["timestamp"])
            self.assertRegex(ref["sha256"], "^[a-f0-9]{64}$")
            self.assertContains(page, f'href="{ref["url"]}">Корпус Kobza</a>')

    def test_adverb_phrases_and_independent_quotation_sources(self):
        self.assertEqual(self.lookup("по праву", pos="r")["items"][0]["id"], "ukadv-ss-avp0009")
        phrase, = self.detail("ukadv-ss-avp0009")["readings"]
        self.assertEqual(phrase["adverb"]["ambiguity"]["entry_headword"], "право")
        self.assertIsNone(phrase["corpus"])
        self.assertEqual(self.detail("ukadv-ss-av6984")["readings"][0]["grammar"]["id"], "vesum:csv:219619")
        for key, dictionary, witness in (("av7013", "mph", "sum"), ("av7096", "pol", "sum"),
                                         ("av8686", "ulif", "synonimy_info"), ("avc0003", "sum11", "plug")):
            concept = "ukadv-ss-" + key
            item = self.detail(concept)["readings"][0]["evidence"][0]
            source = item["example_source"]
            self.assertEqual((item["source"], source["source"]), (dictionary, witness))
            self.assertNotEqual(item["url"], source["url"])
            self.assertEqual(item["example_selector"], source["selector"])
            self.assertContains(self.client.get("/concept/" + concept), f'cite="{source["url"]}"')
        plug = self.detail("ukadv-ss-avc0003")["readings"][0]["evidence"][0]["example_source"]
        self.assertEqual((plug["author"], plug["title"], plug["date"]),
                         ("Людмила Старицька-Черняхівська", "Діамантовий перстень", "1929"))

    def test_reviewed_verb_pairs_keep_the_order_used_for_aspect_checks(self):
        card = self.detail("ukv40-ss-vx1011")
        case = next(c for c in card["decisions"] if c["id"] == "vr26-vx0022-vx1011")
        self.assertEqual((case["left"]["lemma"], case["right"]["lemma"]), ("охопити", "брати"))
        review = case["verb_review"]
        self.assertEqual((review["left"]["lemma"], review["right"]["lemma"]), ("брати", "охопити"))
        self.assertTrue(review["review_a"]["diagnostic"] and review["review_b"]["diagnostic"])
        self.assertFalse(review["aspect_check"]["strict_aspect_pair"])
        self.assertTrue(review["aspect_check"]["right_counterexample"])
        edge, = [e for e in card["relations"] if e["case_id"] == case["id"]]
        self.assertEqual(edge["type"], "hypernym")

    def test_read_only_api_paging_errors_and_openapi(self):
        self.assertEqual(self.lookup(offset=20000)["items"], [])
        for params in [{"limit": 0}, {"limit": 101}, {"offset": -1}, {"filter": "unknown"}, {"pos": "other"}, {"q": "a" * 201}]:
            self.assertEqual(self.client.get(BASE + "/synsets", params).status_code, 422)
        self.assertEqual(self.client.get(BASE + "/synsets/unknown").status_code, 404)
        self.assertEqual(self.client.post(BASE + "/synsets").status_code, 405)
        nav = self.detail("ukwn-04195686-n", "/navigation")
        self.assertEqual(nav["parents"][0]["label"], "артефакт")
        self.assertEqual(set(nav), {"parents", "children", "root_path"})
        schema = self.client.get(BASE + "/openapi.json").json()
        operations = [op for path in schema["paths"].values() for op in path.values()]
        detail_schema = schema["paths"]["/api/v1/synsets/{concept_id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
        self.assertEqual(set(detail_schema["discriminator"]["mapping"]), {"n", "v", "a", "r"})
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
        self.assertEqual(Synset.objects.count(), 20000)
        self.assertEqual(self.detail(ROOT)["label"], "сутність")
        self.assertEqual(Release.objects.get().metadata, before)


class EmptyPreviewTests(TestCase):
    def test_not_imported_is_explicit(self):
        for endpoint in ["/dataset", "/synsets", "/synsets/missing", "/synsets/missing/navigation"]:
            self.assertEqual(self.client.get(BASE + endpoint).status_code, 503)
