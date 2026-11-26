import { useEffect, useId, useState } from 'react';
import { AlertCircle, Search, X } from 'lucide-react';

export const ROOT_API = '/api/v1';
export const filters = {
  all: 'Усі поняття',
  members: 'З українськими словами',
  empty: 'Без дібраного слова',
  connected: 'Зі шляхом до кореня',
  disconnected: 'Без шляху до кореня',
  held: 'Із застереженнями аудиту',
  review: 'Потребують перевірки',
};
export const format = n => new Intl.NumberFormat('uk-UA', { useGrouping: 'always' }).format(n);
export function counted(n, one, few, many) {
  const form = new Intl.PluralRules('uk').select(n);
  return format(n) + ' ' + ({ one, few }[form] || many);
}
export const conceptCount = n => counted(n, 'поняття', 'поняття', 'понять');

export function useJson(path) {
  const [state, setState] = useState({});
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const res = await fetch(ROOT_API + path, { signal: controller.signal, headers: { Accept: 'application/json' } });
        if (!res.ok) throw Object.assign(new Error(), { status: res.status });
        const data = await res.json();
        if (!controller.signal.aborted) setState({ path, attempt, data });
      } catch (error) {
        if (!controller.signal.aborted) setState({ path, attempt, error });
      }
    }
    load();
    return () => controller.abort();
  }, [path, attempt]);
  return {
    ...(state.path === path && state.attempt === attempt ? state : {}),
    retry: () => setAttempt(a => a + 1),
  };
}

export function parseRoute(hash) {
  const value = hash.replace(/^#/, '') || '/';
  const url = new URL(value.startsWith('/') ? '.' + value : './missing', 'https://slovko.invalid');
  const params = url.searchParams;
  const filter = Object.hasOwn(filters, params.get('filter')) ? params.get('filter') : 'all';
  const q = params.get('q') || '';
  const offset = Number(params.get('offset') || 0);
  const context = { q, filter, offset: Number.isSafeInteger(offset) && offset >= 0 && offset <= 2147483647 ? offset : 0 };
  if (url.pathname === '/') return { view: 'home', ...context };
  if (url.pathname === '/about') return { view: 'about', ...context };
  if (url.pathname.startsWith('/concept/')) {
    try {
      return { view: 'concept', id: decodeURIComponent(url.pathname.slice(9)), ...context };
    } catch {
      return { view: 'missing', ...context };
    }
  }
  if (url.pathname === '/browse') {
    return { view: params.has('id') ? 'concept' : 'browse', id: params.get('id'), ...context };
  }
  return { view: 'missing', ...context };
}

function suffix({ q = '', filter = 'all', offset = 0 } = {}) {
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if (filter !== 'all') params.set('filter', filter);
  if (offset) params.set('offset', String(offset));
  return params.size ? '?' + params : '';
}
export const browse = (context = {}) => '#/browse' + suffix(context);
export const concept = (id, context) => '#/concept/' + encodeURIComponent(id) + suffix(context);

export function SearchBox({ initial = '', filter = 'all', hero = false }) {
  const [value, setValue] = useState(initial);
  const id = useId();
  function submit(event) {
    event.preventDefault();
    window.location.hash = browse({ q: value.trim(), filter });
  }
  return <form className={'search-box' + (hero ? ' hero-search' : '')} role="search" onSubmit={submit}>
    <label htmlFor={id} className="sr-only">Слово, опис або ідентифікатор поняття</label>
    <div className="search-input">
      <Search size={21} aria-hidden="true" />
      <input id={id} type="text" inputMode="search" enterKeyHint="search" maxLength="200" autoComplete="off"
        value={value} onChange={event => setValue(event.target.value)} placeholder="Введіть слово, опис або ID" />
      {value && <button className="clear" type="button" aria-label="Очистити поле" onClick={() => {
        setValue('');
        document.getElementById(id)?.focus();
      }}><X size={17} aria-hidden="true" /></button>}
    </div>
    <button type="submit" className="btn primary">Знайти</button>
  </form>;
}

export function RequestState({ result, back = '#/browse' }) {
  if (!result.error) return <p className="loading" role="status">Завантажуємо словник…</p>;
  const missing = result.error.status === 404;
  const message = missing ? 'Поняття не знайдено' :
    result.error.status === 503 ? 'Випуск ще не завантажено' :
    result.error.status === 422 ? 'Перевірте параметри пошуку' : 'Не вдалося завантажити дані';
  return <section className="notice error" role="alert"><AlertCircle aria-hidden="true" /><div>
    <h2>{message}</h2>
    <p>{missing ? 'Перевірте ідентифікатор або знайдіть потрібне слово через пошук.' :
      result.error.status === 422 ? 'Запит може містити до 200 символів.' : 'Спробуйте відкрити словник ще раз.'}</p>
    {missing || result.error.status === 422 ? <a href={back}>До покажчика</a> :
      <button className="text-button" onClick={result.retry}>Спробувати ще раз</button>}
  </div></section>;
}

export function Tags({ item }) {
  const tags = [];
  if (!item.connected) tags.push('Без шляху до кореня');
  if (item.label_kind === 'description') tags.push('Опис поняття');
  if (item.held) tags.push('Застереження аудиту');
  else if (item.needs_review) tags.push('Потребує перевірки');
  return tags.length > 0 && <div className="tags">{tags.map(t => <span key={t}>{t}</span>)}</div>;
}

export const sourceNames = {
  sum: 'СУМ-20', vesum: 'ВЕСУМ', ulif: 'УЛІФ', pwn: 'Princeton WordNet 3.1',
  ili: 'Міжмовний індекс (ILI)', oewn: 'Open English WordNet', wikidata: 'Wikidata',
  ukwikt: 'Вікісловник', synonimy_info: 'Словник синонімів', antonimy_info: 'Словник антонімів',
  external_fragment: 'Зовнішнє джерело', ukwn: 'Словко', grac: 'ГРАК',
};

export const statuses = {
  reviewed: 'Переглянуто моделями', needs_alignment_review: 'Потребує перевірки відповідників',
  needs_membership_review: 'Потребує перевірки складу слів', needs_contrast_review: 'Потребує розмежування значень',
  needs_review: 'Потребує перевірки', provisional: 'Попередній запис', disputed: 'Є розбіжності',
};
