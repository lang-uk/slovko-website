"""Public v1 contract, shared by response validation and OpenAPI."""
from datetime import date, datetime
from typing import Annotated, Literal

from ninja import Field, Schema


class ConceptRef(Schema):
    id: str = Field(description="Сталий ідентифікатор Словка. Посилання браузера має форму /concept/{id}.")
    label: str
    label_kind: Literal["lemma", "description"] = Field(description="lemma — прийняте слово; description — текст опису за відсутності слова.")


class Summary(ConceptRef):
    pos: Literal["n", "v", "a", "r"] = Field(description="n — іменник, v — дієслово, a — прикметник, r — прислівник.")
    definition: str
    lemmas: list[str] = Field(description="Прийняті слова саме для цього значення. Порожній список означає, що слово ще не дібрали.")
    connected: bool | None = Field(description="Для іменника — чи підтверджено шлях до кореня. Для пілотів — null.")
    held: bool = Field(description="Є успадковане застереження аудиту до поняття.")
    needs_review: bool = Field(description="Застереження, обмеження щодо твердження або невирішене питання в записі.")


class SearchHit(Summary):
    exact_lemmas: list[str] = Field(description="Слова цього синсета, які збігаються з усім нормалізованим запитом.")


class Page(Schema):
    total: int = Field(description="Усі збіги після фільтра, до поділу на сторінки.")
    exact_total: int = Field(description="Скільки понять мають точний збіг слова. Вони йдуть першими.")
    limit: int
    offset: int
    items: list[SearchHit]


class Counts(Schema):
    nodes: int
    connected: int
    disconnected: int
    with_members: int
    without_members: int
    members: int = Field(description="Входження слів у поняття (окремі значення).")
    entries: int = Field(description="Різні лексичні записи за ідентифікаторами.")
    definitions: int
    examples: int
    synset_relations: int
    sense_relations: int
    pending_relations: int
    evidence_records: int
    held: int
    needs_review: int


class PilotCoverage(Schema):
    pos: Literal["v", "a", "r"]
    revision: str
    concepts: int
    senses: int = Field(description="Кількість окремих значень слів у пілоті.")
    decisions: dict[Literal["accepted", "rejected", "separate", "pending"], int] = Field(description="Кількість перевірених пар за результатом, кожну пару пораховано один раз.")
    review: Literal["model_reviewed"]
    source_sha256: dict[str, str]


class PublicationAuthor(Schema):
    name: str
    url: str | None = Field(default=None, description="Посилання на профіль автора, наприклад ORCID.")


class Publication(Schema):
    kind: Literal["dataset", "software"]
    title: str
    creators: list[str]
    authors: list[PublicationAuthor] = Field(description="Імена авторів у порядку цитування та їхні профілі, якщо відомі.")
    year: int
    publication_date: date = Field(description="Дата публікації цієї версії в Zenodo.")
    concepts: int | None = Field(default=None, description="Кількість понять у цьому архіві даних. Для коду значення дорівнює null.")
    version: str
    doi: str = Field(description="DOI конкретної опублікованої версії в Zenodo.")
    url: str = Field(description="Постійне посилання через doi.org.")
    files_access: Literal["open", "restricted"] = Field(description="Доступ до завантаження файлів на Zenodo.")
    download_url: str | None = Field(default=None, description="Пряме посилання на файл для публічного завантаження, якщо воно відоме.")
    release_notes_url: str | None = Field(default=None, description="Посилання на опис змін у цьому випуску, якщо його опубліковано окремо.")
    license: str | None = Field(description="Ідентифікатор SPDX для файлів запису. null, якщо ліцензію ще не обрано.")


class DataLicense(Schema):
    status: Literal["proposed"] = Field(description="Стан пропозиції щодо ліцензії власного внеску Словка.")
    identifier: str = Field(description="Ідентифікатор SPDX запропонованої ліцензії.")
    scope: Literal["slovko_original_contributions"] = Field(description="Власні тлумачення та смислові зв’язки в межах прав Словка. Права на цитати належать відповідним правовласникам.")
    url: str = Field(description="Умови запропонованої ліцензії Creative Commons.")
    princeton_wordnet_license_url: str = Field(description="Умови використання матеріалу Princeton WordNet.")
    policy_url: str = Field(description="Постійна адреса примітки Словка про дані й цитати.")


