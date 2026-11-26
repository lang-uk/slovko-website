import { test, expect } from '@playwright/test';

test.afterEach(async ({ page }) => {
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
});

test('search a word, distinguish senses, follow a parent and return to the results', async ({ page, context }) => {
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto('/');
  await expect(page.locator('html')).toHaveAttribute('lang', 'uk');
  await page.getByRole('textbox').fill('лист');
  await page.getByRole('textbox').press('Enter');
  const exact = page.getByRole('region', { name: '«лист» · 2 значення' });
  await expect(exact.getByRole('link')).toHaveCount(2);
  await expect(exact).toContainText('орган');
  await exact.getByRole('link', { name: /Плоский виріб/ }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('лист');
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.getByRole('button', { name: 'Копіювати посилання' }).click();
  await expect(page.getByRole('button', { name: 'Скопійовано' })).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe('http://127.0.0.1:8876/#/concept/ukwn-04195686-n');
  const tree = page.getByRole('complementary', { name: 'Навігація ієрархією' });
  await tree.getByRole('link', { name: 'артефакт', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('артефакт');
  await page.reload();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('артефакт');
  await page.getByRole('link', { name: 'До результатів пошуку' }).click();
  await expect(exact.getByRole('link')).toHaveCount(2);
  await page.goBack();
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('артефакт');
  expect(errors).toEqual([]);
});

test('disconnected concepts remain searchable with local parents and no invented root', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: /375 понять Окремі гілки/ }).click();
  await expect(page.getByRole('status')).toHaveText('375 понять');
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
  await expect(page.getByRole('combobox')).toHaveValue('disconnected');
  await page.getByRole('combobox').selectOption('all');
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
  await expect(page.getByText(/Відкрита публікація можлива після перевірки прав/)).toBeVisible();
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
