import { t, pageUrl } from './i18n';
import { BookOpen, ChevronDown, ChevronRight, FileJson, GitBranch, Link2 } from 'lucide-react';
import { browse, concept, DictionaryLinks, pairOutcomes, pilotParts, pilotRelations, ROOT_API, sourceNames } from './common';
import { DatasetCitations } from './Citation';

const aspects = { imperfective: t('Недоконаний вид'), perfective: t('Доконаний вид') };
const domains = {
  motion: t('Рух'), speech: t('Мовлення й письмо'), perception: t('Сприйняття'), change_of_state: t('Зміна стану'),
  colour: t('Колір'), age: t('Вік'), temperature: t('Температура'),
  time: t('Час'), place: t('Місце'), degree: t('Ступінь'), manner: t('Спосіб дії'), duration: t('Тривалість'),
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
  return <aside className="tree-panel" aria-label={t('Зв’язки пілоту')}>
    <h2><GitBranch size={20} aria-hidden="true" />{t('Зв’язки значення')}</h2>
    {!groups.size && <p className="muted">{t('Для цього значення в пілоті ще немає прийнятих зв’язків.')}</p>}
    {Array.from(groups, ([title, edges]) => <section key={title}><h3>{title}</h3>
      {edges[0].category === 'troponymy' && edges[0].type === 'hypernym' && <p className="muted">{t('Ширша дія, яку виконують у певний спосіб.')}</p>}
      <ul className="neighbors">{edges.map(edge => <li key={edge.case_id}>
        <a href={concept(edge.other.concept_id, context)}><span lang="uk">{edge.other.lemma}</span><ChevronRight size={16} aria-hidden="true" /></a>
      </li>)}</ul>
    </section>)}
  </aside>;
}

function AttestedExample({ item, senseNumber }) {
  const source = item.example_source || item;
  const work = item.quoted_work;
  return <figure className="pilot-example">
    <blockquote lang="uk" cite={work?.url || source.url || undefined}>{item.example}</blockquote>
    <figcaption>{t('Засвідчений приклад ·')} {work
      ? <span lang="uk">{work.author}, <cite><a href={work.url}>«{work.title}»</a></cite></span>
      : item.attribution}
      {source.url && <> · <a href={source.url}>{sourceNames[source.source]}
        {!item.example_source && senseNumber > 0 && ', ' + t('значення {number}', { number: senseNumber })}</a></>}
    </figcaption>
  </figure>;
}

function ReadingEvidence({ reading }) {
  const ref = reading.reference;
  const adverb = reading.adverb;
  const other = adverb?.corroboration;
  const comparison = adverb?.supporting_adjective;
  return <section className="detail-block">
    <h2>{t('Словникові джерела')}{reading.grammar && <> · {reading.grammar.stressed_lemma}</>}</h2>
    {adverb?.scope === 'editorial_adverb' && <p>{t('Словник підтверджує частину мови. Тлумачення у Словку укладено за двома прикладами вживання.')}</p>}
    {adverb?.scope === 'editorial_adverb_phrase' && <p>{t('Прислівникове вживання цієї сполуки ще потребує фахової перевірки.')}</p>}
    <ul className="plain-list">{reading.evidence.map((e, index) => <li key={e.source + e.line + e.selector}>
      <strong>{e.url ? <a href={e.url}>{sourceNames[e.source]}</a> : sourceNames[e.source]}</strong>
      {e.text && <p lang="uk">{e.text}</p>}
      {e.example && <AttestedExample item={e} senseNumber={index === 0 ? reading.source_sense_number : null} />}
      <small className="subtle">{t('Запис')} {Object.values(e.key).join(', ')} · <code>{e.selector}</code></small>
    </li>)}</ul>
    {reading.constructed_examples?.map(example => <figure className="pilot-example" key={example}>
      <blockquote lang="uk">{example}</blockquote><figcaption>{t('Створений приклад')}</figcaption>
    </figure>)}
    {other && <p>{t('Друге джерело')} · <a href={other.url}>{sourceNames[other.source]}</a> · <span lang="uk">{other.attribution}</span></p>}
    {comparison ? <p>{t('Для порівняння')} · <a href={comparison.url}>{comparison.lemma} · {sourceNames[comparison.source]}</a> · <span lang="uk">{comparison.definition}</span></p>
      : adverb?.derivation.length > 0 && <div><h3>{t('Значення твірного прикметника у СУМ')}</h3>
      <ul>{adverb.derivation.map(d => <li key={d.id + d.selector}><a href={d.url}>{d.lemma} · {sourceNames[d.source]}</a> · {d.definition}</li>)}</ul>
    </div>}
    {adverb && <details className="fold"><summary>{t('Як перевіряли це значення')}</summary>
      {Object.entries(adverb.review_rationales).map(([role, rationale]) => {
        const vote = adverb.relation_votes[role];
        return <div className="review-item" key={role}>
          <strong>{role === 'a' ? t('Перший перегляд') : t('Другий перегляд')}</strong><p lang="uk">{rationale}</p>
          {vote.target && <p>{pilotRelations[vote.type]} · <a href={concept(vote.target.concept_id)}>{vote.target.lemma}</a></p>}
          {vote.candidate_target && <p>{pilotRelations[vote.type]} · {t('Кандидат поза реєстром')} · {vote.candidate_target.lemma} (<code>{vote.candidate_target.id}</code>)</p>}
          <p lang="uk">{vote.rationale}</p>
        </div>;
      })}
    </details>}
    {ref && <div className="pilot-reference"><strong>{t('Англійське значення для порівняння')}</strong>
      <p lang="en">{ref.lemmas.join(', ')} — {ref.definition}</p>
      <a href="https://github.com/omwn/omw-data/releases/tag/v1.4">PWN 3.1</a> · <code>{ref.id}</code> · <a href={'https://globalwordnet.github.io/cili/' + ref.ili}>ILI {ref.ili}</a>
      {ref.related_records.map(link => <p key={link.identifier}><a href={link.url}>{sourceNames[link.resource]} · {link.identifier}</a>
        {' '}<small>{t('за')} {link.via}</small></p>)}
    </div>}
  </section>;
}

