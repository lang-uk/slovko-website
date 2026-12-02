import { BookOpen, FileText, GitBranch, Leaf, Network, ScanSearch, Sprout } from 'lucide-react';
import { browse, concept, conceptCount, format, partsOfSpeech, RequestState, SearchBox } from './common';

function LeafExample() {
  return <figure className="word-diagram h-feed">
    <figcaption className="p-name"><span className="figure-symbol"><Network size={16} aria-hidden="true" /></span> Одне слово, два значення</figcaption>
    <div className="diagram-inner">
      <a className="diagram-word" href={browse({ q: 'лист' })}>лист</a>
      <div className="fork" aria-hidden="true"><i /><i /></div>
      <div className="diagram-senses">
        <div className="h-entry">
          <a className="u-url u-uid" href={concept('ukwn-13173519-n')}><Leaf aria-hidden="true" />
            <span><strong className="p-name">листок</strong><small className="p-summary">орган рослини</small></span></a>
        </div>
        <div className="h-entry">
          <a className="u-url u-uid" href={concept('ukwn-04195686-n')}><FileText aria-hidden="true" />
            <span><strong className="p-name">аркуш</strong><small className="p-summary">плоский виріб</small></span></a>
        </div>
      </div>
    </div>
    <p>Оберіть значення, щоб відкрити поняття.</p>
  </figure>;
}

export default function Home({ release }) {
  const data = release.data;
  const cards = data && [
    { title: 'Іменники', count: data.stats.nodes, icon: BookOpen, url: browse({ pos: 'n' }),
      body: 'Повний покажчик іменникових значень.' },
    { title: 'Від кореня', count: data.stats.connected, icon: Sprout, url: concept(data.root.id),
      body: 'Почніть із «сутності» й переходьте до вужчих понять.' },
    { title: 'Окремі гілки', count: data.stats.disconnected, icon: GitBranch, url: browse({ pos: 'n', filter: 'disconnected' }),
      body: 'Поняття, для яких ще немає перевіреного шляху до кореня.' },
  ];
  return <>
    <section className="hero">
      <div className="wrap hero-grid">
        <div className="hero-copy">
          <h1>Словник <span>значень</span></h1>
          <p className="lead">Знайдіть українське слово, порівняйте його значення й простежте зв’язки між поняттями.</p>
          <SearchBox hero />
          <div className="suggest"><span>Спробуйте</span>
            {['лист', 'чай', ...(data?.pilots?.length ? ['писати', 'білий'] : ['сон', 'робота'])].map(q => <a key={q} href={browse({ q })}>{q}</a>)}
          </div>
        </div>
        <LeafExample />
      </div>
    </section>
    <div className="wrap home-lower">
      <section aria-labelledby="browse-heading">
        <h2 id="browse-heading">Перегляд словника</h2>
        {cards ? <div className="entry-cards">{cards.map(({ title, count, url, icon: Icon, body }) =>
          <a className="entry-card" key={title} href={url}>
            <span className="card-top"><Icon strokeWidth={1.7} size={24} aria-hidden="true" /><strong>{format(count)} <small>понять</small></strong></span>
            <h3>{title}</h3><p>{body}</p>
          </a>)}</div> : <RequestState result={release} />}
        {data?.pilots?.length > 0 && <div className="pilot-strip">
          <strong>Дослідні добірки</strong>
          {data.pilots.map(p => <a key={p.pos} href={browse({ pos: p.pos })}>{partsOfSpeech[p.pos]} <span>· {conceptCount(p.concepts)}</span></a>)}
        </div>}
      </section>
      <aside className="draft-note">
        <ScanSearch size={23} aria-hidden="true" />
        <div><strong>Дослідницька чернетка</strong>
          <p>Слова й зв’язки переглянули мовні моделі. Набір ще потребує фахової перевірки.</p></div>
        <a href="/about">Про покриття й перевірку</a>
      </aside>
    </div>
  </>;
}
