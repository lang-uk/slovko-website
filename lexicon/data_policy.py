"""Website rights notice and source-verified credit for the literary example."""

DATA_LICENSE = {
    "status": "proposed",
    "identifier": "CC-BY-4.0",
    "scope": "slovko_original_contributions",
    "url": "https://creativecommons.org/licenses/by/4.0/",
    "princeton_wordnet_license_url": "https://wordnet.princeton.edu/license-and-commercial-use",
    "policy_url": "https://wordnet.lang.org.ua/data-license",
}

# The dictionary selector identifies this passage, even if another sense shares the lemma.
EXAMPLE_CONCEPT = "ukadv-ss-av0863"
EXAMPLE = {
    "source": "sum", "key": {"id": 59474}, "example_selector": "/synsets/1/examples/2",
    "url": "https://sum20ua.com/Entry/index?wordid=59474",
    "example": "боїшся оступитись чи ненароком ударити глечиком об дерево",
    "quoted_work": {
        "author": "Євген Гуцало", "title": "Княжа гора",
        "url": "https://www.ukrlib.com.ua/books/printit.php?page=10&tid=822",
    },
}


def credited_evidence(item):
    if (item.get("example_provenance") == "attested" and item["source"] == EXAMPLE["source"]
            and item["key"] == EXAMPLE["key"] and item.get("example_selector") == EXAMPLE["example_selector"]
            and EXAMPLE["example"] in (item.get("example") or "")):
        return {**item, "example": EXAMPLE["example"], "quoted_work": EXAMPLE["quoted_work"]}
    return item


def public_detail(payload):
    """Apply editorial credits to the public card while preserving the frozen evidence."""
    if "readings" not in payload:
        return payload
    return {**payload, "readings": [
        {**reading, "evidence": [credited_evidence(item) for item in reading["evidence"]]}
        for reading in payload["readings"]
    ]}
