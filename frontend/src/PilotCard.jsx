import { BookOpen, ChevronDown, ChevronRight, FileJson, GitBranch, Link2 } from 'lucide-react';
import { browse, concept, DictionaryLinks, pairOutcomes, pilotParts, pilotRelations, ROOT_API, sourceNames } from './common';
import { DatasetCitations } from './Citation';

const aspects = { imperfective: 'Недоконаний вид', perfective: 'Доконаний вид' };
const domains = {
  motion: 'Рух', speech: 'Мовлення й письмо', perception: 'Сприйняття', change_of_state: 'Зміна стану',
  colour: 'Колір', age: 'Вік', temperature: 'Температура',
  time: 'Час', place: 'Місце', degree: 'Ступінь', manner: 'Спосіб дії', duration: 'Тривалість',
};
function relationGroup(edge) {
  if (edge.category === 'troponymy') return pilotRelations.troponymy[edge.type];
  if (edge.category === 'aspect') return pilotRelations.aspect;
  if (edge.type === 'similar') return pilotRelations.similar[edge.direction];
  return pilotRelations[edge.type];
}

function PilotLinks({ node, context }) {
  const groups = new Map();
  for (const edge of node.relations) {
    const title = relationGroup(edge);
    if (!groups.has(title)) groups.set(title, []);
    groups.get(title).push(edge);
  }
  return <aside className="tree-panel" aria-label="Зв’язки пілоту">
    <h2><GitBranch size={20} aria-hidden="true" />Зв’язки значення</h2>
    {!groups.size && <p className="muted">Для цього значення в пілоті ще немає прийнятих зв’язків.</p>}
    {Array.from(groups, ([title, edges]) => <section key={title}><h3>{title}</h3>
      {title === 'Спосіб дії' && <p className="muted">Ширша дія, яку виконують у певний спосіб.</p>}
      <ul className="neighbors">{edges.map(edge => <li key={edge.case_id}>
        <a href={concept(edge.other.concept_id, context)}>{edge.other.lemma}<ChevronRight size={16} aria-hidden="true" /></a>
      </li>)}</ul>
    </section>)}
  </aside>;
}

function ReadingEvidence({ reading }) {
  const ref = reading.reference;
  const adverb = reading.adverb;
  return <section className="detail-block">
    <h2>Словникові джерела{reading.grammar && <> · {reading.grammar.stressed_lemma}</>}</h2>
    <ul className="plain-list">{reading.evidence.map(e => <li key={e.source + e.line + e.selector}>
      <strong>{e.url ? <a href={e.url}>{sourceNames[e.source]}</a> : sourceNames[e.source]}</strong>
      <p>{e.text}</p>
      {e.example && <figure className="pilot-example"><blockquote>{e.example}</blockquote>
        <figcaption>Засвідчений приклад · {e.attribution}</figcaption></figure>}
      <small className="subtle">Запис {Object.values(e.key).join(', ')} · <code>{e.selector}</code></small>
    </li>)}</ul>
    {reading.constructed_examples?.map(example => <figure className="pilot-example" key={example}>
      <blockquote>{example}</blockquote><figcaption>Створений приклад</figcaption>
    </figure>)}
    {adverb?.derivation.length > 0 && <div><h3>Значення твірного прикметника у СУМ</h3>
      <ul>{adverb.derivation.map(d => <li key={d.id + d.selector}><a href={d.url}>{d.lemma}</a> · {d.definition}</li>)}</ul>
    </div>}
    {adverb && <details className="fold"><summary>Як перевіряли це значення</summary>
      {Object.entries(adverb.review_rationales).map(([role, rationale]) => {
        const vote = adverb.relation_votes[role];
        return <div className="review-item" key={role}>
          <strong>{role === 'a' ? 'Перший перегляд' : 'Другий перегляд'}</strong><p>{rationale}</p>
          {vote.target && <p>{pilotRelations[vote.type]} · <a href={concept(vote.target.concept_id)}>{vote.target.lemma}</a></p>}
          <p>{vote.rationale}</p>
        </div>;
      })}
    </details>}
    {ref && <div className="pilot-reference"><strong>Англійське значення для порівняння</strong>
      <p lang="en">{ref.lemmas.join(', ')} — {ref.definition}</p>
      <a href="https://github.com/omwn/omw-data/releases/tag/v1.4">PWN 3.1</a> · <code>{ref.id}</code> · <a href={'https://globalwordnet.github.io/cili/' + ref.ili}>ILI {ref.ili}</a>
      {ref.related_records.map(link => <p key={link.identifier}><a href={link.url}>{sourceNames[link.resource]} · {link.identifier}</a>
        {' '}<small>за {link.via}</small></p>)}
    </div>}
  </section>;
}

