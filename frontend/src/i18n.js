import english from '../../lexicon/english.json';

export const language = /^\/en(?:\/|$)/.test(location.pathname) ? 'en' : 'uk';
export const locale = language === 'en' ? 'en-GB' : 'uk-UA';
export function t(message, values) {
  const copy = language === 'en' ? (english[message] ?? message) : message;
  return values ? copy.replace(/\{(\w+)\}/g, (_, key) => values[key]) : copy;
}

export function localizeLabels(value) {
  if (typeof value === 'string') return t(value);
  if (Array.isArray(value)) return value.map(localizeLabels);
  return Object.fromEntries(Object.entries(value).map(([key, label]) => [key, localizeLabels(label)]));
}

export function unprefixed(path) {
  return path.replace(/^\/en(?=\/|$)/, '') || '/';
}

export function pageUrl(path, lang = language) {
  return lang === 'en' ? '/en' + path : path;
}

export function otherLanguageUrl() {
  let path = unprefixed(location.pathname);
  if (['/index.html', '/slovko-3000-20261031.html'].includes(path)) path = '/';
  return pageUrl(path, language === 'en' ? 'uk' : 'en') + location.search + location.hash;
}
