import json
from pathlib import Path
from urllib.parse import quote

from django import template
from django.utils.formats import number_format

register = template.Library()
labels = json.loads((Path(__file__).resolve().parents[1] / "labels.json").read_text(encoding="utf-8"))


@register.filter
def concept_count(n):
    word = "поняття" if 1 <= n % 10 <= 4 and not 11 <= n % 100 <= 14 else "понять"
    return f"{number_format(n, force_grouping=True)} {word}"


@register.filter
def part_name(pos):
    return labels["partsOfSpeech"][pos]


@register.filter
def source_name(key):
    return labels["sourceNames"].get(key, key)


@register.filter
def wiki_title(title):
    return quote(title, safe="!'()*")


@register.filter
def link_kind(key):
    return labels["linkKinds"].get(key, key)


@register.filter
def relation_name(kind, direction="outgoing"):
    names = labels["relationNames"].get(kind)
    if not names:
        return kind
    return names[-1] if direction == "incoming" else names[0]


@register.filter
def pilot_relation(edge):
    names = labels["pilotRelations"]
    if edge["category"] == "troponymy":
        return names["troponymy"][edge["type"]]
    if edge["category"] == "aspect":
        return names["aspect"]
    if edge["type"] == "similar":
        return names["similar"][edge["direction"]]
    return names.get(edge["type"], edge["type"])


@register.filter
def pair_outcome(status):
    return labels["pairOutcomes"].get(status, status)
