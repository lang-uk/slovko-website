# Словко · Як працювати зі словником локально

Розпакуйте ZIP і запускайте приклади з каталогу з даними. Усі три формати використовують той самий ID поняття. Наприклад, `ukwn-04195686-n` позначає [лист як плоский виріб](https://wordnet.lang.org.ua/concept/ukwn-04195686-n). Посилання відкриває поточну картку на сайті. Її вміст може змінитися з наступним випуском.

| Завдання | Файл | З чого почати |
| --- | --- | --- |
| Знайти слово, отримати картку за ID або зробити вибірку | `slovko.sqlite3` | [SQL і Python](#sqlite) |
| Обійти всі картки з прикладами, джерелами та рішеннями рецензентів | `concepts.jsonl` | [Потокове читання](#jsonl) |
| Працювати з графом через Python і бібліотеку `wn` | `slovko.xml` | [Імпорт WN-LMF](#wn) |

**English quick start.** Extract the archive and run the examples below from that directory. Use SQLite for indexed access, UTF-8 JSONL for complete API cards and WN-LMF 1.3 XML for Python’s `wn`. Synset IDs match the website. This research edition has undergone model review. Expert review is ongoing. See the English summary in `DATA-RIGHTS.md` and the two WordNet notices.

`release.json` містить відомості про джерела, перевірку та обсяг знімка. `stats` стосується іменників. У `pilots` є окремі лічильники для інших частин мови. `openapi.json` описує поля відповідей API на момент експорту. Для перевірки цілісності файлів у Linux виконайте `sha256sum -c SHA256SUMS`.

## SQLite

Відкрийте базу командою `sqlite3 -readonly slovko.sqlite3`. У запитах використано вбудовані функції JSON. У консолі SQLite зручно ввімкнути `.headers on` та `.mode column`.

| Таблиця | Ключ | Дані |
| --- | --- | --- |
| `lexicon_release` | `revision` | Один рядок. У JSON-полі `metadata` збережено ревізії, контрольні суми та статистику імпорту. |
| `lexicon_synset` | `id` | Один рядок на поняття. `pos` — частина мови, `definition` — основне тлумачення, `lemmas` — JSON-масив слів. `label_kind` розрізняє слово й опис у полі `label`. |
| `lexicon_synsetdetail` | `synset_id` | Один рядок на той самий ID. JSON-поле `payload` містить значення слів, приклади, зв’язки, джерела та результати перевірки. |

### Як відрізнити три значення слова «лист»

Шукайте в усьому масиві `lemmas`. У значенні частини рослини першим стоїть «листок». Перевірка лише `label` пропустить цю картку.

```sql
SELECT s.id, s.label,
       json_extract(p.value, '$.label') AS parent,
       json_extract(p.value, '$.restricted') AS restricted
FROM lexicon_synset AS s
JOIN lexicon_synsetdetail AS d ON d.synset_id = s.id
LEFT JOIN json_each(d.payload, '$.parents') AS p
WHERE s.pos = 'n'
  AND 'лист' IN (SELECT value FROM json_each(s.lemmas))
ORDER BY s.id;
```

| ID | Заголовок | Ширше поняття |
| --- | --- | --- |
| `ukwn-04195686-n` | лист | артефакт |
| `ukwn-06636668-n` | лист | текст |
| `ukwn-13173519-n` | листок | Структурна й функціональна одиниця рослини або гриба. |

Це точний збіг із написанням у базі. Пошук на сайті додатково враховує регістр, наголос і різні апострофи. Запит повертає окремий рядок для кожного ширшого поняття. `LEFT JOIN` зберігає і картки без батьків.

### Картка та шлях до кореня у Python

```python
import json
import sqlite3
from contextlib import closing

with closing(sqlite3.connect("file:slovko.sqlite3?mode=ro", uri=True)) as db:
    row = db.execute(
        "SELECT payload FROM lexicon_synsetdetail WHERE synset_id = ?",
        ("ukwn-04195686-n",),
    ).fetchone()
    if row is None:
        raise LookupError("У цьому знімку немає такого ID")
    card = json.loads(row[0])
    print(" → ".join(item["label"] for item in card["root_path"]))
    print([item["id"] for item in card["children"]])
```

Отримаєте «сутність → ціле → артефакт → лист» і список ID вужчих понять. `root_path` показує один перевірений шлях. У `parents` та `children` є всі безпосередні сусіди відповідного типу. Позначка `restricted` вказує на застереження до переходу.

### Які поняття можна знайти поза основним деревом

```sql
SELECT id, label, definition
FROM lexicon_synset
WHERE pos = 'n' AND connected = 0
ORDER BY id
LIMIT 10;
```

Так можна знайти, наприклад, «час» (`ukwn-00028468-n`). У відокремленій гілці можуть бути власні зв’язки. Для дієслів, прикметників і прислівників `connected` має значення `NULL`. Дієслова мають локальні ієрархії дій.

Окремо можна знайти поняття без записаного українського слова через `json_array_length(lemmas) = 0`. Вони мають визначення та ID. Порожній список слів сам по собі нічого не говорить про шлях до кореня.

## JSONL

Кожен рядок у `concepts.jsonl` є окремою карткою у форматі відповіді `GET /api/v1/synsets/{id}`. Публічна картка об’єднує індекс і деталі, містить поля з типовими значеннями та посилання на відповідний випуск, якщо його опубліковано. Файл можна обробляти по одному рядку.

```python
import json
from collections import Counter

counts = Counter()
with open("concepts.jsonl", encoding="utf-8") as cards:
    for line in cards:
        card = json.loads(line)
        counts[card["pos"]] += 1
        if "лист" in card["lemmas"]:
            print(card["id"], card["definition"])
print(counts, sum(counts.values()))
```

- В іменників (`n`) кожен елемент `members` пов’язує слово з поняттям. `definitions` та `examples` містять прив’язки до окремих значень. У `alignments` є зіставлення з іншими ресурсами. Перевіряйте їхні `status` і `restricted`.
- У дієслів (`v`), прикметників (`a`) та прислівників (`r`) значення містяться в `readings`. У `readings[].evidence` шукайте словникові джерела, цитати й атрибуцію. Окремі значення можуть належати до одного поняття, як «говорити» і «казати».
- `relations` містить активні зв’язки. Враховуйте `direction`, щоб правильно визначити напрямок. ID сусіда лежить у `other.id` для іменників і в `other.concept_id` для решти. В обох кінців одного зв’язку можуть бути записи про нього.
- `pending_relations` містить іменникові пропозиції. `decisions` фіксує результати розгляду пар для решти частин мови, зокрема відхилених та відкладених. Докладні значення полів наведено у [документації API](https://wordnet.lang.org.ua/api/v1/docs).

## Wn

Бібліотека [Wn](https://wn.readthedocs.io/en/latest/guides/lexicons.html) створює власну базу. Передайте `wn.add()` файл `slovko.xml` у форматі [WN-LMF 1.3](https://globalwordnet.github.io/schemas/). Вебсайт використовує іншу схему SQLite.

У віртуальному середовищі встановіть перевірену версію командою `python -m pip install "wn==1.1.1"`. Щоб зберігати індекс окремо, перед запуском Python можна виконати `export WN_DATA_DIR="$PWD/.wn-data"`. Використовуйте той самий каталог у наступних сеансах.

```python
import wn

wn.add("slovko.xml", progress_handler=None)  # Один раз для кожної версії
uk = wn.Wordnet(lexicon="slovko")
print(len(uk.synsets()), len(uk.senses()))

for concept in uk.synsets("лист", pos="n"):
    print(concept.id, concept.lemmas(), concept.definition())
    for parent in concept.hypernyms():
        print("↑", parent.lemmas() or parent.definition())

print(uk.synset("ukwn-04195686-n").metadata()["source"])
```

Якщо встановлено кілька версій, вкажіть потрібну явно, наприклад `wn.Wordnet(lexicon="slovko:2026-12-13")`. Перелік встановлених версій повертає `wn.lexicons()`. До поняття без леми можна звернутися через `uk.synset("ukwn-13108385-n")`. Під час перевірки XML бібліотека позначає такі картки попередженням `W301`.

### Антоніми й близькі за значенням слова

Зв’язки між словами зберігаються на рівні конкретного значення. Приклад продовжує попередній сеанс Python.

```python
white = uk.synset("ukadj-white-colour").senses()[0]
for relation, other in white.relations(data=True).items():
    kind = relation.subtype if relation.name == "other" else relation.name
    print(kind, other.word().lemma(), other.synset().id)
```

У значенні кольору «білий» має антонім «чорний» і близьке за значенням слово «білосніжний». Для перевірки інших частин мови спробуйте `uk.synsets("писати", pos="v")` та `uk.synsets("раніше", pos="r")`.

### Як зіставити XML з повною карткою

| У WN-LMF | У словнику |
| --- | --- |
| `Synset.id`, `dc:source` | Сталий ID і посилання на сайт. Основне тлумачення міститься в `Definition`. |
| `Sense` | `dc:identifier` зберігає ID значення з `members` або `readings`, а `dc:description` — його власне тлумачення, якщо є. У Python використовуйте `sense.metadata()`. |
| `SynsetRelation` | Зв’язки між поняттями, зокрема ширші й вужчі поняття. |
| `SenseRelation` | Лексичні зв’язки. Для спеціальних типів, як-от `near_synonym` і `onset_of`, у полі `relType` стоїть `other`, а назву збережено у `dc:type`. Для `similar` це поле уточнює напрямок між головним і залежним прикметником. |
| `Example` | `dc:type` розрізняє засвідчені, адаптовані й укладені приклади. Авторство й джерело наведено за наявності відомостей. |

Для навігації XML містить і зворотні зв’язки. Він пропускає ребра та відповідники ILI із застереженням `restricted`, а також пропозиції. Довідкові англійські зіставлення прикметників залишаються у повних картках. Для аналізу рішень рецензентів, обмежень окремих тверджень, словникових посилань і всіх джерел користуйтеся JSONL або SQLite.

## Статус та цитування

Це дослідницька версія українського WordNet. Значення та зв’язки переглянули мовні моделі. Фахова лінгвістична перевірка триває. Прапорці `needs_review` і `held` допомагають відібрати картки, що потребують уваги.

Під час цитування вкажіть автора Dmytro Chaplynskyi, назву «Словко (Slovko) — набір даних українського WordNet» і версію знімка. DOI відповідного набору шукайте в `release.json` серед `publications` з `kind = "dataset"`. У `archived_datasets` перелічено інші знімки. Якщо DOI для вашої версії ще немає, вкажіть дату, контрольну суму файлу та [адресу словника](https://wordnet.lang.org.ua/).

Для власного внеску проєкту запропоновано CC BY 4.0. Відомості про запозичені матеріали й літературні цитати містяться в `DATA-RIGHTS.md`, `PRINCETON-WORDNET-LICENSE.txt` і `OPEN-ENGLISH-WORDNET-LICENSE.md`. Зберігайте ці файли разом із даними. [Політика проєкту](https://wordnet.lang.org.ua/data-license) · [Open English WordNet](https://github.com/globalwordnet/english-wordnet)
