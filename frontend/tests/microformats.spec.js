import { expect, test } from '@playwright/test';
import { mf2 } from 'microformats-parser';

// A reader that fetches only HTML and one that executes React should see the same records.
async function readItems(page, path, ready, status = 200) {
  const response = await page.goto(path);
  expect(response.status()).toBe(status);
  const options = { baseUrl: page.url() };
  const served = mf2(await response.text(), options).items;
  await page.locator(ready).first().waitFor();
  expect(mf2(await page.content(), options).items).toEqual(served);
  return served;
}

test('the home page introduces two independently identifiable senses of лист', async ({ page, baseURL }) => {
  const [feed] = await readItems(page, '/', '.word-diagram');
  expect(feed.type).toEqual(['h-feed']);
  expect(feed.properties.name).toEqual(['Одне слово, різні значення']);
  expect(feed.children).toEqual([
    ['ukwn-13173519-n', 'листок', 'орган рослини'], ['ukwn-04195686-n', 'аркуш', 'плоский виріб'],
  ].map(([id, name, summary]) => {
    const url = new URL('/concept/' + id, baseURL).href;
    return { type: ['h-entry'], properties: { name: [name], summary: [summary], url: [url], uid: [url] } };
  }));
});

test('all parts of speech and description-only senses identify themselves by clean permalinks', async ({ page, request, baseURL }) => {
  const { publications } = await (await request.get('/api/v1/dataset')).json();
  const datasets = publications.filter(record => record.kind === 'dataset');
  for (const [id, part] of [
    ['ukwn-04195686-n', 'Іменник'], ['ukv40-ss-v19', 'Дієслово'],
    ['ukadj-white-colour', 'Прикметник'], ['ukadv-ss-av0003', 'Прислівник'], ['ukwn-00001930-n', 'Іменник'],
  ]) {
    const path = '/concept/' + id;
    const record = await (await request.get('/api/v1/synsets/' + id)).json();
    const url = new URL(path, baseURL).href;
    const items = await readItems(page, path + '?q=лист', '.concept-page .permalink');
    expect(record.dataset_citations).toEqual(datasets);
    expect(items).toHaveLength(1);
    const [entry] = items;
    expect(entry.type).toEqual(['h-entry']);
    expect(entry.properties).toEqual({
      name: [record.label_kind === 'description' ? record.definition : record.label], summary: [record.definition],
      category: [part], url: [url], uid: [url],
    });
    const citations = entry.children || [];
    expect(citations).toHaveLength(datasets.length);
    citations.forEach((citation, index) => {
      const dataset = datasets[index];
      expect(citation).toMatchObject({ type: ['h-cite'], properties: {
        name: [dataset.title], url: [dataset.url], uid: [dataset.url], published: [dataset.publication_date],
        author: dataset.authors.map(author => ({ type: ['h-card'], properties: { name: [author.name], url: [author.url] } })),
      } });
    });
  }
});

test('the search feed preserves distinct senses, their definitions and permanent URLs', async ({ page, request, baseURL }) => {
  for (const query of ['q=лист', 'filter=empty']) {
    const results = await (await request.get('/api/v1/synsets?' + query + '&limit=20')).json();
    const items = await readItems(page, '/browse?' + query, '.browse-page .result-group');
    expect(items).toHaveLength(1);
    const [feed] = items;
    expect(feed.type).toEqual(['h-feed']);
    expect(feed.properties.name).toEqual([query === 'q=лист' ? 'Результати пошуку' : 'Покажчик понять']);
    expect(feed.children).toEqual(results.items.map(item => {
      const url = new URL('/concept/' + item.id, baseURL).href;
      return { type: ['h-entry'], properties: {
        name: [item.label_kind === 'description' ? item.definition : item.exact_lemmas[0] || item.label],
        summary: [item.definition], url: [url], uid: [url],
      } };
    }));
    if (query === 'q=лист') {
      expect(feed.children.filter(entry => entry.properties.name.includes('лист'))).toHaveLength(3);
      await expect(page.locator('.result-row').first()).toHaveAttribute('href', /\?q=/);
    }
  }
});

test('each Zenodo citation exposes its own DOI and its author’s ORCID', async ({ page, request }) => {
  const items = await readItems(page, '/about#citations', '.release-panel');
  const release = await (await request.get('/api/v1/dataset')).json();
  const publications = [...release.publications, ...release.archived_datasets];
  expect(publications.map(record => record.doi)).toEqual([
    '10.5281/zenodo.24724246', '10.5281/zenodo.25255780', '10.5281/zenodo.25028497', '10.5281/zenodo.24724244',
  ]);
  expect(items).toHaveLength(publications.length);
  publications.forEach((record, index) => {
    const { type, properties } = items[index];
    expect(type).toEqual(['h-cite']);
    expect(properties).toMatchObject({
      name: [record.title], url: [record.url], uid: [record.url], published: [record.publication_date], publication: ['Zenodo'],
    });
    expect(properties.author).toHaveLength(record.authors.length);
    const [author] = record.authors;
    expect(properties.author[0]).toMatchObject({
      type: ['h-card'], properties: { name: [author.name], url: [author.url], uid: [author.url] },
    });
  });
});

test('the launch entry includes the bilingual article and matches the Atom publication time', async ({ page, request, baseURL }) => {
  const [article] = await readItems(page, '/news/launch/', 'article');
  const url = new URL('/news/launch/', baseURL).href;
  const atom = await (await request.get('/feed.xml')).text();
  expect(article.type).toEqual(['h-entry']);
  expect(article.properties).toMatchObject({
    name: ['Словко відкриває український WordNet'], author: ['Словко'], url: [url], uid: [url],
    published: ['2026-12-01T13:30:00Z'],
  });
  expect(atom).toContain('<published>' + article.properties.published[0] + '</published>');
  expect(article.properties.summary[0]).toContain('Що об’єднує');
  expect(article.properties.content[0].value).toContain('З чого почати');
  expect(article.properties.content[0].html).toContain('lang="en"');
  expect(article.properties.content[0].value).toContain('Explore 3,558 concepts');
});

test('empty searches and missing cards yield no dictionary entries', async ({ page }) => {
  const [feed] = await readItems(page, '/browse?q=zzzz-missing-sense', '.empty-state');
  expect(feed.type).toEqual(['h-feed']);
  expect(feed.children || []).toEqual([]);
  expect(await readItems(page, '/concept/missing-sense', '[role="alert"]', 404)).toEqual([]);
});
