import { useEffect, useState } from 'react';
import { BookOpen, ChevronDown, ChevronLeft, ChevronRight, Copy, FileJson, GitBranch, Link2 } from 'lucide-react';
import { browse, concept, RequestState, ROOT_API, sourceNames, statuses, Tags, useJson } from './common';

const origins = { attested: 'Засвідчений приклад', adapted: 'Адаптований приклад', constructed: 'Створений приклад' };
const dimensions = {
  membership: 'Слова та їхні значення', definition: 'Тлумачення', alignment: 'Іншомовні відповідники',
  hierarchy: 'Ієрархія', optional_relations: 'Додаткові зв’язки',
};
const verdicts = { uncertain: 'Є невизначеність', issue: 'Є застереження', pass: 'Переглянуто', not_applicable: 'Не застосовується' };
const relationNames = {
  near_synonym: ['Близьке значення', 'Близьке значення'], ir_synonym: ['Синонімічне значення', 'Синонімічне значення'],
  antonym: ['Протилежне значення', 'Протилежне значення'],
  domain_topic: ['Тематична галузь', 'Поняття цієї галузі'],
  holo_part: ['Ціле для цієї частини', 'Частина цього цілого'], mero_part: ['Частина цього цілого', 'Ціле для цієї частини'],
  holo_member: ['Група для цього члена', 'Член цієї групи'], mero_member: ['Член цієї групи', 'Група для цього члена'],
  holo_substance: ['Ціле з цієї речовини', 'Складова речовина'], mero_substance: ['Складова речовина', 'Ціле з цієї речовини'],
  hypernym: ['Ширше поняття'], hyponym: ['Вужче поняття'],
  instance_hypernym: ['Клас для цього об’єкта'], instance_hyponym: ['Окремий об’єкт цього класу'],
};
const hierarchyTypes = new Set(['hypernym', 'hyponym', 'instance_hypernym', 'instance_hyponym']);
const linkKinds = { record: 'стаття', lookup: 'пошук слова', resource: 'сторінка ресурсу', counterpart: 'запис в Open English WordNet' };

function Fold({ title, count, children }) {
  return <details className="fold"><summary><span>{title}{count != null && <small>{count}</small>}</span>
    <ChevronDown size={17} aria-hidden="true" /></summary><div className="fold-content">{children}</div></details>;
}

function Permalink({ id }) {
  const [copied, setCopied] = useState(false);
  const [fallback, setFallback] = useState(false);
  const url = new URL('/' + concept(id), window.location.origin).href;
  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setFallback(true);
    }
  }
  return <div className="permalink"><code>{id}</code>
    <button className="quiet-btn" type="button" onClick={copy}><Copy size={14} />{copied ? 'Скопійовано' : 'Копіювати посилання'}</button>
    {fallback && <label>Постійне посилання <input readOnly value={url} onFocus={e => e.target.select()} autoFocus /></label>}
  </div>;
}

function NeighborList({ items, title, context, empty }) {
  function links(rows) {
    return <ul className="neighbors">{rows.map(n => <li key={n.id}><a href={concept(n.id, context)}>
      <span>{n.label}{n.label_kind === 'description' && <small>Опис поняття</small>}
        {n.restricted && <small>Є застереження до зв’язку</small>}</span><ChevronRight size={16} />
    </a></li>)}</ul>;
  }
  return <section><h3>{title}<small>{items.length}</small></h3>
    {items.length ? links(items.slice(0, 5)) : <p className="muted">{empty}</p>}
    {items.length > 5 && <Fold title={'Ще ' + (items.length - 5)}>{links(items.slice(5))}</Fold>}
  </section>;
}

function Tree({ node, context }) {
  return <aside className="tree-panel" aria-label="Навігація ієрархією">
    <h2><GitBranch size={21} />У дереві понять</h2>
    <NeighborList title="Ширші поняття" items={node.parents} context={context}
      empty={node.root_path.length === 1 ? 'Це корінь основного дерева.' : 'Ширшого поняття ще не вказано.'} />
    <NeighborList title="Вужчі поняття" items={node.children} context={context} empty="Вужчих понять у цій версії ще немає." />
    {node.connected ? <Fold title="Шлях від кореня"><ol className="root-path">{node.root_path.map(n =>
      <li key={n.id}>{n.id === node.id ? <strong>{n.label}</strong> : <a href={concept(n.id, context)}>{n.label}</a>}</li>
    )}</ol></Fold> : <p className="branch-note">Для цієї гілки ще немає перевіреного шляху до «сутності».</p>}
  </aside>;
}