function VerbReview({ review }) {
  const aspect = review.aspect_check;
  return <details><summary>{t('Як перевіряли «{left}» і «{right}»', { left: review.left.lemma, right: review.right.lemma })}</summary>
    {[review.review_a, review.review_b].map((vote, index) => <div key={index}>
      <strong>{index === 0 ? t('Перший перегляд') : t('Другий перегляд')}</strong>
      <p lang="uk">{vote.rationale}</p><p lang="uk">{vote.diagnostic}</p>
    </div>)}
    {aspect && <div><strong>{t('Додаткова перевірка видової пари')}</strong><p lang="uk">{aspect.aspect_pair_rationale}</p>
      <p>«{review.left.lemma}» → «{review.right.lemma}» · {aspect.left_rationale}</p>
      {aspect.left_counterexample && <blockquote lang="uk">{aspect.left_counterexample}</blockquote>}
      <p>«{review.right.lemma}» → «{review.left.lemma}» · {aspect.right_rationale}</p>
      {aspect.right_counterexample && <blockquote lang="uk">{aspect.right_counterexample}</blockquote>}
    </div>}
  </details>;
}

function PairDecisions({ cases, context }) {
  return <details className="fold"><summary><span>{t('Перевірені пари')} <small>{cases.length}</small></span>
    <ChevronDown size={17} aria-hidden="true" /></summary>
    <div className="fold-content">{cases.map(c => <section className="review-item" key={c.id}>
      <strong>{pairOutcomes[c.status]}</strong>
      <p><a href={concept(c.left.concept_id, context)}>{c.left.lemma}</a> / <a href={concept(c.right.concept_id, context)}>{c.right.lemma}</a></p>
      {c.reason && <p lang="uk">{c.reason}</p>}
      {c.probe && <p><small>{t('Приклад для перевірки пари')}</small><br />{c.probe}</p>}
      {c.verb_review ? <VerbReview review={c.verb_review} /> :
        c.review_note && <p><small>{t('Коментар другого рецензента')}</small><br />{c.review_note}</p>}
      {c.evidence?.length > 0 && <ul>{c.evidence.map(e => <li key={e.source + e.line + e.selector + e.role}>
        {e.url ? <a href={e.url}>{sourceNames[e.source] || e.source}</a> : sourceNames[e.source] || e.source}
        {' · '}<code>{e.selector}</code></li>)}</ul>}
      {c.resolution && c.resolution !== 'Concordant independent judgments.' && <p>
        <small>{t('Остаточне рішення в джерелі')}</small><br /><span lang={/^[A-Za-z]/.test(c.resolution) ? 'en' : 'uk'}>{c.resolution}</span></p>}
    </section>)}</div>
  </details>;
}

export default function PilotCard({ node, context, permalink }) {
  const first = node.readings[0];
  const domain = domains[first.domain || node.decisions[0]?.domain];
  return <article className="concept-layout h-entry">
    <header className="concept-heading">
      <div className="pilot-heading"><span className="part-of-speech p-category"><BookOpen size={15} aria-hidden="true" />{pilotParts[node.pos]}</span>
        <span className="pilot-label">{t('Пілот')}</span>{domain && <span className="subtle">{domain}</span>}</div>
      <h1 lang="uk" className="p-name">{node.label}</h1>{permalink}
      <p lang="uk" className="definition p-summary">{node.definition}</p>
      <h2 className="member-title">{t('Слова в цьому значенні')}</h2>
      <div className="member-list">{node.readings.map(r => <a key={r.id} href={browse({ q: r.lemma, pos: node.pos })}>
        <span lang="uk">{r.lemma}</span>{r.aspect && <small>{aspects[r.aspect]}</small>}</a>)}</div>
      {node.needs_review && <p className="context-note">{t('Для цього значення є відкладена пара. Її можна переглянути в розділі «Перевірені пари».')}</p>}
    </header>
    <PilotLinks node={node} context={context} />
    <div className="concept-sections">
      {node.readings.map(r => <ReadingEvidence key={r.id} reading={r} />)}
      <DictionaryLinks node={node} />
      <PairDecisions cases={node.decisions} context={context} />
      <p className="pilot-review">{t('Пілот переглянули мовні моделі. Значення й зв’язки ще потребують фахової перевірки.')} <a href={pageUrl('/about')}>{t('Про дані')}</a></p>
      <DatasetCitations records={node.dataset_citations} />
      <div className="record-end"><FileJson size={16} aria-hidden="true" /><a href={ROOT_API + '/synsets/' + encodeURIComponent(node.id)}>{t('Це поняття у форматі JSON')}</a>
        <Link2 size={16} aria-hidden="true" /><a className="u-url u-uid" rel="bookmark" href={concept(node.id)}>{t('Постійне посилання')}</a></div>
    </div>
  </article>;
}
