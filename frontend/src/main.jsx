import React, { useRef } from 'react';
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
  return <a href="/" className="brand" aria-label="Словко · головна">
    <img src="/favicon.svg" alt="" width="34" height="34" /><strong>Словко</strong>
  </a>;
}

function App({ route }) {
  const release = useJson('/dataset');
  const main = useRef(null);
  return <>
    <a href="#main" className="skip" onClick={e => { e.preventDefault(); main.current?.focus(); }}>До вмісту</a>
    <header className="site-header"><div className="wrap header-inner">
      <div className="brand-group"><Brand /><span className="brand-description">Український WordNet</span></div>
      <nav aria-label="Головна навігація">
        <a href="/browse" aria-current={['browse','concept'].includes(route.view) ? 'page' : undefined}>Покажчик</a>
        <a href="/about" aria-current={route.view === 'about' ? 'page' : undefined}>Про дані</a>
        <a className="api-link" href={ROOT_API + '/docs'}><Code2 size={16} aria-hidden="true" /> API</a>
      </nav>
    </div></header>
    <main ref={main} id="main" tabIndex="-1">
      {route.view === 'home' && <Home release={release} />}
      {route.view === 'browse' && <Browse route={route} />}
      {route.view === 'concept' && <Concept key={route.id} route={route} />}
      {route.view === 'about' && <About release={release} />}
      {route.view === 'missing' && <div className="wrap inner-page"><h1>Сторінку не знайдено</h1><a href="/">На головну</a></div>}
    </main>
    <footer><div className="wrap footer-inner"><a className="footer-brand" href="/">Словко</a><span>Українська лексико-семантична мережа</span>
      {release.data?.publications?.length > 0 ? <a href="/about#citations">Як цитувати</a> : <a href="/about">Про випуск</a>}
      <a href="/news/launch/">Про запуск</a><a href={ROOT_API + '/docs'}>Документація API</a></div></footer>
  </>;
}
function followLegacyLink() {
  if (!location.hash.startsWith('#/')) return false;
  const route = parseRoute(location.hash);
  if (route.view === 'missing') return false;
  const target = route.view === 'concept' ? concept(route.id, route) : route.view === 'browse' ? browse(route)
    : route.view === 'about' ? '/about' : '/';
  location.replace(target);
  return true;
}

window.addEventListener('hashchange', followLegacyLink);
if (!followLegacyLink()) {
  const path = ['/index.html', '/slovko-3000-20261031.html'].includes(location.pathname) ? '/' : location.pathname;
  const route = parseRoute(location.hash.startsWith('#/') ? location.hash : path + location.search);
  createRoot(document.getElementById('root')).render(<App route={route} />);
}
