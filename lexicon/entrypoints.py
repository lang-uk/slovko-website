"""Load the same built assets for Django pages that the browser gets on the homepage."""
from html.parser import HTMLParser

from django.conf import settings


class EntryPoints(HTMLParser):
    def __init__(self):
        super().__init__()
        self.modules = []
        self.styles = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and values.get("type") == "module" and values.get("src"):
            self.modules.append(values["src"])
        if tag == "link" and "stylesheet" in values.get("rel", "").split() and values.get("href"):
            self.styles.append(values["href"])


def frontend_assets():
    assets = EntryPoints()
    try:
        html = (settings.FRONTEND_DIST / "index.html").read_text(encoding="utf-8")
    except FileNotFoundError:
        return assets
    assets.feed(html)
    return assets
