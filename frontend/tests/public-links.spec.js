import { test, expect } from '@playwright/test';

for (const [language, prefix, dedication] of [
  ['uk', '', 'Пам’яті Дарини Недозим та її доньки Руслани, яких росія вбила 2 грудня 2026 року.'],
  ['en', '/en', 'In memory of Daryna Nedozym and her daughter Ruslana, who were killed by russia on 2 December 2026.'],
]) {
  test(`the ${language} memorial is visible in the page HTML and in the browser`, async ({ page }) => {
    for (const path of ['/', '/concept/ukwn-04195686-n', '/news/launch/', '/api/v1/docs']) {
      const response = await page.goto(prefix + path);
      const initial = await page.evaluate(html => new DOMParser().parseFromString(html, 'text/html')
        .querySelector('.memorial p')?.textContent, await response.text());
      expect(initial).toBe(dedication);
      if (path === '/' || path.startsWith('/concept/')) await page.locator('.site-header .api-link').waitFor();
      const banner = page.locator('.memorial');
      await expect(banner).toHaveCount(1);
      await expect(banner).toHaveText(dedication);
      await expect(banner).toHaveAttribute('lang', language);
      await expect(banner.locator('time')).toHaveAttribute('datetime', '2026-12-02');
      await expect(banner).toBeInViewport();
    }
  });
}

test('the home page gives each part of speech a primary link in HTML and React', async ({ page, isMobile }) => {
  const response = await page.goto('/');
  const raw = await response.text();
  await page.locator('.word-diagram').waitFor();
  await expect(page.locator('.entry-cards .entry-card')).toHaveCount(4);
  const versions = await page.evaluate(html => [new DOMParser().parseFromString(html, 'text/html'), document]
    .map(doc => Array.from(doc.querySelectorAll('.entry-cards .entry-card'), link => [
      link.querySelector('h3').textContent, link.querySelector('.collection-count').textContent.replace(/\s+/g, ' '),
      link.getAttribute('href'),
    ])), raw);
  for (const cards of versions) {
    expect(cards).toEqual([['Іменники', '5 000 понять', '/browse?pos=n'],
      ['Дієслова', '5 000 понять', '/browse?pos=v'], ['Прикметники', '5 000 понять', '/browse?pos=a'],
      ['Прислівники', '5 000 понять', '/browse?pos=r']]);
  }
  if (isMobile) {
    const lastCollection = await page.locator('.entry-card').last().boundingBox();
    const example = await page.locator('.word-diagram').boundingBox();
    expect(lastCollection.y + lastCollection.height).toBeLessThan(example.y);
  }
  await page.getByRole('region', { name: 'Дослідні добірки' }).getByRole('link', { name: /Прислівники/ }).click();
  await expect(page.getByRole('status')).toHaveText('5 000 понять');
  await page.getByRole('textbox').fill('раніше');
  await page.getByRole('button', { name: 'Знайти' }).click();
  await expect(page.getByRole('region', { name: '«раніше» · 4 значення' }).getByRole('link')).toHaveCount(4);
});

