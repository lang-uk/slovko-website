import { test, expect } from '@playwright/test';

function sourceUrls(record) {
  if (!record || typeof record !== 'object') return [];
  const own = record.url ? [record.url] : [];
  if (record.uk_wikipedia) own.push('https://uk.wikipedia.org/wiki/' + encodeURIComponent(record.uk_wikipedia));
  if (record.en_wikipedia) own.push('https://en.wikipedia.org/wiki/' + encodeURIComponent(record.en_wikipedia));
  return own.concat(Object.values(record).flatMap(sourceUrls));
}

test('source links and relation targets survive loading the interactive card', async ({ page, request }) => {
  for (const id of ['ukwn-04195686-n', 'ukwn-02777507-n', 'ukwn-00003553-n', 'ukwn-00002137-n',
                    'ukv40-ss-v19', 'ukadj-white-colour', 'ukv40-ss-vx0023', 'ukadj-ax0001']) {
    const record = await (await request.get('/api/v1/synsets/' + id)).json();
    const response = await page.goto('/concept/' + id);
    const source = await response.text();
    await expect(page.getByRole('button', { name: 'Копіювати посилання' })).toBeVisible();
    const [served, interactive] = await page.evaluate(html => {
      const source = new DOMParser().parseFromString(html, 'text/html');
      return [source, document].map(doc => Array.from(doc.querySelectorAll('main a[href]'),
        a => new URL(a.getAttribute('href'), location.href).href));
    }, source);
    const required = sourceUrls(record);
    for (const edge of record.relations) {
      const target = edge.other.id || edge.other.concept_id;
      required.push(new URL('/concept/' + target, page.url()).href);
    }
    for (const href of new Set(required)) {
      const url = new URL(href).href;
      expect(served, id + ' source HTML').toContain(url);
      expect(interactive, id + ' interactive HTML').toContain(url);
    }
    const externals = links => [...new Set(links.filter(link => !link.startsWith(new URL(page.url()).origin + '/')))].sort();
    expect(externals(served), id).toEqual(externals(interactive));
  }
});

test('read an attributed example and follow a new adjective or verb relation', async ({ page, request }) => {
  for (const [id, target] of [['ukadj-ax0001', 'ukadj-ax0492'], ['ukv40-ss-vx0023', 'ukv40-ss-v11']]) {
    const card = await (await request.get('/api/v1/synsets/' + id)).json();
    const quote = card.readings[0].evidence[0];
    const response = await page.goto('/concept/' + id);
    const raw = await response.text();
    await expect(page.getByRole('button', { name: 'Копіювати посилання' })).toBeVisible();
    const figures = await page.evaluate(html => [new DOMParser().parseFromString(html, 'text/html'), document]
      .map(doc => Array.from(doc.querySelectorAll('figure'), figure => ({
        text: figure.querySelector('blockquote')?.textContent, credit: figure.querySelector('figcaption')?.textContent,
      }))), raw);
    for (const version of figures) {
      expect(version).toContainEqual({ text: quote.example, credit: 'Засвідчений приклад · ' + quote.attribution });
    }
    await page.getByRole('complementary').locator('a[href="/concept/' + target + '"]').click();
    await expect(page).toHaveURL(new RegExp('/concept/' + target + '$'));
  }
});

test.describe('when scripts are disabled', () => {
  test.use({ javaScriptEnabled: false });

  test('follow a near synonym and distinguish dictionary matches, candidate alignments and pending relations', async ({ page }) => {
    await page.goto('/concept/ukwn-02777507-n');
    const near = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Близькі за значенням слова' }) });
    await near.getByRole('link', { name: 'дрібниця' }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('дрібниця');
    await page.goto('/concept/ukwn-04195686-n');
    for (const name of ['СУМ-20', 'ВЕСУМ', 'УЛІФ']) {
      await expect(page.getByRole('link', { name: new RegExp(name) }).first()).toBeVisible();
    }
    await page.goto('/concept/ukwn-00002137-n');
    await expect(page.getByText('Межі значення перевіряють', { exact: false }).first()).toBeVisible();
    await page.getByText('Запропоновані зв’язки', { exact: true }).click();
    await expect(page.getByText('Ці пропозиції очікують на перевірку.')).toBeVisible();
  });
});
