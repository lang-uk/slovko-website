import { ChevronRight, SlidersHorizontal } from 'lucide-react';
import { browse, concept, conceptCount, counted, filters, format, RequestState, SearchBox, Tags, useJson } from './common';

const PAGE_SIZE = 20;

function ResultsGroup({ title, items, route }) {
  if (!items.length) return null;
  return <section aria-label={title} className="result-group">
    <h2>{title}</h2>
    <ul className="result-list">{items.map(item => {
      const label = item.exact_lemmas[0] || item.label;
      const others = item.lemmas.filter(w => w !== label);
      return <li key={item.id}><a href={concept(item.id, route)} className="result-row">
        <div>
          <h3>{item.label_kind === 'description' ? 'Поняття за описом' : label}
            {others.length > 0 && <small> · {others.join(', ')}</small>}
          </h3>
          <p>{item.definition}</p>
          <Tags item={item} />
        </div><ChevronRight size={19} aria-hidden="true" />
      </a></li>;
    })}</ul>
  </section>;
}

function Pager({ data, route }) {
  if (data.total <= PAGE_SIZE && !route.offset) return null;
  const page = Math.floor(route.offset / PAGE_SIZE) + 1;
  return <nav className="pager" aria-label="Сторінки результатів">
    {route.offset > 0 && <a className="btn" href={browse({ ...route, offset: Math.max(0, route.offset - PAGE_SIZE) })}>Попередня</a>}
    <span>Сторінка {format(page)} з {format(Math.ceil(data.total / PAGE_SIZE))}</span>
    {route.offset + PAGE_SIZE < data.total && <a className="btn" href={browse({ ...route, offset: route.offset + PAGE_SIZE })}>Наступна</a>}
  </nav>;
}

export default function Browse({ route }) {
  const { q, filter, offset } = route;
  const params = new URLSearchParams({ q, filter, limit: PAGE_SIZE, offset });
  const result = useJson('/synsets?' + params);
  const data = result.data;
  const exact = data?.items.filter(item => item.exact_lemmas.length);
  const other = data?.items.filter(item => !item.exact_lemmas.length);
  return <div className="wrap inner-page browse-page">
    <p className="crumb"><a href="#/">Словко</a><span>/</span>Покажчик</p>
    <h1>{q ? 'Результати пошуку' : 'Покажчик понять'}</h1>
    <SearchBox key={q} initial={q} filter={filter} />
    <div className="filter-bar">
      <label htmlFor="filter"><SlidersHorizontal size={17} aria-hidden="true" />Показати</label>
      <select id="filter" value={filter} onChange={e => { location.hash = browse({ q, filter: e.target.value }); }}>
        {Object.entries(filters).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
      </select>
      {data && <span className="result-count" role="status">{conceptCount(data.total)}</span>}
    </div>
    {filter === 'disconnected' && <p className="context-note">Ці поняття доступні в пошуку. Усередині окремої гілки можна переходити за наявними зв’язками.</p>}
    {!data ? <RequestState result={result} /> : !data.items.length ? <div className="empty-state">
      <h2>{data.total ? 'На цій сторінці немає понять' : 'Збігів не знайдено'}</h2>
      <p>{data.total ? 'Поверніться до початку списку.' : 'Спробуйте інше слово, його частину або змініть фільтр.'}</p>
      <a className="btn" href={browse(data.total ? { q, filter } : {})}>{data.total ? 'Перша сторінка' : 'Усі поняття'}</a>
    </div> : <>
      {exact.length > 0 && <ResultsGroup title={'«' + q + '» · ' + counted(data.exact_total, 'значення', 'значення', 'значень')} items={exact} route={route} />}
      <ResultsGroup title={q ? (data.exact_total ? 'Інші збіги' : 'Збіги в описах, частинах слів та ID') : filters[filter]} items={other} route={route} />
      <Pager data={data} route={route} />
    </>}
  </div>;
}
