"""Both documentation languages describe the same read-only endpoints."""
import json
from pathlib import Path

from django.http import JsonResponse
from django.urls import reverse
from django.utils.translation import get_language
from django.views.decorators.http import require_safe

from .api import api
from .public import page

MESSAGES = json.loads(Path(__file__).with_name("api_english.json").read_text(encoding="utf-8"))


@require_safe
def docs(request):
    schema = "english-schema" if get_language() == "en" else f"{api.urls_namespace}:openapi-json"
    return page(request, "api_docs", "Документація API",
                swagger={"url": reverse(schema), "layout": "BaseLayout", "deepLinking": True, "validatorUrl": None})


def english_documentation(node):
    """Translate OpenAPI prose and display tags while preserving paths, field names, and example data."""
    if isinstance(node, list):
        return [english_documentation(item) for item in node]
    if not isinstance(node, dict):
        return node
    result = {}
    for key, value in node.items():
        if key in {"title", "description", "summary"} and isinstance(value, str):
            result[key] = MESSAGES.get(value, value)
        elif key == "tags" and isinstance(value, list):
            result[key] = [
                MESSAGES.get(tag, tag) if isinstance(tag, str)
                else {**english_documentation(tag), "name": MESSAGES.get(tag["name"], tag["name"])}
                for tag in value
            ]
        else:
            result[key] = english_documentation(value)
    return result


@require_safe
def english_schema(request):
    return JsonResponse(english_documentation(api.get_openapi_schema()), json_dumps_params={"ensure_ascii": False})