function VerbReview({ review }) {
  const aspect = review.aspect_check;
  return <details><summary>Як перевіряли «{review.left.lemma}» і «{review.right.lemma}»</summary>
    {[review.review_a, review.review_b].map((vote, index) => <div key={index}>
      <strong>{index === 0 ? 'Перший перегляд' : 'Другий перегляд'}</strong>
      <p>{vote.rationale}</p><p>{vote.diagnostic}</p>
    </div>)}
    {aspect && <div><strong>Додаткова перевірка видової пари</strong><p>{aspect.aspect_pair_rationale}</p>
      <p>«{review.left.lemma}» → «{review.right.lemma}» · {aspect.left_rationale}</p>
      {aspect.left_counterexample && <blockquote>{aspect.left_counterexample}</blockquote>}
      <p>«{review.right.lemma}» → «{review.left.lemma}» · {aspect.right_rationale}</p>
      {aspect.right_counterexample && <blockquote>{aspect.right_counterexample}</blockquote>}
    </div>}
  </details>;
}

function PairDecisions({ cases, context }) {
  return <details className="fold"><summary><span>Перевірені пари <small>{cases.length}</small></span>
    <ChevronDown size={17} aria-hidden="true" /></summary>
    <div className="fold-content">{cases.map(c => <section className="review-item" key={c.id}>
      <strong>{pairOutcomes[c.status]}</strong>
      <p><a href={concept(c.left.concept_id, context)}>{c.left.lemma}</a> / <a href={concept(c.right.concept_id, context)}>{c.right.lemma}</a></p>
      {c.reason && <p>{c.reason}</p>}
      {c.probe && <p><small>Приклад для перевірки пари</small><br />{c.probe}</p>}
      {c.verb_review ? <VerbReview review={c.verb_review} /> :
        c.review_note && <p><small>Коментар другого рецензента</small><br />{c.review_note}</p>}
      {c.evidence?.length > 0 && <ul>{c.evidence.map(e => <li key={e.source + e.line + e.selector + e.role}>
        {e.url ? <a href={e.url}>{sourceNames[e.source] || e.source}</a> : sourceNames[e.source] || e.source}
        {' · '}<code>{e.selector}</code></li>)}</ul>}
      {c.resolution && c.resolution !== 'Concordant independent judgments.' && <p>
        <small>Остаточне рішення в джерелі</small><br /><span lang={/^[A-Za-z]/.test(c.resolution) ? 'en' : 'uk'}>{c.resolution}</span></p>}
    </section>)}</div>
  </details>;
}

export default function PilotCard({ node, context, permalink }) {
  const first = node.readings[0];
  const domain = domains[first.domain || node.decisions[0]?.domain];
  return <article className="concept-layout h-entry">
    <header className="concept-heading">
      <div className="pilot-heading"><span className="part-of-speech p-category"><BookOpen size={15} aria-hidden="true" />{pilotParts[node.pos]}</span>
        <span className="pilot-label">Пілот</span>{domain && <span className="subtle">{domain}</span>}</div>
      <h1 className="p-name">{node.label}</h1>{permalink}
      <p className="definition p-summary">{node.definition}</p>
      <h2 className="member-title">Слова в цьому значенні</h2>
      <div className="member-list">{node.readings.map(r => <a key={r.id} href={browse({ q: r.lemma, pos: node.pos })}>
        {r.lemma}{r.aspect && <small>{aspects[r.aspect]}</small>}</a>)}</div>
      {node.needs_review && <p className="context-note">Для цього значення є відкладена пара. Її можна переглянути в розділі «Перевірені пари».</p>}
    </header>
    <PilotLinks node={node} context={context} />
    <div className="concept-sections">
      {node.readings.map(r => <ReadingEvidence key={r.id} reading={r} />)}
      <DictionaryLinks node={node} />
      <PairDecisions cases={node.decisions} context={context} />
      <p className="pilot-review">Пілот переглянули мовні моделі. Значення й зв’язки ще потребують фахової перевірки. <a href="/about">Про дані</a></p>
      <DatasetCitations records={node.dataset_citations} />
      <div className="record-end"><FileJson size={16} aria-hidden="true" /><a href={ROOT_API + '/synsets/' + encodeURIComponent(node.id)}>Це поняття у форматі JSON</a>
        <Link2 size={16} aria-hidden="true" /><a className="u-url u-uid" rel="bookmark" href={concept(node.id)}>Постійне посилання</a></div>
    </div>
  </article>;
}