class Dataset(Schema):
    publications: list[Publication] = Field(description="Архівні публікації для цитування даних цієї збірки та програмного забезпечення.")
    archived_datasets: list[Publication] = Field(description="Опубліковані знімки даних з іншим складом. Кожен DOI стосується вказаної версії.")
    revision: str
    exported_at: datetime
    verified_at: datetime
    manifest_sha256: str = Field(description="SHA-256 маніфесту імпортованого іменникового знімка.")
    verification_sha256: str = Field(description="SHA-256 протоколу аудиту когорти або незалежного фінального звіту для завершеного випуску.")
    resource_sha256: dict[str, str] = Field(description="Відбитки додаткових словників. Порожній об’єкт для імпорту лише з кампанії.")
    rights_review: Literal["deferred"] = Field(description="Стан перевірки прав у зафіксованому маніфесті цієї ревізії.")
    data_license: DataLicense = Field(description="Поточна пропозиція Словка щодо використання власного внеску.")
    public_edition: bool = Field(description="Чи обслуговує запит публічна версія сайту.")
    expert_gold: bool = Field(description="Чи має випуск статус експертного еталона.")
    root: ConceptRef
    stats: Counts = Field(description="Покриття основного іменникового випуску.")
    pilots: list[PilotCoverage] = Field(default_factory=list, description="Окремі дослідні вибірки, встановлені для спільного пошуку.")
    resource_coverage: dict[str, int] = Field(description="Кількість іменникових понять із відповідником PWN, ILI, OEWN або Wikidata, включно з кандидатними.")
    dictionary_coverage: dict[str, int] = Field(description="Кількість іменникових понять, для яких знайдено хоча б один заголовок у відповідному українському словнику.")


class Member(Schema):
    id: str
    lexical_entry_id: str
    lemma: str
    pos: str
    sense_number: int | None
    labels: list[str]
    status: str
    entry_status: str
    lexicalization_status: str
    lexicalized: bool | None
    confidence_score: float | None
    note: str | None


class Definition(Schema):
    id: int
    language: str
    text: str
    source_sense_id: str | None = Field(description="Конкретне значення слова або null для загального визначення поняття.")
    confidence_score: float | None


class Example(Schema):
    id: int
    text: str
    language: str
    origin: Literal["attested", "adapted", "constructed"]
    source: str | None
    source_id: str | None
    attribution: str | None
    url: str | None
    sense_id: str | None
    synset_id: str | None


class Neighbor(ConceptRef):
    restricted: bool = Field(description="Хоча б одне з тверджень про цей перехід має застереження.")


class Navigation(Schema):
    parents: list[Neighbor]
    children: list[Neighbor]
    root_path: list[ConceptRef] = Field(description="Один найкоротший шлях від кореня до поточного поняття включно. [] поза основним деревом. Усі безпосередні батьки подані окремо.")


class Relation(Schema):
    id: int
    claim_id: str
    type: str = Field(description="Тип у напрямку source_id → target_id. near_synonym стосується двох конкретних значень.")
    kind: Literal["synset", "sense"]
    source_id: str
    target_id: str
    source_sense: str | None
    target_sense: str | None
    source_lemma: str | None
    target_lemma: str | None
    other: ConceptRef
    direction: Literal["outgoing", "incoming"] = Field(description="Напрямок відносно запитаного поняття.")
    status: str
    restricted: bool
    confidence_score: float | None
    note: str | None


class PendingRelation(Schema):
    """Пропозиція, яку ще не додано до графа."""
    id: int
    kind: Literal["synset", "sense"]
    rel_type: str
    source_sense_id: str | None
    target_pwn_id: str | None
    target_synset_id: str | None
    target_sense_id: str | None
    target_lemma: str | None
    target_pos: str | None
    target_gloss: str | None
    resolution_state: Literal["pending"]
    resolution_reason: str | None
    confidence_score: float | None
    note: str | None


class Alignment(Schema):
    resource: Literal["pwn", "ili", "oewn", "wikidata"]
    identifier: str
    claim_id: str | None
    status: Literal["active", "needs_scope_review", "derived"] = Field(description="Запис випуску, кандидат на перевірці або довідкове зіставлення за зовнішнім ідентифікатором.")
    restricted: bool = Field(description="Аудит позначив межі відповідності як непевні, навіть якщо запис активний.")
    via: str | None = Field(description="Ідентифікатор, за яким знайдено похідне посилання.")
    words: list[str]
    gloss: str | None
    url: str | None
    link_kind: Literal["record", "resource", "counterpart"] | None = Field(description="Запис, сторінка видання або запис у спорідненому англійському ворднеті.")
    uk_wikipedia: str | None = None
    en_wikipedia: str | None = None


