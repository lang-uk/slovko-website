import json
from pathlib import Path
from urllib.parse import quote

from django import template
from django.utils.formats import number_format
from django.utils.translation import get_language

from lexicon.i18n import text

register = template.Library()
register.simple_tag(text, name="t")
labels = json.loads((Path(__file__).resolve().parents[1] / "labels.json").read_text(encoding="utf-8"))


@register.filter
def number(n):
    return number_format(n, force_grouping=True)


def counted(n, one, few, many):
    if get_language() == "en":
        form = one if n == 1 else many
    elif 11 <= n % 100 <= 14:
        form = many
    elif n % 10 == 1:
        form = one
    elif 2 <= n % 10 <= 4:
        form = few
    else:
        form = many
    return f"{number(n)} {text(form)}"


@register.filter
def concept_count(n):
    return counted(n, "поняття", "поняття", "понять")


@register.filter
def word_senses(n):
    return counted(n, "значення слова", "значення слів", "значень слів")


@register.filter
def part_name(pos):
    return text(labels["partsOfSpeech"][pos])


@register.filter
def source_name(key):
    return text(labels["sourceNames"].get(key, key))


@register.filter
def wiki_title(title):
    return quote(title, safe="!'()*")


@register.filter
def link_kind(key):
    return text(labels["linkKinds"].get(key, key))


@register.filter
def relation_name(kind, direction="outgoing"):
    names = labels["relationNames"].get(kind)
    if not names:
        return kind
    return text(names[-1] if direction == "incoming" else names[0])


@register.filter
def pilot_relation(edge):
    names = labels["pilotRelations"]
    if edge["category"] == "troponymy":
        return text(names["troponymy"][edge["type"]])
    if edge["category"] == "aspect":
        return text(names["aspect"])
    if edge["type"] == "similar":
        return text(names["similar"][edge["direction"]])
    return text(names.get(edge["type"], edge["type"]))


@register.filter
def pair_outcome(status):
    return text(labels["pairOutcomes"].get(status, status))
