import { t, pageUrl } from './i18n';
import { useState } from 'react';
import { BookOpen, ChevronDown, ChevronLeft, ChevronRight, Copy, FileJson, GitBranch, Link2 } from 'lucide-react';
import { browse, concept, DictionaryLinks, linkKinds, relationNames, RequestState, ROOT_API, sourceNames, statuses, Tags, useJson } from './common';
import PilotCard from './PilotCard';
import { DatasetCitations } from './Citation';

const origins = { attested: t('Засвідчений приклад'), adapted: t('Адаптований приклад'), constructed: t('Створений приклад') };
const dimensions = {
  membership: t('Слова та їхні значення'), definition: t('Тлумачення'), alignment: t('Іншомовні відповідники'),
  hierarchy: t('Ієрархія'), optional_relations: t('Додаткові зв’язки'),
};
const verdicts = { uncertain: t('Є невизначеність'), issue: t('Є застереження'), pass: t('Переглянуто'), not_applicable: t('Не застосовується') };
const hierarchyTypes = new Set(['hypernym', 'hyponym', 'instance_hypernym', 'instance_hyponym']);

function Fold({ title, count, children }) {
  return <details className="fold"><summary><span>{title}{count != null && <small>{count}</small>}</span>
    <ChevronDown size={17} aria-hidden="true" /></summary><div className="fold-content">{children}</div></details>;
}

function Permalink({ id }) {
  const [copied, setCopied] = useState(false);
  const [fallback, setFallback] = useState(false);
  const url = new URL(concept(id), window.location.origin).href;
  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setFallback(true);
    }
  }
  return <div className="permalink"><code>{id}</code>
    <button className="quiet-btn" type="button" onClick={copy}><Copy size={14} />{copied ? t('Скопійовано') : t('Копіювати посилання')}</button>
    {fallback && <label>{t('Постійне посилання')} <input readOnly value={url} onFocus={e => e.target.select()} autoFocus /></label>}
  </div>;
}

function NeighborList({ items, title, context, empty }) {
  function links(rows) {
    return <ul className="neighbors">{rows.map(n => <li key={n.id}><a href={concept(n.id, context)}>
      <span><span lang="uk">{n.label}</span>{n.label_kind === 'description' && <small>{t('Опис поняття')}</small>}
        {n.restricted && <small>{t('Є застереження до зв’язку')}</small>}</span><ChevronRight size={16} />
    </a></li>)}</ul>;
  }
  return <section><h3>{title}<small>{items.length}</small></h3>
    {items.length ? links(items.slice(0, 5)) : <p className="muted">{empty}</p>}
    {items.length > 5 && <Fold title={t('Ще {count}', { count: items.length - 5 })}>{links(items.slice(5))}</Fold>}
  </section>;
}

function Tree({ node, context }) {
  return <aside className="tree-panel" aria-label={t('Навігація ієрархією')}>
    <h2><GitBranch size={21} />{t('У дереві понять')}</h2>
    <NeighborList title={t('Ширші поняття')} items={node.parents} context={context}
      empty={node.root_path.length === 1 ? t('Це корінь основного дерева.') : t('Ширшого поняття ще не вказано.')} />
    <NeighborList title={t('Вужчі поняття')} items={node.children} context={context} empty={t('Вужчих понять у цій версії ще немає.')} />
    {node.connected ? <Fold title={t('Шлях від кореня')}><ol className="root-path">{node.root_path.map(n =>
      <li key={n.id}>{n.id === node.id ? <strong>{n.label}</strong> : <a href={concept(n.id, context)}>{n.label}</a>}</li>
    )}</ol></Fold> : <p className="branch-note">{t('Для цієї гілки ще немає перевіреного шляху до «сутності».')}</p>}
  </aside>;
}

