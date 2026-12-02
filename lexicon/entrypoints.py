"""Load the same built assets for Django pages that the browser gets on the homepage."""
from html.parser import HTMLParser

from django.conf import settings
from whitenoise.middleware import WhiteNoiseMiddleware


class FrontendStaticMiddleware(WhiteNoiseMiddleware):
    def __call__(self, request):
        # The original demo URL serves the same release-aware home page as /.
        if request.path_info == "/index.html":
            return self.get_response(request)
        return super().__call__(request)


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