function Related({ node, context }) {
  const active = node.relations.filter(e => !hierarchyTypes.has(e.type));
  const near = active.filter(e => e.type === 'near_synonym');
  const other = active.filter(e => e.type !== 'near_synonym');
  return <>
    {[[near, 'Близькі за значенням слова'], [other, 'Пов’язані поняття']].map(([items, title]) => items.length > 0 &&
      <section className="detail-block" key={title}><h2>{title}</h2><ul className="plain-list">{items.map(edge => {
        const incoming = edge.direction === 'incoming';
        const word = incoming ? edge.source_lemma : edge.target_lemma;
        return <li key={edge.claim_id}><span className="subtle">{relationNames[edge.type]?.[incoming ? 1 : 0] || edge.type}</span>
          <a className="relation-link" href={concept(edge.other.id, context)}>{word || edge.other.label}</a>
          {edge.note && <p>{edge.note}</p>}{edge.restricted && <small>Є застереження до зв’язку.</small>}</li>;
      })}</ul></section>)}
    {node.pending_relations.length > 0 && <Fold title="Запропоновані зв’язки" count={node.pending_relations.length}>
      <p>Ці пропозиції очікують на перевірку. У дереві враховано лише прийняті зв’язки.</p>
      <ul className="plain-list">{node.pending_relations.map(r => <li key={r.id}>
        <small>{relationNames[r.rel_type]?.[0] || r.rel_type}</small>
        <strong>{r.target_lemma || r.target_synset_id || r.target_pwn_id || r.target_sense_id || 'Ціль потребує уточнення'}</strong>
        {r.target_gloss && <p>{r.target_gloss}</p>}{r.note && <p>{r.note}</p>}
      </li>)}</ul>
    </Fold>}
  </>;
}

function Alignments({ node }) {
  return <section className="detail-block">
    <h2>Зовнішні відповідники</h2>
    <div className="alignment-list">{node.alignments.map(a =>
      <div className="alignment" key={a.resource + ':' + a.identifier + ':' + (a.claim_id || '')}>
        <div><strong>{sourceNames[a.resource]}</strong>
          <span className="alignment-id">{a.url ? <a href={a.url} rel="noreferrer">{a.identifier}</a> : a.identifier}</span>
          {a.words.length > 0 && <p lang="en">{a.words.join(', ')}</p>}
          {a.gloss && <details className="english-gloss"><summary>Англійське тлумачення</summary><p lang="en">{a.gloss}</p></details>}
          {a.uk_wikipedia && <a className="small" href={'https://uk.wikipedia.org/wiki/' + encodeURIComponent(a.uk_wikipedia)} rel="noreferrer">Вікіпедія · {a.uk_wikipedia.replaceAll('_', ' ')}</a>}
        </div>
        <div className="alignment-status">
          <span>{a.status === 'derived' ? 'За ідентифікатором ' + a.via : a.status === 'needs_scope_review' ? 'Межі значення перевіряють' : 'Запис випуску'}</span>
          {a.restricted && <b>Є застереження аудиту</b>}
          {a.link_kind !== 'record' && <small>{linkKinds[a.link_kind]}</small>}
        </div>
      </div>)}</div>
  </section>;
}

function Sources({ node }) {
  return <>
    {node.dictionary_entries.length > 0 && <section className="detail-block">
      <h2>Слова у словниках</h2><p className="muted">Збіги за написанням слова. В одній статті може бути кілька значень.</p>
      {node.lemmas.map(lemma => {
        const all = node.dictionary_entries.filter(e => e.lemma === lemma);
        const entries = [...new Map(all.map(e => [e.source + e.key, e])).values()];
        return entries.length > 0 && <div className="dict-line" key={lemma}><strong>{lemma}</strong>
          <div className="source-links">{entries.map(e => <a href={e.url} key={e.source + e.key} rel="noreferrer">
            {sourceNames[e.source]} · {e.source === 'sum' ? e.key : linkKinds[e.link_kind]}</a>)}</div></div>;
      })}
    </section>}
    {node.evidence.length > 0 && <Fold title="Джерела, враховані під час перевірки" count={node.evidence.length}>
      <p>Матеріали могли підтвердити значення або допомогти відхилити відповідник. Роль і коментар наведено мовою джерела.</p>
      <ul className="plain-list">{node.evidence.map(e => <li key={e.id}>
        <strong>{sourceNames[e.source_name] || e.source_name}</strong>
        <span className="source-key">{e.url ? <a href={e.url} rel="noreferrer">{e.source_key}</a> : e.source_key}</span>
        <span className="subtle">{e.role}{e.source_resolution === 'unresolved' && ' · джерело не вдалося звірити'}</span>
        {e.detail && <p>{e.detail}</p>}
      </li>)}</ul>
    </Fold>}
  </>;
}

