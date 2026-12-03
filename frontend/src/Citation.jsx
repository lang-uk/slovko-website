import { t } from './i18n';
import { Fragment } from 'react';

export function Citation({ record }) {
  return <span className="h-cite">
    {record.authors.map((author, index) => <Fragment key={author.url || author.name}>{index > 0 && ', '}
      <span className="p-author h-card">{author.url
        ? <a className="p-name u-url u-uid" href={author.url}>{author.name}</a>
        : <span className="p-name">{author.name}</span>}</span></Fragment>)}
    {' '}(<time className="dt-published" dateTime={record.publication_date}>{record.year}</time>). <cite className="p-name">{record.title}</cite>. {t('Версія')} {record.version}. <span className="p-publication">Zenodo</span>.{' '}
    <a className="u-url u-uid" href={record.url}>DOI {record.doi}</a>
  </span>;
}

export function DatasetCitations({ records }) {
  if (!records?.length) return null;
  return <section className="detail-block"><h2>{t('Набір даних для цитування')}</h2>
    {records.map(record => <p key={record.doi}><Citation record={record} /></p>)}
  </section>;
}
