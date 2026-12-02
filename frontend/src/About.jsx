import { Citation } from './Citation';
import { browse, concept, conceptCount, counted, format, partsOfSpeech, RequestState, ROOT_API } from './common';

export default function About({ release }) {
  const data = release.data;
  if (!data) return <div className="wrap inner-page"><RequestState result={release} /></div>;
  const s = data.stats;
  const archived = data.archived_datasets || [];
  const publications = [...data.publications, ...archived];
  const stats = [
    ['Іменникових понять', s.nodes, browse({ pos: 'n' })],
    ['Зі шляхом до кореня', s.connected, browse({ pos: 'n', filter: 'connected' })],
    ['Без шляху до кореня', s.disconnected, browse({ pos: 'n', filter: 'disconnected' })],
    ['З дібраними українськими словами', s.with_members, browse({ pos: 'n', filter: 'members' })],
    ['Поки що лише з описом', s.without_members, browse({ pos: 'n', filter: 'empty' })],
    ['Із застереженнями попереднього аудиту', s.held, browse({ pos: 'n', filter: 'held' })],
  ];
  return <div className="wrap inner-page about">
    <p className="crumb"><a href="/">Словко</a><span>/</span>Про дані</p><h1>Про дані</h1>
    <p className="lead">Словко об’єднує українські слова за значеннями. Одне слово може входити до кількох понять, а одне поняття може мати кілька назв.</p>
    <div className="about-grid"><div>
      {publications.length > 0 && <section id="citations" aria-labelledby="citations-heading">
        <h2 id="citations-heading">Як цитувати Словко</h2>
        {!data.publications.some(r => r.kind === 'dataset') && <p>Цей випуск даних поки що не має DOI. На окреме значення можна послатися за постійною адресою картки.</p>}
        <ul>{publications.map(record => <li key={record.doi}>
          <strong>{archived.includes(record) ? 'Набір даних іншого випуску' : record.kind === 'dataset' ? 'Набір даних' : 'Код сайту та API'}</strong><br />
          <Citation record={record} /><br />
          <small>{record.files_access === 'open' ? 'Архів доступний для завантаження.' : 'Доступ до завантаження архіву обмежено.'}
            {' '}{record.license ? 'Ліцензія ' + record.license + '.' : 'Ліцензію на файли ще не обрано.'}</small>
        </li>)}</ul>
      </section>}
      <section><h2>Іменниковий випуск</h2><p>У цій чернетці {format(s.nodes)} іменникових понять і {format(s.members)} входження слів у них. Вона охоплює лише частину української лексики. Порядок у покажчику залежить від місця в дереві, а в пошуку — від збігу із запитом.</p>
        <p>Наприклад, слово <a href={browse({ q: 'чай' })}>чай</a> називає і напій, і висушене листя для його приготування. Кожне з цих значень має власну картку.</p>
      </section>
      {data.pilots?.length > 0 && <section><h2>Дієслова й прикметники</h2>
        <p>Дві мовні моделі переглянули нові значення за словниковими джерелами. На картках є тлумачення, приклади з авторством або назвою джерела та результати перевірки запропонованих пар. Фахова перевірка ще попереду.</p>
        <ul>{data.pilots.map(p => <li key={p.pos}><a href={browse({ pos: p.pos })}>{partsOfSpeech[p.pos]}</a> · {conceptCount(p.concepts)}, {counted(p.senses, 'значення слова', 'значення слів', 'значень слів')}.
          {' '}З перевірених пар прийнято {p.decisions.accepted}, {p.pos === 'v' ? 'відхилено ' + p.decisions.rejected : 'розмежовано ' + p.decisions.separate}, відкладено {p.decisions.pending}.</li>)}</ul>
        <p>У пошуку <a href={browse({ q: 'писати', pos: 'v' })}>«писати»</a> можна порівняти письмо від руки й створення картини. Для прикметника <a href={browse({ q: 'новий', pos: 'a' })}>«новий»</a> знайдете цитату з Михайла Коцюбинського й перехід до «давній». Шлях до «сутності» перевіряли лише для іменників.</p>
      </section>}
      <section><h2>Як читати дерево</h2><p>Ширше поняття охоплює вужче. Від слова можна підніматися до дедалі загальніших понять, аж до основного кореня <a href={concept(data.root.id)}>«сутність»</a>. Іноді поняття має кілька батьків.</p>
        <p>Для {format(s.disconnected)} понять шлях до кореня ще не підтверджено. Їх можна знайти за словом, описом або ID та переглянути зв’язки всередині гілки. Для {format(s.without_members)} понять українське слово ще не дібрали. Пошук знаходить їхні описи.</p></section>
      <section><h2>Хто перевіряв значення</h2><p>Мовні моделі запропонували й переглянули слова, тлумачення та зв’язки. Окрема технічна перевірка підтвердила кількість записів і шляхи в дереві. Значення ще потребують перевірки фахівцями.</p>
        <p>Частина старіших записів має додаткові висновки аудиту. Вони стосуються конкретних слів, визначень чи зв’язків. На картці видно, що саме викликало сумнів. Окремо позначено запропоновані зв’язки, які ще очікують на рішення.</p>
        <p>Засвідчені приклади походять із джерел. Адаптовані приклади відредаговано, а створені — спеціально складено для ілюстрації.</p></section>
      <section><h2>Словники та відповідники</h2><p>Картка зберігає зв’язки з Princeton WordNet та міжмовним індексом ILI. Коли є відповідні ідентифікатори, можна перейти до Open English WordNet, Wikidata й Вікіпедії. Біля похідного посилання вказано, як його знайдено.</p>
        <p>СУМ-20 дає словникові статті, ВЕСУМ — пошук словоформ, а УЛІФ — доступ до «Словників України». Збіг заголовного слова може охоплювати кілька значень. Близькі за змістом слова й прийняті назви поняття подано окремо.</p></section>
      <section><h2>Статус публікації</h2>{data.public_edition
        ? <p>Це публічна дослідницька версія Словка. У маніфесті цієї ревізії перевірку прав на матеріали джерел позначено як відкладену. Загальну ліцензію на набір у маніфесті не зазначено. Джерела конкретного значення можна переглянути на його картці.</p>
        : <p>Це локальна версія для ознайомлення та дослідницького перегляду. Ліцензію на набір ще не призначено. Відкрита публікація можлива після перевірки прав на матеріали джерел.</p>}</section>
    </div><aside className="release-panel"><h2>Покриття іменників</h2>
      <dl>{stats.map(([label, count, url]) => <div key={label}><dt><a href={url}>{label}</a></dt><dd>{format(count)}</dd></div>)}</dl>
      <h3>Ревізія</h3><code>{data.revision}</code><p>Перевірено {new Intl.DateTimeFormat('uk-UA', { dateStyle: 'long' }).format(new Date(data.verified_at))}</p>
      <a href={ROOT_API + '/dataset'}>Метадані випуску (JSON)</a>
    </aside></div>
  </div>;
}
