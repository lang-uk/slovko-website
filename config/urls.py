from django.conf import settings
from django.conf.urls.i18n import i18n_patterns
from django.contrib.staticfiles.views import serve as serve_static
from django.urls import path, re_path
from django.views.static import serve

from lexicon import api_docs, public
from lexicon.api import api


urlpatterns = [
    path("en/api/v1/openapi.json", api_docs.english_schema, name="english-schema"),
    path("robots.txt", public.robots, name="robots"),
]

urlpatterns += i18n_patterns(
    path("api/v1/docs", api_docs.docs, name="api-docs"),
    path("", public.home, name="home"),
    path("concept/<str:concept_id>", public.concept, name="concept"),
    path("browse", public.browse, name="browse"),
    path("about", public.about, name="about"),
    path("data-guide", public.data_guide, name="data-guide"),
    path("data-license", public.data_license, name="data-license"),
    path("news/launch/", public.launch, name="launch"),
    path("sitemap.xml", public.sitemap, name="sitemap"),
    path("feed.xml", public.feed, name="feed"),
    path("slovko-3000-20261031.html", public.home),
    path("index.html", public.home),  # links copied from the offline demo
    prefix_default_language=False,
)

urlpatterns += [path("api/v1/", api.urls)]

if settings.PREVIEW_STATIC_FILES:
    urlpatterns += [
        path("static/<path:path>", serve_static, {"insecure": True}),
        path("assets/<path:path>", serve, {"document_root": settings.FRONTEND_DIST / "assets"}),
        path("favicon.svg", serve, {"path": "favicon.svg", "document_root": settings.FRONTEND_DIST}),
        re_path(r"^(?P<path>[0-9a-f]{32}\.txt)$", serve, {"document_root": settings.FRONTEND_DIST}),
    ]