function Related({ node, context }) {
  const active = node.relations.filter(e => !hierarchyTypes.has(e.type));
  const near = active.filter(e => e.type === 'near_synonym');
  const other = active.filter(e => e.type !== 'near_synonym');
  return <>
    {[[near, t('Близькі за значенням слова')], [other, t('Пов’язані поняття')]].map(([items, title]) => items.length > 0 &&
      <section className="detail-block" key={title}><h2>{title}</h2><ul className="plain-list">{items.map(edge => {
        const incoming = edge.direction === 'incoming';
        const word = incoming ? edge.source_lemma : edge.target_lemma;
        return <li key={edge.claim_id}><span className="subtle">{relationNames[edge.type]?.[incoming ? 1 : 0] || edge.type}</span>
          <a lang="uk" className="relation-link" href={concept(edge.other.id, context)}>{word || edge.other.label}</a>
          {edge.note && <p>{edge.note}</p>}{edge.restricted && <small>{t('Є застереження до зв’язку.')}</small>}</li>;
      })}</ul></section>)}
    {node.pending_relations.length > 0 && <Fold title={t('Запропоновані зв’язки')} count={node.pending_relations.length}>
      <p>{t('Ці пропозиції очікують на перевірку. У дереві враховано лише прийняті зв’язки.')}</p>
      <ul className="plain-list">{node.pending_relations.map(r => <li key={r.id}>
        <small>{relationNames[r.rel_type]?.[0] || r.rel_type}</small>
        <strong>{r.target_lemma || r.target_synset_id || r.target_pwn_id || r.target_sense_id || t('Ціль потребує уточнення')}</strong>
        {r.target_gloss && <p>{r.target_gloss}</p>}{r.note && <p>{r.note}</p>}
      </li>)}</ul>
    </Fold>}
  </>;
}

function Alignments({ node }) {
  return <section className="detail-block">
    <h2>{t('Зовнішні відповідники')}</h2>
    <div className="alignment-list">{node.alignments.map(a =>
      <div className="alignment" key={a.resource + ':' + a.identifier + ':' + (a.claim_id || '')}>
        <div><strong>{sourceNames[a.resource]}</strong>
          <span className="alignment-id">{a.url ? <a href={a.url} rel="noreferrer">{a.identifier}</a> : a.identifier}</span>
          {a.words.length > 0 && <p lang="en">{a.words.join(', ')}</p>}
          {a.gloss && <details className="english-gloss"><summary>{t('Англійське тлумачення')}</summary><p lang="en">{a.gloss}</p></details>}
          {a.uk_wikipedia && <a className="small" href={'https://uk.wikipedia.org/wiki/' + encodeURIComponent(a.uk_wikipedia)} rel="noreferrer">{t('Вікіпедія ·')} {a.uk_wikipedia.replaceAll('_', ' ')}</a>}
          {a.en_wikipedia && <p><a className="small" href={'https://en.wikipedia.org/wiki/' + encodeURIComponent(a.en_wikipedia)} rel="noreferrer">{t('Англійська Вікіпедія ·')} <span lang="en">{a.en_wikipedia.replaceAll('_', ' ')}</span></a></p>}
        </div>
        <div className="alignment-status">
          <span>{a.status === 'derived' ? t('За ідентифікатором') + ' ' + a.via : a.status === 'needs_scope_review' ? t('Межі значення перевіряють') : t('Запис випуску')}</span>
          {a.restricted && <b>{t('Є застереження аудиту')}</b>}
          {a.link_kind !== 'record' && <small>{linkKinds[a.link_kind]}</small>}
        </div>
      </div>)}</div>
  </section>;
}

function Sources({ node }) {
  return <>
    <DictionaryLinks node={node} />
    {node.evidence.length > 0 && <Fold title={t('Джерела, враховані під час перевірки')} count={node.evidence.length}>
      <p>{t('Матеріали могли підтвердити значення або допомогти відхилити відповідник. Роль і коментар наведено мовою джерела.')}</p>
      <ul className="plain-list">{node.evidence.map(e => <li key={e.id}>
        <strong>{sourceNames[e.source_name] || e.source_name}</strong>
        <span className="source-key">{e.url ? <a href={e.url} rel="noreferrer">{e.source_key}</a> : e.source_key}</span>
        <span className="subtle">{e.role}{e.source_resolution === 'unresolved' && ' ' + t('· джерело не вдалося звірити')}</span>
        {e.detail && <p>{e.detail}</p>}
      </li>)}</ul>
    </Fold>}
  </>;
}

function ReviewNotes({ node }) {
  const review = node.review;
  return <Fold title={t('Стан перевірки')}>
    <strong>{statuses[review.status] || review.status}</strong>
    {node.note && <p>{node.note}</p>}
    {review.holds.map((h, i) => <p key={i}>{t('Застереження аудиту.')} {h.reason === 'unresolved_core_dimensions' ?
      Object.keys(h.dimensions || {}).map(k => dimensions[k] || k).join(', ') + '.' : h.reason}</p>)}
    {[...review.claim_restrictions, ...review.assessments].map((r, i) => <div className="review-item" key={i}>
      <strong>{dimensions[r.dimension] || r.dimension}</strong> · {verdicts[r.verdict] || r.verdict}
      {r.claim_id && <code>{r.claim_id}</code>}<p>{r.rationale}</p></div>)}
    <a href={pageUrl('/about')}>{t('Як підготували цю версію')}</a>
  </Fold>;
}

