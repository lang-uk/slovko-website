import { t, language, locale, localizeLabels, pageUrl, unprefixed } from './i18n';
import { useEffect, useId, useState } from 'react';
import { AlertCircle, Search, X } from 'lucide-react';
import ukrainianLabels from '../../lexicon/labels.json';

const labels = localizeLabels(ukrainianLabels);
export const ROOT_API = '/api/v1';
export const { partsOfSpeech, pilotParts } = labels;
export const filters = {
  all: t('Усі поняття'),
  members: t('З українськими словами'),
  empty: t('Без дібраного слова'),
  connected: t('Зі шляхом до кореня'),
  disconnected: t('Без шляху до кореня'),
  held: t('Із застереженнями аудиту'),
  review: t('Потребують перевірки'),
};
const numberFormat = new Intl.NumberFormat(locale, { useGrouping: 'always' });
const pluralRules = new Intl.PluralRules(language);
export const format = n => numberFormat.format(n);
export function counted(n, one, few, many) {
  const form = pluralRules.select(n);
  return format(n) + ' ' + ({ one, few }[form] || many);
}
export const conceptCount = n => counted(n, t('поняття'), t('поняття'), t('понять'));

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
  const path = unprefixed(url.pathname);
  const params = url.searchParams;
  const filter = Object.hasOwn(filters, params.get('filter')) ? params.get('filter') : 'all';
  const q = params.get('q') || '';
  const pos = Object.hasOwn(partsOfSpeech, params.get('pos')) ? params.get('pos') : 'all';
  const offset = Number(params.get('offset') || 0);
  const context = { q, filter, pos, offset: Number.isSafeInteger(offset) && offset >= 0 && offset <= 2147483647 ? offset : 0 };
  if (path === '/') return { view: 'home', ...context };
  if (path === '/about') return { view: 'about', ...context };
  if (path.startsWith('/concept/')) {
    try {
      return { view: 'concept', id: decodeURIComponent(path.slice(9)), ...context };
    } catch {
      return { view: 'missing', ...context };
    }
  }
  if (path === '/browse') {
    return { view: params.has('id') ? 'concept' : 'browse', id: params.get('id'), ...context };
  }
  return { view: 'missing', ...context };
}

function suffix({ q = '', filter = 'all', pos = 'all', offset = 0 } = {}) {
  const params = new URLSearchParams();
  if (q) params.set('q', q);
  if (filter !== 'all') params.set('filter', filter);
  if (pos !== 'all') params.set('pos', pos);
  if (offset) params.set('offset', String(offset));
  return params.size ? '?' + params : '';
}
export const browse = (context = {}) => pageUrl('/browse') + suffix(context);
export const concept = (id, context) => pageUrl('/concept/' + encodeURIComponent(id)) + suffix(context);

export function SearchBox({ initial = '', filter = 'all', pos = 'all', hero = false }) {
  const [value, setValue] = useState(initial);
  const id = useId();
  function submit(event) {
    event.preventDefault();
    window.location.assign(browse({ q: value.trim(), filter, pos }));
  }
  return <form className={'search-box' + (hero ? ' hero-search' : '')} role="search" onSubmit={submit}>
    <label htmlFor={id} className="sr-only">{t('Слово, опис або ідентифікатор поняття')}</label>
    <div className="search-input">
      <Search size={21} aria-hidden="true" />
      <input id={id} type="text" inputMode="search" enterKeyHint="search" maxLength="200" autoComplete="off"
        value={value} onChange={event => setValue(event.target.value)} placeholder={t('Введіть слово, опис або ID')} />
      {value && <button className="clear" type="button" aria-label={t('Очистити поле')} onClick={() => {
        setValue('');
        document.getElementById(id)?.focus();
      }}><X size={17} aria-hidden="true" /></button>}
    </div>
    <button type="submit" className="btn primary">{t('Знайти')}</button>
  </form>;
}

export function RequestState({ result, back = browse() }) {
  if (!result.error) return <p className="loading" role="status">{t('Завантажуємо словник…')}</p>;
  const missing = result.error.status === 404;
  const message = missing ? t('Поняття не знайдено') :
    result.error.status === 503 ? t('Випуск ще не завантажено') :
    result.error.status === 422 ? t('Перевірте параметри пошуку') : t('Не вдалося завантажити дані');
  return <section className="notice error" role="alert"><AlertCircle aria-hidden="true" /><div>
    <h2>{message}</h2>
    <p>{missing ? t('Перевірте ідентифікатор або знайдіть потрібне слово через пошук.') :
      result.error.status === 422 ? t('Запит може містити до 200 символів.') : t('Спробуйте відкрити словник ще раз.')}</p>
    {missing || result.error.status === 422 ? <a href={back}>{t('До покажчика')}</a> :
      <button className="text-button" onClick={result.retry}>{t('Спробувати ще раз')}</button>}
  </div></section>;
}

export function Tags({ item }) {
  const tags = [];
  if (pilotParts[item.pos]) tags.push(pilotParts[item.pos], t('Пілот'));
  if (item.connected === false) tags.push(t('Без шляху до кореня'));
  if (item.label_kind === 'description') tags.push(t('Опис поняття'));
  if (item.held) tags.push(t('Застереження аудиту'));
  else if (item.needs_review) tags.push(t('Потребує перевірки'));
  return tags.length > 0 && <div className="tags">{tags.map(t => <span key={t}>{t}</span>)}</div>;
}

export const { sourceNames, linkKinds, relationNames, pilotRelations, pairOutcomes } = labels;

export function DictionaryLinks({ node }) {
  if (!node.dictionary_entries.length) return null;
  return <section className="detail-block">
    <h2>{t('Слова у словниках')}</h2><p className="muted">{t('Збіги за написанням слова. В одній статті може бути кілька значень.')}</p>
    {node.lemmas.map(lemma => {
      const all = node.dictionary_entries.filter(e => e.lemma === lemma);
      const entries = [...new Map(all.map(e => [e.source + e.key, e])).values()];
      return entries.length > 0 && <div className="dict-line" key={lemma}><strong lang="uk">{lemma}</strong>
        <div className="source-links">{entries.map(e => <a href={e.url} key={e.source + e.key} rel="noreferrer">
          {sourceNames[e.source]} · {e.source === 'sum' ? e.key : linkKinds[e.link_kind]}</a>)}</div></div>;
    })}
  </section>;
}

export const statuses = {
  reviewed: t('Переглянуто моделями'), needs_alignment_review: t('Потребує перевірки відповідників'),
  needs_membership_review: t('Потребує перевірки складу слів'), needs_contrast_review: t('Потребує розмежування значень'),
  needs_review: t('Потребує перевірки'), provisional: t('Попередній запис'), disputed: t('Є розбіжності'),
};
