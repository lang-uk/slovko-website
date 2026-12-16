import { expect, test } from '@playwright/test';

test('search in English, follow a broader sense, and switch the current entry back to Ukrainian', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'English', exact: true }).click();
  await expect(page).toHaveURL(/\/en\/$/);
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  await expect(page.getByRole('heading', { level: 1 })).toHaveText('Dictionary of meanings');
  await expect(page.getByRole('link', { name: /Adverbs.*4,427 concepts/ })).toHaveAttribute('href', '/en/browse?pos=r');
  await page.getByRole('textbox', { name: 'Ukrainian word, description, or concept ID' }).fill('лист');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  const match = page.getByRole('region', { name: '«лист» · 3 senses' });
  await expect(match.getByRole('link')).toHaveCount(3);
  await match.locator('a[href*="ukwn-04195686-n"]').click();
  await expect(page.getByRole('button', { name: 'Copy link' })).toBeVisible();
  await expect(page.locator('h1')).toHaveAttribute('lang', 'uk');
  await expect(page.locator('.definition[lang=uk]')).toContainText('Плоский виріб');
  await page.getByRole('complementary', { name: 'Hierarchy navigation' }).getByRole('link', { name: 'артефакт' }).click();
  const current = new URL(page.url());
  expect(current.pathname).toBe('/en/concept/ukwn-00022119-n');
  expect(current.searchParams.get('q')).toBe('лист');
  await page.getByRole('link', { name: 'Українська', exact: true }).click();
  expect(new URL(page.url()).pathname).toBe('/concept/ukwn-00022119-n');
  expect(new URL(page.url()).searchParams.get('q')).toBe('лист');
  await expect(page.locator('html')).toHaveAttribute('lang', 'uk');
  await expect(page.getByRole('button', { name: 'Копіювати посилання' })).toBeVisible();
});

test('keep browse filters, pagination, and the citation anchor when switching languages', async ({ page }) => {
  await page.goto('/browse?pos=n&filter=disconnected&offset=20');
  await page.getByRole('link', { name: 'English', exact: true }).click();
  await expect(page.getByRole('status')).toHaveText('572 concepts');
  await expect(page.getByLabel('Part of speech')).toHaveValue('n');
  await expect(page.getByLabel('Show', { exact: true })).toHaveValue('disconnected');
  await expect(page.getByRole('navigation', { name: 'Result pages' })).toContainText('Page 2 of 29');
  await page.getByRole('link', { name: 'Next', exact: true }).click();
  await expect(page.getByRole('navigation', { name: 'Result pages' })).toContainText('Page 3 of 29');
  await page.getByRole('link', { name: 'How to cite', exact: true }).click();
  await page.locator('.release-panel').waitFor();
  await expect(page.getByRole('link', { name: 'Українська', exact: true })).toHaveAttribute('href', '/about#citations');
  const status = page.getByRole('region', { name: 'Publication status' });
  await expect(status).toContainText('This dataset version is published on Zenodo.');
  await expect(status.getByRole('link')).toHaveAttribute('href', 'https://zenodo.org/records/25255780/files/slovko-wordnet-2026-12-15-18575.zip?download=1');
  const current = page.getByRole('listitem').filter({ hasText: 'Dataset · 18,575 concepts' });
  await expect(current.getByRole('link', { name: /^DOI / })).toHaveAttribute('href', 'https://doi.org/10.5281/zenodo.25255780');
  await expect(current.getByRole('link', { name: 'Release notes' })).toHaveAttribute('href',
    'https://zenodo.org/records/25255780/files/RELEASE-NOTES.md?download=1');
  const archive = page.getByRole('listitem').filter({ hasText: 'Dataset archive · 10,080 concepts' });
  await expect(archive.getByRole('link', { name: 'Download ZIP from Zenodo' })).toHaveAttribute('href',
    'https://zenodo.org/records/25028497/files/slovko-wordnet-2026-12-10-10080.zip?download=1');
});

test('read adverb evidence and navigate the English API documentation', async ({ page }) => {
  await page.goto('/en/concept/ukadv-ss-av2154');
  await expect(page.getByRole('button', { name: 'Copy link' })).toBeVisible();
  await expect(page.getByRole('heading', { name: /Dictionary sources/ })).toBeVisible();
  await expect(page.locator('.pilot-example blockquote[lang=uk]').first()).toBeVisible();
  await expect(page.getByText('Attested example ·', { exact: false }).first()).toBeVisible();
  const relation = page.getByRole('complementary').getByRole('link', { name: 'активно' });
  await expect(relation).toHaveAttribute('href', '/en/concept/ukadv-ss-av0109');
  await page.getByRole('link', { name: 'API documentation', exact: true }).click();
  await expect(page.locator('#swagger-ui .info .title')).toContainText('Slovko API');
  await expect(page.locator('#swagger-ui')).toContainText('Search or browse concepts');
  await expect(page.getByRole('link', { name: 'Українська', exact: true })).toHaveAttribute('href', '/api/v1/docs');
});

test('both language menus fit a narrow phone screen', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 780 });
  for (const path of ['/', '/en/']) {
    await page.goto(path);
    const menu = page.locator('.site-header nav');
    await menu.locator('.api-link').waitFor();
    await page.evaluate(() => document.fonts.ready);
    const links = await menu.locator('a').evaluateAll(items => items.map(a => a.getBoundingClientRect().toJSON()));
    for (const link of links) {
      expect(link.x).toBeGreaterThanOrEqual(0);
      expect(link.right).toBeLessThanOrEqual(320);
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  }
});

test.describe('English pages without JavaScript', () => {
  test.use({ javaScriptEnabled: false });
  test('browse, read a concept, and open its sources from server-rendered HTML', async ({ page }) => {
    await page.goto('/en/');
    await page.getByRole('searchbox').fill('лист');
    await page.getByRole('button', { name: 'Search', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Search results' })).toBeVisible();
    await page.locator('.result-list a[href="/en/concept/ukwn-04195686-n"]').click();
    await expect(page.getByRole('heading', { name: 'Broader concepts' })).toBeVisible();
    await expect(page.getByRole('link', { name: /SUM-20/ }).first()).toBeVisible();
    await page.getByRole('link', { name: 'Launch announcement', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Slovko launches a Ukrainian WordNet' })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Українська', exact: true })).toHaveAttribute('href', '/news/launch/');
  });
});
