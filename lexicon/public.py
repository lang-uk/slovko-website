"""Public HTML representations of the same release served by the read API."""
from xml.etree import ElementTree as ET

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.text import Truncator
from django.utils.translation import get_language, override

from .citations import archived_datasets_for, publications_for
from .data_policy import DATA_LICENSE, EXAMPLE, EXAMPLE_CONCEPT, public_detail
from .entrypoints import frontend_assets
from .graph import HIERARCHY
from .i18n import text
from .models import Release, Synset
from .resources import PWN_RELEASE
from .search import Filter, PartOfSpeech, search
from .structured_data import concept_json_ld
from .templatetags.lexical import labels, part_name

ORIGIN = "https://wordnet.lang.org.ua"
HUB = "https://pubsubhubbub.appspot.com/"
LAUNCH_DATE = "2026-12-01T13:30:00Z"
LAUNCH_TITLE = "Словко відкриває український WordNet"
LAUNCH_SUMMARY = (
    "3 558 карток українських понять доступні для пошуку й через API. "
    "Спробуйте знайти «лист», порівняти два значення й перейти до ширшого поняття."
)
PARTS = {"n": "Іменник", **labels["pilotParts"]}


def page(request, view, title, description="", *, status=200, **context):
    language = get_language()
    prefix = "/en" if language == "en" else ""
    path = "/" if view == "home" else request.path.removeprefix(prefix)
    other = path if prefix else "/en" + path
    query = request.GET.urlencode()
    response = render(request, "lexicon/public.html", {
        "view": view, "title": title if view == "concept" else text(title),
        "description": description if view == "concept" else text(description), "assets": frontend_assets(),
        "language": language, "prefix": prefix, "canonical": ORIGIN + prefix + path,
        "uk_url": ORIGIN + path, "en_url": ORIGIN + "/en" + path,
        "switch_url": other + ("?" + query if query else ""), **context,
    }, status=status)
    if status != 200 or not settings.PUBLIC_EDITION or (view == "browse" and request.GET):
        response.headers["X-Robots-Tag"] = "noindex, follow"
    return response


def unavailable(request):
    return page(request, "error", "Випуск ще не завантажено", status=503)


def home(request):
    release = Release.objects.values_list("metadata", flat=True).first()
    collections = []
    if release:
        counts = {"n": release["stats"]["nodes"], **{p["pos"]: p["concepts"] for p in release.get("pilots", [])}}
        collections = [(pos, part_name(pos), count) for pos, count in counts.items()]
    return page(request, "home", "Український WordNet — словник значень",
                "Шукайте іменники, дієслова, прикметники й прислівники та досліджуйте зв’язки між поняттями.",
                release=release, collections=collections)


@transaction.atomic
def concept(request, concept_id):
    try:
        row = Synset.objects.select_related("record").get(pk=concept_id)
    except Synset.DoesNotExist:
        if not Release.objects.exists():
            return unavailable(request)
        return page(request, "error", "Поняття не знайдено", status=404)

    data = public_detail(row.record.payload)
    heading = row.label if row.label_kind == "lemma" else text("Поняття за описом")
    title = heading + " — " + Truncator(row.definition).chars(80)
    trail = [(text("Словко"), reverse("home")), (text("Покажчик понять"), reverse("browse")),
             (heading, reverse("concept", args=[row.pk]))]
    near, related = [], []
    if row.pos == "n":
        for edge in data["relations"]:
            if edge["type"] == "near_synonym":
                near.append(edge)
            elif edge["type"] not in HIERARCHY:
                related.append(edge)
    citations = Release.dataset_citations()
    return page(request, "concept", title, row.definition, row=row, part=text(PARTS[row.pos]), data=data, heading=heading,
                trail=trail, dataset_citations=citations, json_ld=concept_json_ld(row, trail, ORIGIN, citations),
                noun_groups=[(text("Близькі за значенням слова"), near), (text("Пов’язані поняття"), related)],
                pwn_release=PWN_RELEASE)


def browse(request):
    if not Release.objects.exists():
        return unavailable(request)
    query = request.GET.get("q", "").strip()
    try:
        scope = Filter(request.GET.get("filter", "all"))
        pos = PartOfSpeech(request.GET.get("pos", "all"))
        offset = int(request.GET.get("offset", "0"))
        if len(query) > 200 or not 0 <= offset <= 2_147_483_647:
            raise ValueError
    except ValueError:
        return page(request, "error", "Перевірте параметри пошуку", status=400)

    results = search(query, scope, 20, offset, pos)

    def page_url(at):
        params = request.GET.copy()
        params["offset"] = at
        return reverse("browse") + "?" + params.urlencode()

    return page(request, "browse", "Покажчик понять", "Пошук українських слів, їхніх значень і зв’язків.",
                query=query, scope=scope.value, pos=pos.value, results=results,
                previous=page_url(max(0, offset - 20)) if offset else "",
                following=page_url(offset + 20) if offset + 20 < results["total"] else "")