function ReviewNotes({ node }) {
  const review = node.review;
  return <Fold title="Стан перевірки">
    <strong>{statuses[review.status] || review.status}</strong>
    {node.note && <p>{node.note}</p>}
    {review.holds.map((h, i) => <p key={i}>Застереження аудиту. {h.reason === 'unresolved_core_dimensions' ?
      Object.keys(h.dimensions || {}).map(k => dimensions[k] || k).join(', ') + '.' : h.reason}</p>)}
    {[...review.claim_restrictions, ...review.assessments].map((r, i) => <div className="review-item" key={i}>
      <strong>{dimensions[r.dimension] || r.dimension}</strong> · {verdicts[r.verdict] || r.verdict}
      {r.claim_id && <code>{r.claim_id}</code>}<p>{r.rationale}</p></div>)}
    <a href="#/about">Як підготували цю версію</a>
  </Fold>;
}

export default function Concept({ route }) {
  const result = useJson('/synsets/' + encodeURIComponent(route.id));
  const node = result.data;
  useEffect(() => {
    if (node) document.title = (node.label_kind === 'lemma' ? node.label : 'Поняття ' + node.id) + ' · Словко';
  }, [node]);
  const context = { q: route.q, filter: route.filter, offset: route.offset };
  const rest = node?.definitions.filter(d => d.source_sense_id || d.text !== node.definition);
  return <div className="wrap inner-page concept-page">
    <a className="back" href={browse(context)}><ChevronLeft size={16} />{route.q ? 'До результатів пошуку' : 'До покажчика'}</a>
    {!node ? <RequestState result={result} /> : <div className="concept-layout">
      <header className="concept-heading">
        <span className="part-of-speech"><BookOpen size={15} />Іменникове поняття</span>
        <h1>{node.label_kind === 'lemma' ? node.label : 'Поняття за описом'}</h1>
        <Permalink key={node.id} id={node.id} />
        <Tags item={node} />
        {node.held && <p className="context-note">Аудит залишив відкриті питання. Подробиці наведено в розділі «Стан перевірки».</p>}
        <p className="definition">{node.definition}</p>
        <h2 className="member-title">Слова в цьому значенні</h2>
        {node.members.length ? <div className="member-list">{node.members.map(m =>
          <a key={m.id} href={browse({ q: m.lemma })}>{m.lemma}{m.labels.length > 0 && <small>{m.labels.join(', ')}</small>}
            {m.status !== 'reviewed' && <small>{statuses[m.status] || m.status}</small>}</a>)}</div> :
          <p className="muted">Для цього опису ще не дібрали українського слова.</p>}
      </header>
      <Tree node={node} context={context} />
      <div className="concept-sections">
        {rest.length > 0 && <Fold title="Додаткові тлумачення" count={rest.length}>
          <ul className="plain-list">{rest.map(d => <li key={d.id}><strong>{node.members.find(m => m.id === d.source_sense_id)?.lemma || 'Загальне тлумачення'}</strong><p>{d.text}</p></li>)}</ul>
        </Fold>}
        {node.examples.length > 0 && <section className="detail-block examples"><h2>Приклади вживання</h2>
          {node.examples.map(e => <figure key={e.id}><blockquote>{e.text}</blockquote>
            <figcaption>{origins[e.origin]}{e.attribution && ' · ' + e.attribution}
              {e.source && <> · {e.url ? <a href={e.url} rel="noreferrer">{sourceNames[e.source] || e.source}</a> : sourceNames[e.source] || e.source}</>}
            </figcaption></figure>)}</section>}
        <Related node={node} context={context} />
        <Alignments node={node} /><Sources node={node} /><ReviewNotes node={node} />
        <div className="record-end"><FileJson size={16} /><a href={ROOT_API + '/synsets/' + encodeURIComponent(node.id)}>Це поняття у форматі JSON</a>
          <Link2 size={16} /><a href={concept(node.id)}>Постійне посилання</a></div>
      </div>
    </div>}
  </div>;
}
