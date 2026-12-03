"""Schema.org descriptions of the public sense pages."""
import json

from django.urls import reverse
from django.utils.translation import get_language, override

SCRIPT_ESCAPES = str.maketrans({"<": r"\u003c", ">": r"\u003e", "&": r"\u0026"})


def concept_json_ld(row, trail, origin, citations):
    items = [
        {"@type": "ListItem", "position": index, "name": name, "item": origin + path}
        for index, (name, path) in enumerate(trail, start=1)
    ]
    url = items[-1]["item"]
    breadcrumbs = {
        "@type": "BreadcrumbList", "@id": url + "#breadcrumbs",
        "name": " › ".join(item["name"] for item in items), "itemListElement": items,
    }
    with override("uk"):
        term_url = origin + reverse("concept", args=[row.pk])
        concept_set = origin + reverse("browse")
    term = {
        "@type": "DefinedTerm", "@id": term_url + "#term", "url": term_url, "termCode": row.pk,
        "description": row.definition, "inDefinedTermSet": concept_set,
    }
    if row.label_kind == "lemma":
        term["name"] = row.label
        aliases = [lemma for lemma in row.lemmas if lemma != row.label]
        if aliases:
            term["alternateName"] = aliases
    page = {
        "@type": "WebPage", "@id": url, "url": url, "inLanguage": get_language(),
        "breadcrumb": {"@id": breadcrumbs["@id"]}, "mainEntity": {"@id": term["@id"]},
    }
    if citations:
        page["citation"] = [
            {"@type": "CreativeWork", "@id": record["url"], "name": record["title"], "identifier": record["doi"]}
            for record in citations
        ]
    graph = {"@context": "https://schema.org", "@graph": [page, breadcrumbs, term]}
    # Script elements contain raw text. Escape HTML delimiters inside lexical data.
    return json.dumps(graph, ensure_ascii=False).translate(SCRIPT_ESCAPES)
