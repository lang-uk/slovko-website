from django.conf import settings
from django.contrib.staticfiles.views import serve as serve_static
from django.urls import path, re_path
from django.views.static import serve

from lexicon import public
from lexicon.api import api


def spa(request):
    return serve(request, "index.html", document_root=settings.FRONTEND_DIST)


urlpatterns = [
    path("api/v1/", api.urls),
    path("", spa, name="home"),
    path("concept/<str:concept_id>", public.concept, name="concept"),
    path("browse", public.browse, name="browse"),
    path("about", public.about, name="about"),
    path("news/launch/", public.launch, name="launch"),
    path("robots.txt", public.robots, name="robots"),
    path("sitemap.xml", public.sitemap, name="sitemap"),
    path("feed.xml", public.feed, name="feed"),
    path("slovko-3000-20261031.html", spa),
    path("index.html", spa),  # links copied from the offline demo
]

if settings.PREVIEW_STATIC_FILES:
    urlpatterns += [
        path("static/<path:path>", serve_static, {"insecure": True}),
        path("assets/<path:path>", serve, {"document_root": settings.FRONTEND_DIST / "assets"}),
        path("favicon.svg", serve, {"path": "favicon.svg", "document_root": settings.FRONTEND_DIST}),
        re_path(r"^(?P<path>[0-9a-f]{32}\.txt)$", serve, {"document_root": settings.FRONTEND_DIST}),
    ]
