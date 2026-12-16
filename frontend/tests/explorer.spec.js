import { test, expect } from '@playwright/test';

test.afterEach(async ({ page }) => {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('distinguish the live dictionary from the downloadable and original archives', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Як цитувати', exact: true }).click();
  const citations = page.getByRole('region', { name: 'Як цитувати Словко' });
  const current = citations.getByRole('listitem').filter({ hasText: 'Набір даних · 18 575 понять' });
  await expect(current.getByRole('link', { name: /^DOI / })).toHaveAttribute('href', 'https://doi.org/10.5281/zenodo.25255780');
  await expect(current.getByRole('link', { name: 'Зміни у випуску' })).toHaveAttribute('href', 'https://zenodo.org/records/25255780/files/RELEASE-NOTES.md?download=1');
  const data = citations.getByRole('listitem').filter({ hasText: 'Архів даних · 10 080 понять' });
  const archived = citations.getByRole('listitem').filter({ hasText: 'Архів даних · 3 558 понять' });
  const software = citations.getByRole('listitem').filter({ hasText: 'Код сайту та API' });
  await expect(data.getByRole('link', { name: /^DOI / })).toHaveAttribute('href', 'https://doi.org/10.5281/zenodo.25028497');
  await expect(archived.getByRole('link', { name: /^DOI / })).toHaveAttribute('href', 'https://doi.org/10.5281/zenodo.24724244');
  await expect(software.getByRole('link', { name: /^DOI / })).toHaveAttribute('href', 'https://doi.org/10.5281/zenodo.24724246');
  const status = page.getByRole('region', { name: 'Статус публікації' });
  await expect(citations).not.toContainText('Цей випуск даних поки що не має DOI.');
  await expect(status).toContainText('Цей випуск даних опубліковано в Zenodo.');
  await expect(status.getByRole('link')).toHaveAttribute('href', 'https://zenodo.org/records/25255780/files/slovko-wordnet-2026-12-15-18575.zip?download=1');
  await expect(data.getByRole('link', { name: 'Завантажити ZIP із Zenodo' })).toHaveAttribute('href', 'https://zenodo.org/records/25028497/files/slovko-wordnet-2026-12-10-10080.zip?download=1');
});

test.describe('public HTML', () => {
  test.use({ javaScriptEnabled: false });

  test('read a sense, follow its parent and open the launch announcement without JavaScript', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('searchbox').fill('лист');
    await page.getByRole('button', { name: 'Знайти' }).click();
    await page.locator('a[href="/concept/ukwn-04195686-n"]').click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('лист');
    await expect(page.locator('link[rel=canonical]')).toHaveAttribute('href', 'https://wordnet.lang.org.ua/concept/ukwn-04195686-n');
    await page.getByRole('link', { name: 'артефакт', exact: true }).click();
    await expect(page.getByRole('heading', { level: 1 })).toHaveText('артефакт');
    await page.getByRole('link', { name: 'Про запуск' }).click();
    await expect(page.getByRole('heading', { name: /Ukrainian WordNet/ })).toBeVisible();
  });
});