def about(request):
    release = Release.objects.values_list("metadata", flat=True).first()
    if release is None:
        return unavailable(request)
    current = publications_for(release)
    archived = archived_datasets_for(release)
    total = release["stats"]["nodes"] + sum(p["concepts"] for p in release.get("pilots", []))
    return page(request, "about", "Про дані", "Покриття українського WordNet і стан фахової перевірки.",
                release=release, total=total, publications=current + archived, archived_datasets=archived,
                dataset_publication=next((r for r in current if r["kind"] == "dataset"), None))


def data_guide(request):
    release = Release.objects.values_list("metadata", flat=True).first()
    if release is None:
        return unavailable(request)
    publications = publications_for(release) + archived_datasets_for(release)
    downloads = (r for r in publications if r["kind"] == "dataset" and r["files_access"] == "open"
                 and r.get("download_url"))
    archive = max(downloads, key=lambda r: r["publication_date"], default=None)
    if not archive:
        return unavailable(request)
    total = release["stats"]["nodes"] + sum(p["concepts"] for p in release.get("pilots", []))
    return page(request, "data_guide", "Як працювати з даними",
                "Завантажте Словко із Zenodo, знайдіть значення слова у SQLite та JSONL і дослідіть зв’язки в Python за допомогою wn.",
                archive=archive, total=total)


def data_license(request):
    return page(request, "data_license", "Ліцензія даних і цитати",
                "Запропонована ліцензія для власного внеску Словка, умови Princeton WordNet і походження літературних цитат.",
                license_info=DATA_LICENSE, example=EXAMPLE, example_concept=EXAMPLE_CONCEPT)


def launch(request):
    return page(request, "launch", LAUNCH_TITLE, LAUNCH_SUMMARY, published=LAUNCH_DATE)


def robots(request):
    if not settings.PUBLIC_EDITION:
        return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain; charset=utf-8")
    with override("en"):
        english_sitemap = ORIGIN + reverse("sitemap")
    return render(request, "lexicon/robots.txt", {"sitemap": ORIGIN + reverse("sitemap"), "english_sitemap": english_sitemap},
                  content_type="text/plain; charset=utf-8")


def xml_response(root, content_type):
    return HttpResponse(ET.tostring(root, encoding="utf-8", xml_declaration=True), content_type=content_type)


def sitemap(request):
    if not Release.objects.exists():
        return unavailable(request)
    root = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")

    def add(path):
        ET.SubElement(ET.SubElement(root, "url"), "loc").text = ORIGIN + path

    for name in ("home", "browse", "about", "data-guide", "data-license", "launch"):
        add(reverse(name))
    for concept_id in Synset.objects.order_by("id").values_list("id", flat=True).iterator():
        add(reverse("concept", args=(concept_id,)))
    return xml_response(root, "application/xml; charset=utf-8")


def feed(request):
    url = ORIGIN + reverse("feed")
    article = ORIGIN + reverse("launch")
    root = ET.Element("feed", {"xmlns": "http://www.w3.org/2005/Atom", "xml:lang": get_language()})
    ET.SubElement(root, "id").text = url
    ET.SubElement(root, "title").text = text("Новини Словка")
    ET.SubElement(root, "updated").text = LAUNCH_DATE
    ET.SubElement(root, "link", rel="alternate", href=ORIGIN + reverse("home"))
    ET.SubElement(root, "link", rel="self", href=url)
    ET.SubElement(root, "link", rel="hub", href=HUB)
    ET.SubElement(ET.SubElement(root, "author"), "name").text = text("Словко")
    entry = ET.SubElement(root, "entry")
    for tag, value in (("id", article), ("title", text(LAUNCH_TITLE)), ("published", LAUNCH_DATE),
                       ("updated", LAUNCH_DATE), ("summary", text(LAUNCH_SUMMARY))):
        ET.SubElement(entry, tag).text = value
    ET.SubElement(entry, "link", rel="alternate", href=article)
    response = xml_response(root, "application/atom+xml; charset=utf-8")
    response.headers["Link"] = f'<{HUB}>; rel="hub", <{url}>; rel="self"'
    return response