class DictionaryEntry(Schema):
    """Збіг із заголовним словом словника. Значення омонімів можуть відрізнятися."""
    source: Literal["sum", "ulif", "vesum"]
    key: str
    lemma: str
    headword: str
    gender: str | None
    pos: str | None
    url: str | None
    link_kind: Literal["record", "lookup", "resource"]


class Evidence(Schema):
    """Джерело, враховане під час підготовки. Його роль може бути заперечною."""
    id: int
    source_name: str
    source_key: str | None
    source_table: str | None
    source_record_id: str | None
    source_resolution: str
    role: str
    field: str | None
    detail: str | None
    url: str | None
    link_kind: Literal["record", "lookup", "resource"] | None


class Hold(Schema):
    reason: str
    verdict: str | None = None
    dimensions: dict[str, str] | None = None


class Claim(Schema):
    claim_id: str
    verdict: str
    rationale: str


class Restriction(Claim):
    dimension: str


class Assessment(Schema):
    dimension: str
    verdict: str
    rationale: str
    claims: list[Claim]


class Review(Schema):
    status: str
    holds: list[Hold]
    assessments: list[Assessment]
    claim_restrictions: list[Restriction]
    scoped_restrictions: dict[str, str]


class ConceptCard(Summary, Navigation):
    dataset_citations: list[Publication] = Field(default_factory=list, description="Архівні публікації набору даних, що містить це поняття. Порожній список, якщо для цієї збірки ще немає DOI.")


class Detail(ConceptCard):
    revision: str
    pos: Literal["n"]
    node_role: str
    lexicalization_status: str
    lexicalized: bool | None
    artificial: bool
    version: int
    ili: str | None = Field(description="Лише явно вказаний міжмовний ідентифікатор поточної ревізії.")
    confidence_score: float | None = Field(description="Оцінка в джерелі, без калібрування як імовірності.")
    note: str | None
    members: list[Member]
    definitions: list[Definition]
    examples: list[Example]
    relations: list[Relation]
    pending_relations: list[PendingRelation]
    alignments: list[Alignment]
    dictionary_entries: list[DictionaryEntry]
    evidence: list[Evidence]
    review: Review


class QuotedWork(Schema):
    author: str
    title: str
    url: str = Field(description="Посилання на першоджерело літературної цитати.")


class ExampleSource(Schema):
    source: Literal["sum", "sum11", "synonimy_info", "plug", "news", "ukwiki", "rada", "kobza"]
    id: int | str
    line: int | None = None
    selector: str
    url: str
    author: str | None = None
    title: str | None = None
    date: str | None = None
    start: int | None = None
    end: int | None = None
    metadata: str | None = None
    original: str | None = None
    orthography: str | None = None
    style: str | None = None
    outlet: str | None = None
    revision: str | None = None
    shard: int | None = None
    row: int | None = Field(None, description="Номер рядка у файлі корпусу Kobza. Поле shard вказує номер файлу.")
    origin: str | None = None
    original_id: str | None = None
    subsource: str | None = None
    quality: str | None = None
    timestamp: str | None = Field(None, description="Часова мітка документа в корпусі. Дата публікації може відрізнятися.")
    sha256: str | None = Field(None, description="SHA-256 повного тексту документа в корпусі.")
    crc: str | None = None
    relation: str | None = None
    tag: str | None = None


class Corroboration(ExampleSource):
    attribution: str


class PilotCitation(Schema):
    source: Literal["sum", "sum11", "ukwikt", "mph", "pol", "ulif", "vesum", "vesum_base", "grammar"] = Field(
        description="Джерело тлумачення або граматичного запису. Для vesum, vesum_base і grammar поле text порожнє, а тлумачення укладено у Словку.")
    key: dict[str, str | int]
    line: int
    selector: str = Field(description="JSON Pointer до точного місця у словниковому записі.")
    text: str | None
    url: str | None
    example: str | None = Field(None, description="Уривок для публічної картки. Поле example_selector вказує на приклад у джерелі.")
    attribution: str | None = Field(None, description="Атрибуція цитати в джерелі прикладу.")
    example_selector: str | None = None
    example_source: ExampleSource | None = Field(
        None, description="Окреме джерело цитати. Якщо null, приклад узято з того самого запису, що й тлумачення.")
    example_provenance: Literal["attested"] | None = Field(None, description="Засвідчений приклад зі словника або корпусу.")
    quoted_work: QuotedWork | None = Field(None, description="Автор, назва й посилання на твір, коли його вдалося встановити.")


class CaseCitation(PilotCitation):
    value: str | dict[str, str]
    role: str


