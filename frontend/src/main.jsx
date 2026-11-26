import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Code2 } from 'lucide-react';
import '@fontsource-variable/inter';
import Home from './Home';
import Browse from './Browse';
import Concept from './Concept';
import About from './About';
import { parseRoute, ROOT_API, useJson } from './common';
import './style.css';

function Brand() {
  return <a href="#/" className="brand" aria-label="Словко · головна">
    <img src="/favicon.svg" alt="" width="34" height="34" /><strong>Словко</strong>
  </a>;
}

function App() {
  const [hash, setHash] = useState(location.hash);
  const route = parseRoute(hash);
  const release = useJson('/dataset');
  const main = useRef(null);
  useEffect(() => {
    function change() {
      setHash(location.hash);
      window.scrollTo(0, 0);
      main.current?.focus({ preventScroll: true });
    }
    window.addEventListener('hashchange', change);
    return () => window.removeEventListener('hashchange', change);
  }, []);
  useEffect(() => {
    const names = { home: 'Словник значень', browse: route.q || 'Покажчик понять', about: 'Про дані', concept: route.id, missing: 'Сторінку не знайдено' };
    document.title = names[route.view] + ' · Словко';
  }, [hash, route.view, route.q, route.id]);
  return <>
    <a href="#main" className="skip" onClick={e => { e.preventDefault(); main.current?.focus(); }}>До вмісту</a>
    <header className="site-header"><div className="wrap header-inner">
      <div className="brand-group"><Brand /><span className="brand-description">Український WordNet</span></div>
      <nav aria-label="Головна навігація">
        <a href="#/browse" aria-current={['browse','concept'].includes(route.view) ? 'page' : undefined}>Покажчик</a>
        <a href="#/about" aria-current={route.view === 'about' ? 'page' : undefined}>Про дані</a>
        <a className="api-link" href={ROOT_API + '/docs'}><Code2 size={16} aria-hidden="true" /> API</a>
      </nav>
    </div></header>
    <main ref={main} id="main" tabIndex="-1">
      {route.view === 'home' && <Home release={release} />}
      {route.view === 'browse' && <Browse route={route} />}
      {route.view === 'concept' && <Concept key={route.id} route={route} />}
      {route.view === 'about' && <About release={release} />}
      {route.view === 'missing' && <div className="wrap inner-page"><h1>Сторінку не знайдено</h1><a href="#/">На головну</a></div>}
    </main>
    <footer><div className="wrap footer-inner"><a className="footer-brand" href="#/">Словко</a><span>Українська лексико-семантична мережа</span>
      <a href="#/about">Про випуск</a><a href={ROOT_API + '/docs'}>Документація API</a></div></footer>
  </>;
}
createRoot(document.getElementById('root')).render(<App />);
