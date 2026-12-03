import { t, pageUrl } from './i18n';
import { ChevronRight, SlidersHorizontal } from 'lucide-react';
import { browse, concept, conceptCount, counted, filters, format, partsOfSpeech, pilotParts, RequestState, SearchBox, Tags, useJson } from './common';

const PAGE_SIZE = 20;
const nounFilters = new Set(['connected', 'disconnected', 'empty', 'held']);

function ResultsGroup({ title, items, route }) {
  if (!items.length) return null;
  return <section aria-label={title} className="result-group">
    <h2>{title}</h2>
    <ul className="result-list">{items.map(item => {
      const label = item.exact_lemmas[0] || item.label;
      const others = item.lemmas.filter(w => w !== label);
      const described = item.label_kind === 'description';
      return <li key={item.id} className="h-entry"><a href={concept(item.id, route)} className="result-row">
        <div>
          <h3>
            <data className="u-url u-uid" value={concept(item.id)}>
              <span lang={described ? undefined : 'uk'} className={described ? undefined : 'p-name'}>{described ? t('Поняття за описом') : label}</span>
            </data>
            {others.length > 0 && <small lang="uk"> · {others.join(', ')}</small>}
          </h3>
          <p lang="uk" className={described ? 'p-summary p-name' : 'p-summary'}>{item.definition}</p>
          <Tags item={item} />
        </div><ChevronRight size={19} aria-hidden="true" />
      </a></li>;
    })}</ul>
  </section>;
}

function Pager({ data, route }) {
  if (data.total <= PAGE_SIZE && !route.offset) return null;
  const page = Math.floor(route.offset / PAGE_SIZE) + 1;
  return <nav className="pager" aria-label={t('Сторінки результатів')}>
    {route.offset > 0 && <a className="btn" href={browse({ ...route, offset: Math.max(0, route.offset - PAGE_SIZE) })}>{t('Попередня')}</a>}
    <span>{t('Сторінка {page} з {total}', { page: format(page), total: format(Math.ceil(data.total / PAGE_SIZE)) })}</span>
    {route.offset + PAGE_SIZE < data.total && <a className="btn" href={browse({ ...route, offset: route.offset + PAGE_SIZE })}>{t('Наступна')}</a>}
  </nav>;
}

export default function Browse({ route }) {
  const { q, filter, pos, offset } = route;
  const params = new URLSearchParams({ q, filter, pos, limit: PAGE_SIZE, offset });
  const result = useJson('/synsets?' + params);
  const data = result.data;
  const exact = data?.items.filter(item => item.exact_lemmas.length);
  const other = data?.items.filter(item => !item.exact_lemmas.length);
  return <div className="wrap inner-page browse-page h-feed">
    <p className="crumb"><a href={pageUrl('/')}>{t('Словко')}</a><span>/</span>{t('Покажчик')}</p>
    <h1 className="p-name">{q ? t('Результати пошуку') : t('Покажчик понять')}</h1>
    <SearchBox key={q} initial={q} filter={filter} pos={pos} />
    <div className="filter-bar">
      <div className="filter-field"><label htmlFor="pos">{t('Частина мови')}</label>
        <select id="pos" value={pos} onChange={e => {
          const next = e.target.value;
          location.assign(browse({ q, pos: next, filter: pilotParts[next] && nounFilters.has(filter) ? 'all' : filter }));
        }}>
          {Object.entries(partsOfSpeech).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
        </select>
      </div>
      <div className="filter-field"><label htmlFor="filter"><SlidersHorizontal size={15} aria-hidden="true" />{t('Показати')}</label>
        <select id="filter" value={filter} onChange={e => { location.assign(browse({ q, pos, filter: e.target.value })); }}>
          {Object.entries(filters).map(([value, name]) => <option key={value} value={value}
            disabled={Boolean(pilotParts[pos]) && nounFilters.has(value)}>{name}</option>)}
        </select>
      </div>
      {data && <span className="result-count" role="status">{conceptCount(data.total)}</span>}
    </div>
    {filter === 'disconnected' && <p className="context-note">{t('Ці поняття доступні в пошуку. Усередині окремої гілки можна переходити за наявними зв’язками.')}</p>}
    {!data ? <RequestState result={result} /> : !data.items.length ? <div className="empty-state">
      <h2>{data.total ? t('На цій сторінці немає понять') : t('Збігів не знайдено')}</h2>
      <p>{data.total ? t('Поверніться до початку списку.') : t('Спробуйте інше слово, його частину або змініть фільтр.')}</p>
      <a className="btn" href={browse(data.total ? { q, filter, pos } : {})}>{data.total ? t('Перша сторінка') : t('Усі поняття')}</a>
    </div> : <>
      {exact.length > 0 && <ResultsGroup title={'«' + q + '» · ' + counted(data.exact_total, t('значення'), t('значення'), t('значень'))} items={exact} route={route} />}
      <ResultsGroup title={q ? (data.exact_total ? t('Інші збіги') : t('Збіги в описах, частинах слів та ID')) : filters[filter]} items={other} route={route} />
      <Pager data={data} route={route} />
    </>}
  </div>;
}
