import { t, language, pageUrl, unprefixed, otherLanguageUrl } from './i18n';
import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Code2 } from 'lucide-react';
import '@fontsource-variable/inter';
import Home from './Home';
import Browse from './Browse';
import Concept from './Concept';
import About from './About';
import { browse, concept, parseRoute, ROOT_API, useJson } from './common';
import './style.css';

function Brand() {
  return <a href={pageUrl('/')} className="brand" aria-label={t('Словко · головна')}>
    <img src="/favicon.svg" alt="" width="34" height="34" /><strong>{t('Словко')}</strong>
  </a>;
}

function LanguageSwitch() {
  const [url, setUrl] = useState(otherLanguageUrl);
  useEffect(() => {
    const changed = () => setUrl(otherLanguageUrl());
    window.addEventListener('hashchange', changed);
    return () => window.removeEventListener('hashchange', changed);
  }, []);
  const other = language === 'en' ? 'uk' : 'en';
  const name = other === 'en' ? 'English' : 'Українська';
  return <a className="language-switch" href={url} lang={other} hrefLang={other} aria-label={name}>
    <span className="language-name">{name}</span><span className="language-code" aria-hidden="true">{other === 'en' ? 'EN' : 'УКР'}</span>
  </a>;
}

function App({ route }) {
  const release = useJson('/dataset');
  const main = useRef(null);
  return <>
    <a href="#main" className="skip" onClick={e => { e.preventDefault(); main.current?.focus(); }}>{t('До вмісту')}</a>
    <header className="site-header"><div className="wrap header-inner">
      <div className="brand-group"><Brand /><span className="brand-description">{t('Український WordNet')}</span></div>
      <nav aria-label={t('Головна навігація')}>
        <a href={pageUrl('/browse')} aria-current={['browse','concept'].includes(route.view) ? 'page' : undefined}>{t('Покажчик')}</a>
        <a href={pageUrl('/about')} aria-current={route.view === 'about' ? 'page' : undefined}>{t('Про дані')}</a>
        <a className="api-link" href={pageUrl(ROOT_API + '/docs')}><Code2 size={16} aria-hidden="true" /> API</a>
        <LanguageSwitch />
      </nav>
    </div></header>
    <main ref={main} id="main" tabIndex="-1">
      {route.view === 'home' && <Home release={release} />}
      {route.view === 'browse' && <Browse route={route} />}
      {route.view === 'concept' && <Concept key={route.id} route={route} />}
      {route.view === 'about' && <About release={release} />}
      {route.view === 'missing' && <div className="wrap inner-page"><h1>{t('Сторінку не знайдено')}</h1><a href={pageUrl('/')}>{t('На головну')}</a></div>}
    </main>
    <footer><div className="wrap footer-inner"><a className="footer-brand" href={pageUrl('/')}>{t('Словко')}</a><span>{t('Українська лексико-семантична мережа')}</span>
      {release.data?.publications?.length > 0 ? <a href={pageUrl('/about#citations')}>{t('Як цитувати')}</a> : <a href={pageUrl('/about')}>{t('Про випуск')}</a>}
      <a href={pageUrl('/data-guide')}>{t('Як працювати з даними')}</a>
      <a href={pageUrl('/data-license')}>{t('Ліцензія даних і цитати')}</a>
      <a href={pageUrl('/news/launch/')}>{t('Про запуск')}</a><a href={pageUrl(ROOT_API + '/docs')}>{t('Документація API')}</a></div></footer>
  </>;
}
function followLegacyLink() {
  if (!location.hash.startsWith('#/')) return false;
  const route = parseRoute(location.hash);
  if (route.view === 'missing') return false;
  const target = route.view === 'concept' ? concept(route.id, route) : route.view === 'browse' ? browse(route)
    : pageUrl(route.view === 'about' ? '/about' : '/');
  location.replace(target);
  return true;
}

document.documentElement.lang = language;
window.addEventListener('hashchange', followLegacyLink);
if (!followLegacyLink()) {
  const current = unprefixed(location.pathname);
  const path = ['/index.html', '/slovko-3000-20261031.html'].includes(current) ? '/' : current;
  const route = parseRoute(location.hash.startsWith('#/') ? location.hash : path + location.search);
  createRoot(document.getElementById('root')).render(<App route={route} />);
}