class EnglishReference(Schema):
    """Англійський запис для структурного порівняння прикметників."""
    id: str
    ili: str
    lemmas: list[str]
    definition: str
    related_records: list[Alignment] = Field(default_factory=list, description="Записи OEWN та Wikidata, знайдені за PWN чи ILI саме англійського значення.")


class PilotGrammar(Schema):
    id: int | str | None = None
    line: int | None = None
    stressed_lemma: str
    description: str
    pos_code: str | None
    source: str | None = None
    selector: str | None = None
    label: str | None = None
    url: str | None = None


class PilotFrequency(Schema):
    """Частота леми в UberText охоплює всі її значення."""
    lemma: str
    pos: str
    line: int
    count: int
    doc_count: int
    doc_frequency: float
    freq_by_pos: float
    freq_in_corpus: float


class PilotEndpoint(Schema):
    concept_id: str = Field(description="Сталий ID картки для переходу.")
    sense_id: str = Field(description="Конкретне значення слова, якого стосується порівняння.")
    lemma: str


class AdjectiveReference(Schema):
    """Прикметникове значення СУМ, на яке посилається тлумачення прислівника."""
    source: Literal["sum", "sum11"]
    id: int
    lemma: str
    line: int
    selector: str
    sense_id: int
    definition: str
    url: str


class CitedReading(AdjectiveReference):
    homonym: str | None = None
    usage_labels: list[str] | None = None


class AdverbDerivation(CitedReading):
    synonym_targets: list[AdjectiveReference] = Field(default_factory=list)
    citation_type: str | None = None
    cited_readings: list[CitedReading] | None = None
    expressive_targets: list[AdjectiveReference] | None = None
    article: str | None = None
    definition_start: int | None = None
    labels: list[str] | None = None
    pos: str | None = None


class AdjectiveTag(Schema):
    label: str
    lemma: str
    line: int
    selector: str
    source: str


class AdverbWitness(Schema):
    source: str
    provenance: str | None = None
    id: int | str | None = None
    selector: str | None = None
    outlet: str | None = None
    quality: str | None = None
    subsource: str | None = None


class AdverbAmbiguity(Schema):
    derivation_readings: int | None = None
    glosses_in_sense: int | None = None
    grammar_other_pos: list[str]
    adjective_selection: str | None = None
    source_example_scope: str | None = None
    glosses_of_numbered_sense: list[str] | None = None
    quotation_scope: str | None = None
    lexical_reading: str | None = None
    article: str | None = None
    article_header: str | None = None
    block: int | None = None
    header_block: int | None = None
    governing_block: int | None = None
    printed_context: str | None = None
    printed_form: str | None = None
    usage: str | None = None
    literal_article_context: dict[str, str] | None = None
    group: str | None = None
    scope: str | None = None
    words: list[str] | None = None
    entry_headword: str | None = None
    heading_block: str | None = None
    heading_selector: str | None = None
    source_letter: str | None = None
    expressive_link: str | None = None
    reference_scope: str | None = None
    indexed_adverbs: int | None = None
    editorial_pos: bool | None = None
    heading: str | None = None
    risks: list[str] | None = None
    vesum_tags: list[PilotGrammar] | None = None
    adjective_gloss_count: int | None = None
    derivation_rule: str | None = None
    vesum_adjective_tag: AdjectiveTag | None = None
    vesum_adverb_tag: PilotGrammar | None = None
    pos_context: str | None = None
    phrase_glosses: list[str] | None = None
    other_proposed_readings: list[str] | None = None
    polysemy: bool | None = None
    witness_sources: list[AdverbWitness] | None = Field(
        None, description="Джерела прикладів, розглянутих під час перевірки значення. Відібрані джерела вказано в evidence та corroboration.")


class AdverbVoteCandidate(Schema):
    id: str
    lemma: str


class AdverbVote(Schema):
    type: Literal["near_synonym", "antonym"] | None
    target: PilotEndpoint | None
    candidate_target: AdverbVoteCandidate | None = Field(default=None, description="Запропоноване значення без картки. Його id належить списку кандидатів, а target дорівнює null.")
    rationale: str


