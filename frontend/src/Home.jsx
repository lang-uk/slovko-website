import { BookOpen, Compass, FileText, Footprints, GitBranch, Leaf, Network, Palette, ScanSearch, Sprout } from 'lucide-react';
import { browse, concept, conceptCount, partsOfSpeech, RequestState, SearchBox } from './common';

const collections = {
  n: { icon: BookOpen, description: 'Знайдіть назви предметів і явищ та їхнє місце в дереві понять.' },
  v: { icon: Footprints, description: 'Порівняйте значення дії та знайдіть її видову пару.' },
  a: { icon: Palette, description: 'Знайдіть близькі й протилежні значення ознаки.' },
  r: { icon: Compass, description: 'Дізнайтеся, як слова позначають час, місце чи спосіб дії.' },
};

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
  const cards = data && [{ pos: 'n', concepts: data.stats.nodes }, ...(data.pilots || [])];
  return <div className="home-page">
    <div className="wrap home-grid">
      <section className="hero-copy">
        <h1>Словник <span>значень</span></h1>
        <p className="lead">Знайдіть українське слово, порівняйте його значення й простежте зв’язки між поняттями.</p>
        <SearchBox hero />
        <div className="suggest"><span>Спробуйте</span>
          {['лист', 'чай', ...(data?.pilots?.length ? ['писати', 'білий'] : ['сон', 'робота']),
            ...(data?.pilots?.some(p => p.pos === 'r') ? ['раніше'] : [])].map(q => <a key={q} href={browse({ q })}>{q}</a>)}
        </div>
      </section>
      <section className="home-collections" aria-labelledby="browse-heading">
        <h2 id="browse-heading">Дослідні добірки</h2>
        {cards ? <div className="entry-cards">{cards.map(({ pos, concepts }) => {
          const { icon: Icon, description } = collections[pos];
          return <a className="entry-card" key={pos} href={browse({ pos })}>
            <div className="card-top"><h3>{partsOfSpeech[pos]}</h3><Icon strokeWidth={1.7} size={24} aria-hidden="true" /></div>
            <strong className="collection-count">{conceptCount(concepts)}</strong>
            <p>{description}</p>
          </a>;
        })}</div> : <RequestState result={release} />}
        {data && <nav className="tree-shortcuts" aria-label="Дерево іменників">
          <strong>Дерево іменників</strong>
          <a href={concept(data.root.id)}><Sprout size={17} aria-hidden="true" />Від кореня «сутність»</a>
          <a href={browse({ pos: 'n', filter: 'disconnected' })}><GitBranch size={17} aria-hidden="true" />Окремі гілки · {conceptCount(data.stats.disconnected)}</a>
        </nav>}
      </section>
      <LeafExample />
      <aside className="draft-note">
        <ScanSearch size={23} aria-hidden="true" />
        <div><strong>Дослідницька чернетка</strong>
          <p>Слова й зв’язки переглянули мовні моделі. Набір ще потребує фахової перевірки.</p></div>
        <a href="/about">Про покриття й перевірку</a>
      </aside>
    </div>
  </div>;
}
