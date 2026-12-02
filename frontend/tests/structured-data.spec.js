import { expect, test } from '@playwright/test';

test('each sense publishes its definition and the breadcrumb trail visitors can follow', async ({ page, request }) => {
  const origin = 'https://wordnet.lang.org.ua';
  const islands = await (await request.get('/api/v1/synsets?filter=disconnected&limit=1')).json();
  for (const id of ['ukwn-04195686-n', 'ukwn-13173519-n', 'ukv40-ss-v19', 'ukadj-white-colour', 'ukwn-00001930-n', islands.items[0].id]) {
    const record = await (await request.get('/api/v1/synsets/' + id)).json();
    const path = '/concept/' + id;
    const url = origin + path;
    const response = await page.goto(path + '?q=лист');
    expect(response.status()).toBe(200);
    const html = await response.text();
    await expect(page.getByRole('button', { name: 'Копіювати посилання' })).toBeVisible();
    const [raw, interactive] = await page.evaluate(html => {
      const read = doc => ({
        data: Array.from(doc.querySelectorAll('head script[type="application/ld+json"]'), el => JSON.parse(el.textContent)),
        trail: Array.from(doc.querySelectorAll('#breadcrumbs li'), li => {
          const label = li.querySelector('a, [aria-current="page"]');
          return [label.textContent, label.getAttribute('href')];
        }),
      });
      return [read(new DOMParser().parseFromString(html, 'text/html')), read(document)];
    }, html);
    expect(interactive).toEqual(raw);
    const heading = record.label_kind === 'lemma' ? record.label : 'Поняття за описом';
    expect(raw.trail).toEqual([['Словко', '/'], ['Покажчик понять', '/browse'], [heading, null]]);
    expect(raw.data).toHaveLength(1);
    expect(raw.data[0]['@context']).toBe('https://schema.org');
    const nodes = Object.fromEntries(raw.data[0]['@graph'].map(node => [node['@type'], node]));
    const crumbs = nodes.BreadcrumbList;
    expect(crumbs.itemListElement).toEqual(raw.trail.map(([name, href], index) => ({
      '@type': 'ListItem', position: index + 1, name, item: href ? origin + href : url,
    })));
    expect(nodes.WebPage).toMatchObject({
      '@id': url, inLanguage: 'uk', breadcrumb: { '@id': crumbs['@id'] }, mainEntity: { '@id': nodes.DefinedTerm['@id'] },
    });
    expect(nodes.WebPage.citation || []).toEqual(record.dataset_citations.map(source => ({
      '@type': 'CreativeWork', '@id': source.url, name: source.title, identifier: source.doi,
    })));
    expect(nodes.DefinedTerm).toMatchObject({ url, termCode: id, description: record.definition, inDefinedTermSet: origin + '/browse' });
    expect(nodes.DefinedTerm.name).toBe(record.label_kind === 'lemma' ? record.label : undefined);
    expect(nodes.DefinedTerm.alternateName || []).toEqual(record.lemmas.filter(lemma => lemma !== record.label));
  }
});
