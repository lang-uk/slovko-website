from django.conf import settings
from django.contrib.staticfiles.views import serve as serve_static
from django.urls import path
from django.views.static import serve

from lexicon.api import api


def spa(request):
    return serve(request, "index.html", document_root=settings.FRONTEND_DIST)


urlpatterns = [
    path("api/v1/", api.urls),
    # Serve the built React client and Ninja's bundled Swagger assets locally.
    path("static/<path:path>", serve_static, {"insecure": True}),
    path("assets/<path:path>", serve, {"document_root": settings.FRONTEND_DIST / "assets"}),
    path("favicon.svg", serve, {"path": "favicon.svg", "document_root": settings.FRONTEND_DIST}),
    path("", spa),
    path("slovko-3000-20261031.html", spa),
    path("index.html", spa),  # links copied from the offline demo
]
