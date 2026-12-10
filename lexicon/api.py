from django.conf import settings
from django.db import transaction
from ninja import NinjaAPI, Path, Query
from ninja.openapi.docs import Swagger
from ninja.responses import Status
from ninja.renderers import JSONRenderer

from .citations import archived_datasets_for, publications_for
from .data_policy import DATA_LICENSE, public_detail
from .models import Release, Synset
from .schemas import ConceptDetail, Dataset, Error, Navigation, Page, ValidationError
from .search import Filter, PartOfSpeech, SUMMARY_FIELDS, search


class UkrainianJSON(JSONRenderer):
    json_dumps_params = {"ensure_ascii": False}


api = NinjaAPI(
    title="Словко · API", version="1.4.0", renderer=UkrainianJSON(),
    docs=Swagger(settings={"validatorUrl": None}),
    description=(
        "Український ворднет з іменниками, дієсловами, прикметниками й прислівниками. API для читання, без ключа. "
        "Почніть із GET /dataset, знайдіть слово через /synsets?q=лист і відкрийте /synsets/{id}. "
        "Активні зв’язки, пропозиції й довідкові зіставлення мають окремі поля. "
        "Дослідницька чернетка, яку переглянули мовні моделі. Походження даних і стан перевірки наведено у /dataset та картках.\n\n"
        "[Два значення слова «лист»](/api/v1/synsets?q=лист&limit=2) · "
        "[Дієслово «писати»](/api/v1/synsets?q=писати&pos=v) · "
        "[Прикметник «білий»](/api/v1/synsets?q=білий&pos=a) · "
        "[Прислівник «раніше»](/api/v1/synsets?q=раніше&pos=r) · "
        "[Ширші та вужчі поняття](/api/v1/synsets/ukwn-04195686-n/navigation) · "
        "[Схема OpenAPI](/api/v1/openapi.json)"
    ),
    openapi_extra={"tags": [
        {"name": "Випуск", "description": "Походження, контрольні суми, покриття та стан перевірки."},
        {"name": "Словник", "description": "Пошук значень, картка поняття та навігація ієрархією."},
    ]},
)

UNAVAILABLE = {"detail": "Дані випуску ще не імпортовано."}
NOT_FOUND = {"detail": "Поняття з таким ідентифікатором відсутнє у випуску."}


@api.get("/dataset", response={200: Dataset, 503: Error}, operation_id="getDataset", tags=["Випуск"],
         summary="Покриття та походження випуску")
def dataset(request):
    """Повертає іменниковий корінь і покриття в stats. Масив pilots містить обсяги пілотів, стан їх перегляду та контрольні суми."""
    info = Release.objects.values_list("metadata", flat=True).first()
    if not info:
        return Status(503, UNAVAILABLE)
    return {**info, "data_license": DATA_LICENSE, "public_edition": settings.PUBLIC_EDITION, "publications": publications_for(info),
            "archived_datasets": archived_datasets_for(info)}


@api.get("/synsets", response={200: Page, 422: ValidationError, 503: Error},
         operation_id="searchSynsets", tags=["Словник"], summary="Знайти поняття або переглянути всі")
@transaction.atomic
def synsets(
    request,
    q: str = Query("", max_length=200, description="Українське слово, частина визначення або ID. Наприклад, лист, i35545."),
    filter: Filter = Query(Filter.all, description="connected і disconnected стосуються лише шляху іменників до кореня. review включає відкладені пари пілотів."),
    pos: PartOfSpeech = Query(PartOfSpeech.all, description="all охоплює всі встановлені набори, n — іменники, v — дієслова, a — прикметники, r — прислівники."),
    limit: int = Query(20, ge=1, le=100, description="Кількість записів на сторінці (1–100)."),
    offset: int = Query(0, ge=0, le=2_147_483_647, description="Скільки збігів пропустити, починаючи з нуля."),
):
    """Усі частини запиту мають бути присутні у словах, визначеннях або ідентифікаторах.
    Пошук враховує різні апострофи, регістр і наголос. Першими йдуть точні збіги слова,
    далі — ID поняття, початок і частина слова, решта збігів. Без запиту порядок визначає
    відстань від кореня. Однакові позиції впорядковано за українською абеткою та ID.
    Порожня сторінка зберігає загальну кількість збігів."""
    if not Release.objects.exists():
        return Status(503, UNAVAILABLE)
    return search(q, filter, limit, offset, pos)


def get_record(concept_id):
    try:
        return Synset.objects.select_related("record").get(pk=concept_id)
    except Synset.DoesNotExist:
        if not Release.objects.exists():
            return Status(503, UNAVAILABLE)
        return Status(404, NOT_FOUND)


@api.get("/synsets/{concept_id}", response={200: ConceptDetail, 404: Error, 503: Error}, operation_id="getSynset",
         tags=["Словник"], summary="Відкрити картку поняття")
@transaction.atomic
def synset(request, concept_id: str = Path(..., description="Сталий ID, наприклад ukwn-13173519-n.")):
    """Повертає слова, усі визначення, приклади з походженням, обидва напрями зв’язків,
    словникові джерела, відповідники й застереження до окремих тверджень.
    Поле pos визначає форму відповіді. Пілотні картки містять readings зі словниковими прив’язками,
    relations із прийнятими зв’язками та decisions з результатами перевірки пар.
    У грудневому перегляді дієслів поле decisions[].verb_review містить обидві рецензії
    та додаткову перевірку видової пари, якщо її проводили."""
    row = get_record(concept_id)
    if isinstance(row, Status):
        return row
    return {**{field: getattr(row, field) for field in SUMMARY_FIELDS}, **public_detail(row.record.payload),
            "dataset_citations": Release.dataset_citations()}


@api.get("/synsets/{concept_id}/navigation", response={200: Navigation, 404: Error, 503: Error},
         operation_id="getNavigation", tags=["Словник"], summary="Перейти до ширших і вужчих понять")
def hierarchy(request, concept_id: str = Path(..., description="Сталий ID поняття.")):
    """Усі безпосередні батьки й діти та один шлях від основного кореня.
    У відокремленій гілці дозволені переходи між її реальними вузлами. Для дієслів доступні
    локальні ширші та вужчі дії. Пілоти мають порожній root_path. Картки прикметників і
    прислівників містять лексичні зв’язки у relations, а списки навігації для них порожні."""
    row = get_record(concept_id)
    if isinstance(row, Status):
        return row
    return row.record.payload
