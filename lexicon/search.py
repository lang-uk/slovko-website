import unicodedata
from enum import Enum

from django.db.models import Case, F, IntegerField, Value, When

from .models import Synset

# One delimiter on both sides makes whole lemmas and lemma prefixes searchable.
SEPARATOR = "\x1f"
APOSTROPHES = str.maketrans({"’": "'", "ʼ": "'", "`": "'", "\u0301": None})
ALPHABET = "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя"
UK_ORDER = str.maketrans({letter: chr(0xE000 + i) for i, letter in enumerate(ALPHABET)})


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold().translate(APOSTROPHES)
    return " ".join(text.split())


class Filter(str, Enum):
    all = "all"
    members = "members"
    empty = "empty"
    connected = "connected"
    disconnected = "disconnected"
    held = "held"
    review = "review"


class PartOfSpeech(str, Enum):
    all = "all"
    noun = "n"
    verb = "v"
    adjective = "a"
    adverb = "r"


def index_fields(key, label, lemmas, texts):
    return {
        "sort_key": normalize(label).translate(UK_ORDER),
        "lemma_key": SEPARATOR + SEPARATOR.join(map(normalize, lemmas)) + SEPARATOR,
        "search_text": normalize(" ".join([key, *lemmas, *texts])),
    }


FILTERS = {
    Filter.all: {}, Filter.members: {"label_kind": "lemma"}, Filter.empty: {"label_kind": "description"},
    Filter.connected: {"connected": True}, Filter.disconnected: {"connected": False},
    Filter.held: {"held": True}, Filter.review: {"needs_review": True},
}

SUMMARY_FIELDS = ("id", "pos", "label", "label_kind", "definition", "lemmas", "connected", "held", "needs_review")


def search(query, scope, limit, offset, pos=PartOfSpeech.all):
    q = normalize(query)
    rows = Synset.objects.filter(**FILTERS[scope])
    if pos != PartOfSpeech.all:
        rows = rows.filter(pos=pos.value)
    exact_count = 0
    if q:
        for term in dict.fromkeys(q.split()):
            rows = rows.filter(search_text__contains=term)
        whole = {"lemma_key__contains": SEPARATOR + q + SEPARATOR}
        exact_count = rows.filter(**whole).count()
        rows = rows.annotate(rank=Case(
            When(**whole, then=Value(0)), When(id=q, then=Value(1)),
            When(lemma_key__contains=SEPARATOR + q, then=Value(2)),
            When(lemma_key__contains=q, then=Value(3)),
            default=Value(4), output_field=IntegerField(),
        )).order_by("rank", "sort_key", "id")
    else:
        rows = rows.order_by(F("depth").asc(nulls_last=True), "sort_key", "id")
    total = rows.count()
    items = list(rows.values(*SUMMARY_FIELDS)[offset:offset + limit])
    for item in items:
        item["exact_lemmas"] = [lemma for lemma in item["lemmas"] if q == normalize(lemma)]
    return {"total": total, "exact_total": exact_count, "limit": limit, "offset": offset, "items": items}