export default function Concept({ route }) {
  const result = useJson('/synsets/' + encodeURIComponent(route.id));
  const node = result.data;
  const context = { q: route.q, pos: route.pos, filter: route.filter, offset: route.offset };
  const rest = node?.definitions?.filter(d => d.source_sense_id || d.text !== node.definition);
  const heading = node?.label_kind === 'lemma' ? node.label : t('Поняття за описом');
  const previous = browse(context);
  return <div className="wrap inner-page concept-page">
    {node && <nav id="breadcrumbs" aria-label={t('Шлях до сторінки')}><ol className="breadcrumbs">
      <li><a href={pageUrl('/')}>{t('Словко')}</a></li>
      <li><span aria-hidden="true">›</span><a href={browse()}>{t('Покажчик понять')}</a></li>
      <li><span aria-hidden="true">›</span><span aria-current="page">{heading}</span></li>
    </ol></nav>}
    {previous !== browse() && <a className="back" href={previous}><ChevronLeft size={16} />{route.q ? t('До результатів пошуку') : t('До покажчика')}</a>}
    {!node ? <RequestState result={result} /> : node.pos !== 'n' ?
      <PilotCard node={node} context={context} permalink={<Permalink key={node.id} id={node.id} />} /> :
      <article className="concept-layout h-entry">
      <header className="concept-heading">
        <data className="part-of-speech p-category" value={t('Іменник')}><BookOpen size={15} />{t('Іменникове поняття')}</data>
        <h1 lang={node.label_kind === 'lemma' ? 'uk' : undefined} className={node.label_kind === 'lemma' ? 'p-name' : undefined}>{heading}</h1>
        <Permalink key={node.id} id={node.id} />
        <Tags item={node} />
        {node.held && <p className="context-note">{t('Аудит залишив відкриті питання. Подробиці наведено в розділі «Стан перевірки».')}</p>}
        <p lang="uk" className={node.label_kind === 'lemma' ? 'definition p-summary' : 'definition p-summary p-name'}>{node.definition}</p>
        <h2 className="member-title">{t('Слова в цьому значенні')}</h2>
        {node.members.length ? <div className="member-list">{node.members.map(m =>
          <a key={m.id} href={browse({ q: m.lemma, pos: route.pos })}><span lang="uk">{m.lemma}</span>{m.labels.length > 0 && <small>{m.labels.join(', ')}</small>}
            {m.status !== 'reviewed' && <small>{statuses[m.status] || m.status}</small>}</a>)}</div> :
          <p className="muted">{t('Для цього опису ще не дібрали українського слова.')}</p>}
      </header>
      <Tree node={node} context={context} />
      <div className="concept-sections">
        {rest.length > 0 && <Fold title={t('Додаткові тлумачення')} count={rest.length}>
          <ul className="plain-list">{rest.map(d => <li key={d.id}><strong>{node.members.find(m => m.id === d.source_sense_id)?.lemma || t('Загальне тлумачення')}</strong><p lang="uk">{d.text}</p></li>)}</ul>
        </Fold>}
        {node.examples.length > 0 && <section className="detail-block examples"><h2>{t('Приклади вживання')}</h2>
          {node.examples.map(e => <figure key={e.id}><blockquote lang={e.language} cite={e.url || undefined}>{e.text}</blockquote>
            <figcaption>{origins[e.origin]}{e.attribution ? ' · ' + e.attribution : e.origin === 'attested' && ' · ' + t('Авторство потребує уточнення')}
              {e.source && <> · {e.url ? <a href={e.url} rel="noreferrer">{sourceNames[e.source] || e.source}</a> : sourceNames[e.source] || e.source}</>}
            </figcaption></figure>)}</section>}
        <Related node={node} context={context} />
        <Alignments node={node} /><Sources node={node} /><ReviewNotes node={node} />
        <DatasetCitations records={node.dataset_citations} />
        <div className="record-end"><FileJson size={16} /><a href={ROOT_API + '/synsets/' + encodeURIComponent(node.id)}>{t('Це поняття у форматі JSON')}</a>
          <Link2 size={16} /><a className="u-url u-uid" rel="bookmark" href={concept(node.id)}>{t('Постійне посилання')}</a></div>
      </div>
    </article>}
  </div>;
}