test('search a word, distinguish senses, follow a parent and return to the results', async ({ page, context }) => {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('lang', 'uk');
  await page.getByRole('textbox').fill('лист');
  await page.getByRole('textbox').press('Enter');
  const exact = page.getByRole('region', { name: '«лист» · 3 значення' });
  await expect(exact.getByRole('link')).toHaveCount(3);
  await expect(exact).toContainText('орган');
  await exact.getByRole('link', { name: /Плоский виріб/ }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('лист');
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.getByRole('button', { name: 'Копіювати посилання' }).click();
  await expect(page.getByRole('button', { name: 'Скопійовано' })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('http://127.0.0.1:8876/concept/ukwn-04195686-n');
  const tree = page.getByRole('complementary', { name: 'Навігація ієрархією' });
  await tree.getByRole('link', { name: 'артефакт', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('артефакт');
  await page.reload();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('артефакт');
  await page.getByRole('link', { name: 'До результатів пошуку' }).click();
  await expect(exact.getByRole('link')).toHaveCount(3);
  await page.goBack();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('артефакт');
  expect(errors).toEqual([]);
});

test('disconnected concepts remain searchable with local parents and no invented root', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('navigation', { name: 'Дерево іменників' }).getByRole('link', { name: /Окремі гілки · 572 поняття/ }).click();
  await expect(page.getByRole('status')).toHaveText('572 поняття');
  await page.getByRole('textbox').fill('робота');
  await page.getByRole('button', { name: 'Знайти' }).click();
  const exact = page.getByRole('region', { name: '«робота» · 3 значення' });
  await exact.getByRole('link', { name: /Цілеспрямована діяльність/ }).click();
  await expect(page.getByText(/Для цієї гілки ще немає/)).toBeVisible();
  await expect(page.getByText('Шлях від кореня', { exact: true })).toHaveCount(0);
  await page.getByRole('link', { name: /Будь-який конкретний вияв/ }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Поняття за описом');
  await expect(page.getByText('Для цього опису ще не дібрали українського слова.')).toBeVisible();
  await page.getByRole('link', { name: 'До результатів пошуку' }).click();
  await expect(page.getByRole('combobox', { name: 'Показати' })).toHaveValue('disconnected');
  await page.getByRole('combobox', { name: 'Показати' }).selectOption('all');
  await expect(page.getByRole('heading', { name: '«робота» · 5 значень' })).toBeVisible();
});

test('original hash routes, child navigation, review and lexical resources', async ({ page }) => {
  await page.goto('/slovko-3000-20261031.html#/concept/ukwn-00001740-n');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('сутність');
  const tree = page.getByRole('complementary', { name: 'Навігація ієрархією' });
  await tree.locator('.neighbors a').first().click();
  await expect(page).not.toHaveURL(/ukwn-00001740-n$/);
  await tree.getByRole('link', { name: 'сутність', exact: true }).click();
  await expect(page.getByRole('link', { name: 'Q35120', exact: true })).toHaveAttribute('href', 'https://www.wikidata.org/wiki/Q35120');
  await page.goto('/index.html#/browse?id=ukwn-02777507-n&q=абищиця');
  await expect(page.getByRole('heading', { name: 'Близькі за значенням слова' })).toBeVisible();
  await page.locator('.relation-link').filter({ hasText: 'дрібниця' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('дрібниця');
  await page.goto('/#/concept/ukwn-02401652-n');
  await expect(page.getByText('Є застереження аудиту').first()).toBeVisible();
  await page.getByText('Стан перевірки', { exact: true }).click();
  await expect(page.locator('.review-item').first()).toBeVisible();
});

test('empty, error and pagination states, plus Ukrainian coverage copy', async ({ page }) => {
  await page.goto('/#/browse?q=ффффщщ');
  await expect(page.getByRole('heading', { name: 'Збігів не знайдено' })).toBeVisible();
  await page.getByRole('link', { name: 'Усі поняття', exact: true }).click();
  const first = await page.locator('.result-row').first().getAttribute('href');
  await page.getByRole('link', { name: 'Наступна' }).click();
  await expect(page.locator('.result-row').first()).not.toHaveAttribute('href', first);
  await page.getByRole('link', { name: 'Попередня' }).click();
  await expect(page.locator('.result-row').first()).toHaveAttribute('href', first);
  await page.goto('/#/concept/missing');
  await expect(page.getByRole('heading', { name: 'Поняття не знайдено' })).toBeVisible();
  await page.getByRole('navigation', { name: 'Головна навігація' }).getByText('Про дані').click();
  await expect(page.getByRole('heading', { name: 'Хто перевіряв значення' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Завантажити ZIP із Zenodo · 2026-12-15' })).toBeVisible();
});

test('API documentation and the client work with local resources only', async ({ page }) => {
  const external = [];
  await page.route('**/*', route => {
    if (!route.request().url().startsWith('http://127.0.0.1:8876/')) {
      external.push(route.request().url());
      return route.abort();
    }
    return route.continue();
  });
  await page.goto('/');
  await page.getByRole('link', { name: 'листок орган рослини' }).click();
  await expect(page.getByRole('heading', { name: 'листок', exact: true })).toBeVisible();
  for (const [name, prefix] of [['СУМ-20', 'https://sum20ua.com/'], ['ВЕСУМ', 'https://vesum.nlp.net.ua/'], ['УЛІФ', 'https://lcorp.ulif.org.ua/']]) {
    const href = await page.locator('.source-links').getByRole('link', { name: new RegExp(name) }).first().getAttribute('href');
    expect(href.startsWith(prefix)).toBeTruthy();
  }
  await page.getByRole('link', { name: 'API', exact: true }).click();
  await expect(page.getByRole('heading', { name: /Словко · API/ })).toBeVisible();
  await expect(page.locator('.opblock-get')).toHaveCount(4);
  expect(external).toEqual([]);
});

test('find verbs in shared search, follow aspect and manner, and retain the search filter', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'писати', exact: true }).click();
  const pos = page.getByRole('combobox', { name: 'Частина мови' });
  await expect(pos).toHaveValue('all');
  await pos.selectOption('v');
  const exact = page.getByRole('region', { name: '«писати» · 5 значень' });
  await expect(exact).toContainText('Пілот');
  await expect(exact.getByRole('link')).toHaveCount(5);
  await exact.getByRole('link', { name: /Виводити рукою/ }).click();
  await expect(page.getByRole('heading', { name: 'Видова пара' })).toBeVisible();
  await expect(page.getByText('Недоконаний вид')).toBeVisible();
  await expect(page.locator('.source-links').getByRole('link', { name: /ВЕСУМ/ })).toBeVisible();
  await page.getByRole('complementary').getByRole('link', { name: 'написати' }).click();
  await page.reload();
  await expect(page.getByText('Доконаний вид', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'До результатів пошуку' }).click();
  await expect(pos).toHaveValue('v');
  await page.getByRole('textbox').fill('шепотіти');
  await page.getByRole('textbox').press('Enter');
  await page.getByRole('region', { name: '«шепотіти» · 1 значення' }).getByRole('link').click();
  await expect(page.getByRole('heading', { name: 'Спосіб дії', exact: true })).toBeVisible();
  await page.getByRole('complementary').getByRole('link', { name: 'говорити' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('говорити');
  await expect(page.getByRole('heading', { name: 'Способи виконання дії' })).toBeVisible();
});

test('distinguish adjective readings, follow a contrast, and keep a held pair out of the graph', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('region', { name: 'Дослідні добірки' }).getByRole('link', { name: /^Прикметники/ }).click();
  await expect(page.getByRole('status')).toHaveText('5 000 понять');
  await page.getByRole('textbox').fill('білий');
  await page.getByRole('textbox').press('Enter');
  const white = page.getByRole('region', { name: '«білий» · 3 значення' });
  await expect(white.getByRole('link')).toHaveCount(3);
  await white.getByRole('link', { name: /колір крейди/ }).click();
  await expect(page.getByRole('heading', { name: 'Близькі значення' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Протиставлення' })).toBeVisible();
  await expect(page.getByRole('link', { name: /Open English WordNet/ })).toBeVisible();
  await page.getByRole('complementary').getByRole('link', { name: 'чорний' }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('чорний');
  await page.goto('/#/concept/ukadj-icy-feeling');
  await expect(page.getByRole('complementary').getByRole('link')).toHaveCount(0);
  await page.locator('summary').filter({ hasText: 'Перевірені пари' }).click();
  await expect(page.getByText('На перевірці', { exact: true })).toBeVisible();
});
