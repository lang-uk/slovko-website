import { useEffect } from 'react';
import { t, language, locale, pageUrl } from './i18n';
import { Citation } from './Citation';
import { browse, concept, conceptCount, counted, format, partsOfSpeech, RequestState, ROOT_API } from './common';

export default function About({ release }) {
  const data = release.data;
  useEffect(() => {
    // The server's fragment target is replaced while the dataset loads.
    if (data && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView({ block: 'center' });
  }, [data]);
  if (!data) return <div className="wrap inner-page"><RequestState result={release} /></div>;
  const s = data.stats;
  const total = (data.pilots || []).reduce((count, pilot) => count + pilot.concepts, s.nodes);
  const dataset = data.publications.find(record => record.kind === 'dataset');
  const archived = data.archived_datasets || [];
  const publications = [...data.publications, ...archived];
  const stats = [
    [t('Іменникових понять'), s.nodes, browse({ pos: 'n' })],
    [t('Зі шляхом до кореня'), s.connected, browse({ pos: 'n', filter: 'connected' })],
    [t('Без шляху до кореня'), s.disconnected, browse({ pos: 'n', filter: 'disconnected' })],
    [t('З дібраними українськими словами'), s.with_members, browse({ pos: 'n', filter: 'members' })],
    [t('Поки що лише з описом'), s.without_members, browse({ pos: 'n', filter: 'empty' })],
    [t('Із застереженнями попереднього аудиту'), s.held, browse({ pos: 'n', filter: 'held' })],
  ];
  return <div className="wrap inner-page about">
    <p className="crumb"><a href={pageUrl('/')}>{t('Словко')}</a><span>/</span>{t('Про дані')}</p><h1>{t('Про дані')}</h1>
    <p className="lead">{t('Словко об’єднує українські слова за значеннями. Одне слово може входити до кількох понять, а одне поняття може мати кілька назв.')}</p>
    <div className="about-grid"><div>
      {publications.length > 0 && <section id="citations" aria-labelledby="citations-heading">
        <h2 id="citations-heading">{t('Як цитувати Словко')}</h2>
        {!dataset && <p>{t('Цей випуск даних поки що не має DOI. На окреме значення можна послатися за постійною адресою картки.')}</p>}
        <ul>{publications.map(record => <li key={record.doi}>
          <strong>{archived.includes(record) ? t('Архів даних') : record.kind === 'dataset' ? t('Набір даних') : t('Код сайту та API')}
            {record.concepts != null && ' · ' + conceptCount(record.concepts)}</strong><br />
          <Citation record={record} />
          {record.files_access === 'open' && record.download_url &&
            <><br /><a href={record.download_url}>{t('Завантажити ZIP із Zenodo')} · {record.version}</a></>}
          {record.release_notes_url && <> · <a href={record.release_notes_url}>{t('Зміни у випуску')}</a></>}
        </li>)}</ul>
        <p><a href={pageUrl('/data-guide')}>{t('Як працювати з архівом · SQLite, JSONL і Python (wn)')}</a></p>
      </section>}
      <section aria-labelledby="publication-status"><h2 id="publication-status">{t('Статус публікації')}</h2>
        <p>{dataset ? t('Це публічна дослідницька версія Словка. Цей випуск даних опубліковано в Zenodo.')
          : t('Це публічна дослідницька версія Словка. На сайті доступно {concepts}.', { concepts: conceptCount(total) })}</p>
        {dataset?.files_access === 'open' ? (
          <p><a href={dataset.download_url || dataset.url}>{t('Завантажити повний набір даних із Zenodo')}</a></p>
        ) : (
          <p>{t('Для наукових досліджень поточний набір даних можна отримати за запитом.')} <a href={'https://lang.org.ua/' + language + '/contacts/'}>{t('Надішліть запит через контактну форму Lang-UK.')}</a></p>
        )}
      </section>
      <section><h2>{t('Іменниковий випуск')}</h2><p>{t('Іменникова частина словника охоплює {concepts}. Загальна кількість значень слів у цих поняттях — {members}. Вона охоплює лише частину української лексики. Порядок у покажчику залежить від місця в дереві, а в пошуку — від збігу із запитом.', { concepts: conceptCount(s.nodes), members: format(s.members) })}</p>
        <p>{t('Наприклад, слово')} <a href={browse({ q: 'чай' })}>чай</a> {t('називає і напій, і висушене листя для його приготування. Кожне з цих значень має власну картку.')}</p>
      </section>
      {data.pilots?.length > 0 && <section><h2>{t('Дослідні добірки')}</h2>
        <p>{t('Кожне нове значення пройшло два модельні перегляди за словниковими джерелами й прикладами вживання. На картках є тлумачення, приклади з авторством або назвою джерела та результати перевірки запропонованих пар. Фахова перевірка ще попереду.')}</p>
        <ul>{data.pilots.map(p => <li key={p.pos}><a href={browse({ pos: p.pos })}>{partsOfSpeech[p.pos]}</a> · {conceptCount(p.concepts)}, {counted(p.senses, t('значення слова'), t('значення слів'), t('значень слів'))}.
          {' '}{t('З перевірених пар прийнято')} {p.decisions.accepted}{p.decisions.rejected != null && t(', відхилено') + ' ' + p.decisions.rejected}{p.decisions.separate != null && t(', розмежовано') + ' ' + p.decisions.separate}{t(', відкладено')} {p.decisions.pending}.</li>)}</ul>
        <p>{t('У пошуку')} <a href={browse({ q: 'писати', pos: 'v' })}>«писати»</a> {t('можна порівняти письмо від руки й створення картини. Для прикметника')} <a href={browse({ q: 'новий', pos: 'a' })}>«новий»</a> {t('знайдете цитату з Михайла Коцюбинського й перехід до «давній». Шлях до «сутності» перевіряли лише для іменників.')}</p>
        {data.pilots.some(p => p.pos === 'r') && <p>{t('У прислівника')} <a href={browse({ q: 'раніше', pos: 'r' })}>«раніше»</a> {t('можна порівняти чотири значення. Приклади вживання прислівників узято із СУМ-20, СУМ-11, Словника синонімів, українського Вікісловника, корпусів PluG і Kobza, Вікіпедії, новин і стенограм Верховної Ради.')}</p>}
      </section>}
      <section><h2>{t('Як читати дерево')}</h2><p>{t('Ширше поняття охоплює вужче. Від слова можна підніматися до дедалі загальніших понять, аж до основного кореня')} <a href={concept(data.root.id)}>«сутність»</a>{t('. Іноді поняття має кілька батьків.')}</p>
        <p>{t('У гілках без перевіреного шляху до кореня можна знайти {branches} за словом, описом або ID та переглянути місцеві зв’язки. Пошук за описом охоплює й {descriptions} без українського заголовного слова.', { branches: conceptCount(s.disconnected), descriptions: conceptCount(s.without_members) })}</p></section>
      <section><h2>{t('Хто перевіряв значення')}</h2><p>{t('Мовні моделі запропонували й переглянули слова, тлумачення та зв’язки. Окрема технічна перевірка підтвердила кількість записів і шляхи в дереві. Значення ще потребують перевірки фахівцями.')}</p>
        <p id="acknowledgment" className="subtle">{t('Під час роботи над Словком ми користувалися моделями OpenAI за академічною передплатою.')}</p>
        <p>{t('Частина старіших записів має додаткові висновки аудиту. Вони стосуються конкретних слів, визначень чи зв’язків. На картці видно, що саме викликало сумнів. Окремо позначено запропоновані зв’язки, які ще очікують на рішення.')}</p>
        <p>{t('Засвідчені приклади походять із джерел. Адаптовані приклади відредаговано, а створені — спеціально складено для ілюстрації.')}</p></section>
      <section><h2>{t('Словники та відповідники')}</h2><p>{t('Картка зберігає зв’язки з Princeton WordNet та міжмовним індексом ILI. Коли є відповідні ідентифікатори, можна перейти до Open English WordNet, Wikidata й Вікіпедії. Біля похідного посилання вказано, як його знайдено.')}</p>
        <p>{t('СУМ-20 дає словникові статті, ВЕСУМ — пошук словоформ, а УЛІФ — доступ до «Словників України». Збіг заголовного слова може охоплювати кілька значень. Близькі за змістом слова й прийняті назви поняття подано окремо.')}</p></section>
    </div><aside className="release-panel"><h2>{t('Покриття іменників')}</h2>
      <dl>{stats.map(([label, count, url]) => <div key={label}><dt><a href={url}>{label}</a></dt><dd>{format(count)}</dd></div>)}</dl>
      <h3>{t('Ревізія')}</h3><code>{data.revision}</code><p>{t('Перевірено')} {new Intl.DateTimeFormat(locale, { dateStyle: 'long' }).format(new Date(data.verified_at))}</p>
      <a href={ROOT_API + '/dataset'}>{t('Метадані випуску (JSON)')}</a>
      <p><a href={pageUrl('/data-license')}>{t('Ліцензія даних і цитати')}</a></p>
    </aside></div>
  </div>;
}