class AdverbEvidence(Schema):
    scope: Literal["editorial_adverb", "editorial_adverb_phrase", "dictionary_adverb"] | None = Field(
        None, description="Роль джерела у визначенні значення прислівника або прислівникової сполуки.")
    corroboration: Corroboration | None = Field(
        None, description="Друге засвідчене вживання. Подано джерело й точне місце без повторного цитування.")
    supporting_adjective: AdverbDerivation | None = Field(
        None, description="Значення прикметника, використане для порівняння з прислівником.")
    sense_selector: str
    sum_pos: str
    dictionary_pos: str | None = Field(default=None, description="Частина мови за іншим словниковим джерелом, якщо її вказано.")
    homonym: str | None
    usage_labels: list[str]
    ambiguity: AdverbAmbiguity
    derivation: list[AdverbDerivation]
    review_rationales: dict[Literal["a", "b"], str] = Field(description="Пояснення двох модельних переглядів значення.")
    relation_votes: dict[Literal["a", "b"], AdverbVote] = Field(description="Пропозиції рецензентів. Прийняті зв’язки наведено в relations.")


class PilotReading(Schema):
    id: str
    entry_id: str | None = None
    lemma: str
    definition: str
    aspect: Literal["imperfective", "perfective"] | None = None
    domain: str | None = None
    source_sense_number: int | None = Field(None, description="Номер значення у вихідній словниковій статті, якщо його вказано.")
    constructed_examples: list[str] = Field(default_factory=list, description="Редакційні приклади, складені для цього значення.")
    evidence: list[PilotCitation]
    grammar: PilotGrammar | None = None
    corpus: PilotFrequency | None = None
    reference: EnglishReference | None = None
    adverb: AdverbEvidence | None = None


class PilotRelation(Schema):
    case_id: str
    type: Literal["hypernym", "hyponym", "simple_aspect_ip", "simple_aspect_pi", "aspect_pair_ip",
                  "aspect_pair_pi", "onset_of", "has_onset", "near_synonym", "antonym", "similar"]
    category: Literal["troponymy", "hypernym", "aspect", "phase", "adjective", "adverb"]
    direction: Literal["outgoing", "incoming"] = Field(description="Відносно цієї картки. Для similar напрямок у джерелі веде від залежного прикметника до основного.")
    local_sense: str
    other: PilotEndpoint


class VerbPairVote(Schema):
    outcome: str
    rationale: str
    diagnostic: str = Field(description="Перевірка зв’язку на конкретному вживанні.")


class VerbAspectCheck(Schema):
    strict_aspect_pair: bool
    aspect_pair_rationale: str
    left_entails_right: bool
    left_rationale: str
    left_counterexample: str
    right_entails_left: bool
    right_rationale: str
    right_counterexample: str


class VerbPairReview(Schema):
    left: PilotEndpoint
    right: PilotEndpoint
    review_a: VerbPairVote
    review_b: VerbPairVote
    aspect_check: VerbAspectCheck | None = Field(None, description="Додаткова перевірка видової пари для значень протилежного виду.")


class PilotDecision(Schema):
    id: str
    status: Literal["accepted", "rejected", "pending", "separate"]
    classification: str
    tested_relation: str | None = Field(None, description="Тип зв’язку, який перевіряли, якщо його названо в джерелі.")
    left: PilotEndpoint
    right: PilotEndpoint
    reason: str | None = Field(None, description="Підсумкове пояснення для прикметникової пари.")
    probe: str | None = Field(None, description="Приклад, використаний для перевірки прикметникової пари.")
    domain: str | None = None
    review_note: str | None = Field(None, description="Україномовний коментар другого рецензента дієслівної пари.")
    resolution: str | None = Field(None, description="Остаточне рішення щодо дієслівної пари мовою джерела.")
    verb_review: VerbPairReview | None = Field(None, description="Дві незалежні рецензії пари дієслів. Значення left і right подано в порядку, в якому їх оцінювали рецензенти.")
    evidence: list[CaseCitation] = Field(default_factory=list)


class PilotDetail(ConceptCard):
    revision: str
    pos: Literal["v", "a", "r"]
    connected: None
    readings: list[PilotReading]
    dictionary_entries: list[DictionaryEntry] = Field(default_factory=list, description="Збіги словникових заголовків. Для ВЕСУМ та УЛІФ також збігається частина мови.")
    relations: list[PilotRelation] = Field(description="Лише прийняті зв’язки пілоту. Спільне дієслівне поняття має два записи в readings.")
    decisions: list[PilotDecision] = Field(description="Усі перевірені пари за участю значень цієї картки, включно з відкладеними та відхиленими.")


ConceptDetail = Annotated[Detail | PilotDetail, Field(discriminator="pos")]


class Error(Schema):
    detail: str


class ValidationIssue(Schema):
    loc: list[str | int]
    msg: str
    type: str


class ValidationError(Schema):
    detail: list[ValidationIssue]