test('both audited senses of втеча are searchable and link to their broader concept', async ({ page }) => {
  await page.goto('/browse?pos=n&q=втеча');
  const readings = page.getByRole('region', { name: '«втеча» · 2 значення' });
  const first = readings.getByRole('link', { name: /Самовільне залишення/ });
  await expect(first).toHaveAttribute('href', /\/concept\/ukwn-00046918-n/);
  await expect(readings.getByRole('link', { name: /уникнути переслідування/ })).toHaveAttribute('href', /\/concept\/ukwn-00059563-n/);
  await first.click();
  await page.getByRole('complementary', { name: 'Навігація ієрархією' }).getByRole('link', { name: 'відхід', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('відхід');
});

test('follow the newly connected path from вибори to голосування', async ({ page }) => {
  await page.goto('/concept/ukwn-00182630-n');
  await page.getByRole('button', { name: 'Копіювати посилання' }).waitFor();
  const tree = page.getByRole('complementary', { name: 'Навігація ієрархією' });
  await tree.getByRole('link', { name: 'голосування', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('голосування');
  await expect(page).toHaveURL(/\/concept\/ukwn-00184354-n/);
});

test('show the Kobza quotation and its independent source in both languages', async ({ page }) => {
  for (const [prefix, name] of [['', 'Корпус Kobza'], ['/en', 'Kobza corpus']]) {
    const response = await page.goto(prefix + '/concept/ukadv-ss-avf22992');
    expect(await response.text()).toContain(name);
    await page.locator('.pilot-example').first().waitFor();
    const sources = page.getByRole('link', { name, exact: true });
    await expect(sources).toHaveCount(2);
    await expect(sources.first()).toHaveAttribute('href', 'https://lntu.edu.ua/uk/struktura/cafedries/kafedra-ekolohiyi');
    await expect(sources.last()).toHaveAttribute('href', 'http://kinokolo.ua/argument/2307/');
    await expect(page.locator('.pilot-example blockquote')).toHaveCount(1);
    await expect(page.locator('.pilot-example blockquote')).toContainText('споглядально');
  }
});

test('the explorer links related senses and distinguishes quotation sources', async ({ page }) => {
  await page.goto('/concept/ukv40-ss-vx1185');
  await page.getByRole('button', { name: 'Копіювати посилання' }).waitFor();
  await expect(page.locator('a[href*="/concept/ukv40-ss-vx0496"]').first()).toContainText('бажати');
  await page.goto('/concept/ukadj-ax0707');
  await page.getByRole('button', { name: 'Копіювати посилання' }).waitFor();
  await expect(page.locator('a[href*="/concept/ukadj-ax3088"]').first()).toContainText('аморальний');
  for (const [prefix, corpus] of [['', 'Корпус PluG'], ['/en', 'PluG corpus']]) {
    await page.goto(prefix + '/concept/ukadv-ss-avc0003');
    const example = page.locator('figure.pilot-example').filter({ hasText: 'Діамантовий перстень' });
    await expect(example.locator('blockquote')).toHaveAttribute('cite', 'https://zenodo.org/records/19482961');
    await expect(example.getByRole('link', { name: corpus })).toHaveAttribute('href', 'https://zenodo.org/records/19482961');
    await expect(example.locator('a[href*="sum11"]')).toHaveCount(0);
    await expect(page.locator('a[href*="sum11.wdbk.org"]').first()).toBeVisible();
  }
});

test('follow the new noun hierarchy and check the sources for an editorial adverb', async ({ page }) => {
  await page.goto('/concept/ukwn-02329084-n');
  await page.locator('a[href*="/concept/ukwn-02326554-n"]').filter({ hasText: 'зайцеві' }).first().click();
  await expect(page.getByRole('heading', { name: 'зайцеві', exact: true }).first()).toBeVisible();
  for (const [prefix, explanation] of [['', 'Словник підтверджує частину мови.'], ['/en', 'The dictionary confirms the part of speech.']]) {
    const response = await page.goto(prefix + '/concept/ukadv-ss-avr06827');
    const html = await response.text();
    expect(html).toContain(explanation);
    expect(html).toContain('uk.wikipedia.org/?curid=2789157');
    await expect(page.getByText(explanation, { exact: false })).toBeVisible();
    await expect(page.locator('figure.pilot-example blockquote')).toHaveAttribute('cite', /pravda\.com\.ua/);
    await expect(page.locator('a[href*="uk.wikipedia.org/?curid=2789157"]')).toBeVisible();
  }
});

test('the academic access note appears once in both versions of the About page', async ({ page }) => {
  for (const [prefix, note] of [
    ['', 'Під час роботи над Словком ми користувалися моделями OpenAI за академічною передплатою.'],
    ['/en', 'We used OpenAI models through an academic subscription while developing Slovko.'],
  ]) {
    const response = await page.goto(prefix + '/about#acknowledgment');
    const initial = await page.evaluate(html => new DOMParser().parseFromString(html, 'text/html')
      .querySelector('#acknowledgment')?.textContent, await response.text());
    expect(initial).toBe(note);
    await page.locator('.release-panel').waitFor();
    await expect(page.locator('#acknowledgment')).toHaveText(note);
    await expect(page.getByText(note, { exact: true })).toBeInViewport();
  }
});

test('the citation page offers the direct archive download in the server and interactive copy', async ({ page }) => {
  const response = await page.goto('/about#citations');
  const raw = await response.text();
  await page.locator('.release-panel').waitFor();
  const versions = await page.evaluate(html => [new DOMParser().parseFromString(html, 'text/html'), document].map(doc => {
    const section = doc.querySelector('section[aria-labelledby="publication-status"]');
    const download = doc.querySelector('#citations a[href*=".zip"]');
    return { heading: section.querySelector('h2').textContent, paragraphs: Array.from(section.querySelectorAll('p'), p => p.textContent),
      download: download.href, archive: download.closest('li').querySelector('strong').textContent,
      notes: download.closest('li').querySelector('a[href*="RELEASE-NOTES"]').href,
      rights: /ліцензі|перевірк[аиу] прав|обмежено доступ/i.test(section.textContent) };
  }), raw);
  expect(versions[0]).toEqual(versions[1]);
  expect(versions[0]).toMatchObject({ heading: 'Статус публікації', rights: false,
    download: 'https://zenodo.org/records/25255780/files/slovko-wordnet-2026-12-15-18575.zip?download=1',
    notes: 'https://zenodo.org/records/25255780/files/RELEASE-NOTES.md?download=1' });
  expect(versions[0].archive).toMatch(/Архів даних · 18\s575 понять/);
  expect(versions[0].paragraphs.join(' ')).toMatch(/На сайті доступно 20\s000 понять/);
});

test('get the archive instructions, download the converter and switch languages at the wn example', async ({ page }) => {
  await page.goto('/about#citations');
  await page.locator('.release-panel').waitFor();
  await page.locator('#citations').getByRole('link', { name: /SQLite, JSONL і Python \(wn\)/ }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Як працювати з даними');
  await expect(page.getByRole('link', { name: 'Завантажити ZIP із Zenodo' })).toHaveAttribute('href',
    'https://zenodo.org/records/25255780/files/slovko-wordnet-2026-12-15-18575.zip?download=1');
  await expect(page.getByRole('link', { name: 'Зміни у випуску' })).toHaveAttribute('href', 'https://zenodo.org/records/25255780/files/RELEASE-NOTES.md?download=1');
  await page.getByRole('link', { name: 'Python · wn' }).click();
  await expect(page.locator('#wn-title')).toBeInViewport();
  await expect(page.locator('#wn')).toContainText('готовий файл slovko.xml');
  await page.getByText('Як створити XML, якщо є лише JSONL').click();
  const download = page.waitForEvent('download');
  await page.getByRole('link', { name: /export_wordnet\.py/ }).click();
  const converter = await download;
  expect(converter.suggestedFilename()).toBe('export_wordnet.py');
  expect(await converter.failure()).toBeNull();
  await page.getByRole('link', { name: 'English', exact: true }).click();
  await expect(page).toHaveURL(/\/en\/data-guide#wn$/);
  await expect(page.locator('#wn-title')).toContainText('Explore relations with wn');
  await expect(page.locator('#wn-title')).toBeInViewport();
  await expect(page.locator('#wn')).toContainText('slovko:2026-12-15');
  await expect(page.locator('#wn')).toContainText('ready-to-use slovko.xml');
  const relations = page.locator('#wn details').filter({ hasText: 'near_synonym' });
  await relations.locator('summary').click();
  await expect(relations.locator('pre')).toBeVisible();
  await page.setViewportSize({ width: 320, height: 780 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  await page.getByRole('link', { name: 'Use the API for current data' }).click();
  await page.getByRole('link', { name: /Using the archive/ }).click();
  await expect(page).toHaveURL(/\/en\/data-guide$/);
});

test('copy runnable snippets from the local data guide', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', { value: {
      writeText: async text => { window.copiedSnippet = text; },
    } });
  });
  await page.goto('/');
  await page.locator('.word-diagram').waitFor();
  await page.getByRole('contentinfo').getByRole('link', { name: 'Як працювати з даними' }).click();
  const snippet = page.locator('#wn .guide-snippet').filter({ hasText: 'wn.add(' });
  await snippet.getByRole('button', { name: 'Копіювати' }).click();
  await expect(snippet.getByRole('button')).toHaveText('Скопійовано');
  expect(await page.evaluate(() => window.copiedSnippet)).toBe('import wn\n\nwn.add("slovko.xml")');
});

for (const [prefix, heading, sense] of [
  ['', 'Ліцензія даних і цитати', 'значення 2'],
  ['/en', 'Data license and quotations', 'sense 2'],
]) {
  test(`read the rights notice and follow the literary quotation in ${heading}`, async ({ page, request }) => {
    const { data_license: proposal } = await (await request.get('/api/v1/dataset')).json();
    expect([proposal.status, proposal.identifier, proposal.scope]).toEqual(['proposed', 'CC-BY-4.0', 'slovko_original_contributions']);
    await page.goto(prefix + '/about#citations');
    await page.locator('.release-panel').waitFor();
    await page.getByRole('main').getByRole('link', { name: heading }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(heading);
    await expect(page.getByRole('main').getByRole('link', { name: 'CC BY 4.0' })).toHaveAttribute('href', prefix ? proposal.url : proposal.url + 'deed.uk');
    await page.getByRole('link', { name: 'ненароком', exact: true }).click();
    const card = await (await request.get('/api/v1/synsets/ukadv-ss-av0863')).json();
    const quote = card.readings[0].evidence[0];
    const figure = page.locator('figure').filter({ hasText: 'Євген Гуцало' });
    await expect(figure.locator('blockquote')).toHaveText('боїшся оступитись чи ненароком ударити глечиком об дерево');
    await expect(figure.locator('blockquote')).toHaveAttribute('cite', quote.quoted_work.url);
    await expect(figure.getByRole('link', { name: '«Княжа гора»' })).toHaveAttribute('href', quote.quoted_work.url);
    await expect(figure.getByRole('link', { name: new RegExp(sense) })).toHaveAttribute('href', quote.url);
  });
}

function sourceUrls(record) {
  if (!record || typeof record !== 'object') return [];
  const own = record.url ? [record.url] : [];
  if (record.uk_wikipedia) own.push('https://uk.wikipedia.org/wiki/' + encodeURIComponent(record.uk_wikipedia));
  if (record.en_wikipedia) own.push('https://en.wikipedia.org/wiki/' + encodeURIComponent(record.en_wikipedia));
  return own.concat(Object.values(record).flatMap(sourceUrls));
}

test('source links and relation targets survive loading the interactive card', async ({ page, request }) => {
  for (const id of ['ukwn-04195686-n', 'ukwn-02777507-n', 'ukwn-00003553-n', 'ukwn-00002137-n',
                    'ukv40-ss-v19', 'ukadj-white-colour', 'ukv40-ss-vx0023', 'ukadj-ax0001', 'ukadv-ss-av0033',
                    'ukadv-ss-av5850', 'ukadv-ss-av4594']) {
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

test('read an attributed example and follow adjective, verb and adverb relations', async ({ page, request }) => {
  for (const [id, target] of [
    ['ukadj-ax0001', 'ukadj-ax0492'], ['ukv40-ss-vx0023', 'ukv40-ss-v11'], ['ukadv-ss-av0003', 'ukadv-ss-av0027'],
    ['ukadj-ax2652', 'ukadj-ax0505'], ['ukv40-ss-vx2679', 'ukv40-ss-vx0687'],
    ['ukv40-ss-vx3233', 'ukv40-ss-v05'], ['ukadv-ss-av2154', 'ukadv-ss-av0109'],
    ['ukv40-ss-vx5708', 'ukv40-ss-vx2294'], ['ukadj-ax2782', 'ukadj-ax0681'], ['ukadv-ss-av2654', 'ukadv-ss-av0345'],
    ['ukv40-ss-vx9198', 'ukv40-ss-v02'], ['ukadj-ax5626', 'ukadj-ax2204'], ['ukadv-ss-av5850', 'ukadv-ss-av5627'],
  ]) {
    const card = await (await request.get('/api/v1/synsets/' + id)).json();
    const quote = card.readings[0].evidence[0];
    const response = await page.goto('/concept/' + id);
    const raw = await response.text();
    await expect(page.getByRole('button', { name: 'Копіювати посилання' })).toBeVisible();
    const figures = await page.evaluate(html => [new DOMParser().parseFromString(html, 'text/html'), document]
      .map(doc => Array.from(doc.querySelectorAll('figure'), figure => ({
        text: figure.querySelector('blockquote')?.textContent, credit: figure.querySelector('figcaption')?.textContent,
        source: figure.querySelector('figcaption a:last-child')?.href,
      }))), raw);
    for (const version of figures) {
      expect(version).toContainEqual({ text: quote.example, credit: expect.stringContaining('Засвідчений приклад · ' + quote.attribution), source: quote.url });
    }
    await page.getByRole('complementary').locator('a[href="/concept/' + target + '"]').click();
    await expect(page).toHaveURL(new RegExp('/concept/' + target + '$'));
  }
});

test('show an unpublished adverb proposal without linking to a missing entry', async ({ page }) => {
  const response = await page.goto('/concept/ukadv-ss-av4668');
  await page.getByRole('button', { name: 'Копіювати посилання' }).waitFor();
  await page.getByText('Як перевіряли це значення', { exact: true }).click();
  await expect(page.locator('.review-item').filter({ hasText: 'av5697' })).toContainText('помісячно');
  for (const html of [await response.text(), await page.content()]) {
    expect(html).toContain('місячний · СУМ-11');
    expect(html).toContain('помісячно (<code>av5697</code>)');
    expect(html).not.toMatch(/href="[^"]*av5697/);
  }
});

test('read both diagnostics for a reviewed verb pair in their original order', async ({ page, request }) => {
  const id = 'ukv40-ss-vx1011';
  const card = await (await request.get('/api/v1/synsets/' + id)).json();
  const review = card.decisions.find(c => c.id === 'vr26-vx0022-vx1011').verb_review;
  const response = await page.goto('/concept/' + id);
  const raw = await response.text();
  await page.getByRole('button', { name: 'Копіювати посилання' }).waitFor();
  await page.locator('summary').filter({ hasText: 'Перевірені пари' }).click();
  const title = 'Як перевіряли «брати» і «охопити»';
  const summary = page.getByText(title, { exact: true });
  await summary.click();
  const panel = summary.locator('..');
  for (const text of [review.review_a.diagnostic, review.review_b.diagnostic, review.aspect_check.right_counterexample]) {
    await expect(panel.getByText(text, { exact: true })).toBeVisible();
    expect(await page.evaluate(([html, value]) => new DOMParser().parseFromString(html, 'text/html')
      .querySelector('main').textContent.includes(value), [raw, text])).toBe(true);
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
