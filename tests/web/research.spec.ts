// Company research on the page: confirm, keep terms inside, read the brief.
import {readFileSync} from 'node:fs';
import type {Page} from '@playwright/test';
import {accessible, answers, ask, expect, signIn, test, tools} from './fixtures';
import type {Host} from './host';

const COMPANY = 'Example Industries, example-industries.example (private)';
const withheld = (page: Page) => page.getByLabel('Terms to keep out of searches, one on each line');
const confirm = (page: Page) => page.getByRole('button', {name: 'Confirm and start'});

async function propose(page: Page, host: Host, person = 'analyst'): Promise<void> {
  await signIn(page, host, person);
  await page.getByRole('button', {name: 'Research a company'}).click();
  await ask(page, 'Research Example Industries (example-industries.example), a private company.');
  await expect(page.locator('#proposed')).toHaveText(COMPANY);
}

async function research(page: Page, host: Host, terms = ''): Promise<void> {
  await propose(page, host);
  await withheld(page).fill(terms);
  await confirm(page).click();
  await expect(answers(page).last()).toContainText('The brief is ready.', {timeout: 60_000});
}

test('a confirmed company is researched into an internal and a shareable brief', async ({page, host}) => {
  test.setTimeout(120_000);
  await propose(page, host);
  await expect(tools(page)).toHaveText(['Proposing Example Industries']);
  await accessible(page);
  await withheld(page).fill('Northgate\n\n  Meadow Stores ');
  await confirm(page).click();
  await expect(page.locator('#confirm')).toBeHidden();
  await expect(page.locator('#kept-inside')).toHaveText('Kept out of searches: Northgate, Meadow Stores');
  await expect(answers(page).last()).toContainText('The brief is ready.', {timeout: 60_000});
  await expect(tools(page).filter({hasText: 'not '})).toHaveCount(0);
  await expect(page.locator('#sources li')).toHaveCount(5);

  await page.getByRole('button', {name: 'Open the internal brief'}).click();
  const brief = page.locator('#brief-text');
  await expect(brief).toContainText('Internal. Hypothesis.');
  await accessible(page);
  await page.getByRole('button', {name: 'Open the shareable brief'}).click();
  await expect(page.getByRole('heading', {name: 'Shareable brief'})).toBeVisible();
  await expect(brief).toContainText('Example Industries makes steel shelving for small warehouses.');
  await expect(brief).not.toContainText('Internal.');
  const saved = page.waitForEvent('download');
  await page.getByRole('link', {name: 'Download this version'}).click();
  const download = await saved;
  expect(download.suggestedFilename()).toBe('shareable-brief.md');
  expect(readFileSync(await download.path(), 'utf8')).toBe(await brief.textContent());
});

test('the page shows escaped text as it was written, and the download keeps the escapes', async ({page, host}) => {
  test.setTimeout(120_000);
  await research(page, host);
  const markdown = String.raw`# R&amp;D \#1` + '\n\n' + String.raw`- Sales were &lt;!--not--&gt; \$5 \\ &amp;lt; \*profitable\*` + '\n';
  await page.route('**/operations/render_brief', async route => {
    const response = await route.fetch();
    const made = await response.json();
    made.result.markdown = markdown;
    await route.fulfill({response, json: made});
  });
  await page.getByRole('button', {name: 'Open the shareable brief'}).click();
  await expect(page.locator('#brief-title')).toBeVisible();
  expect(await page.locator('#brief-text').textContent()).toBe('# R&D #1\n\n- Sales were <!--not--> $5 \\ &lt; *profitable*\n');
  const saved = page.waitForEvent('download');
  await page.getByRole('link', {name: 'Download this version'}).click();
  expect(readFileSync(await (await saved).path(), 'utf8')).toBe(markdown);
});

test('a reload returns to the research, and reopening it asks again with the same terms', async ({page, host}) => {
  test.setTimeout(120_000);
  await research(page, host, 'Northgate');
  await page.reload();
  await expect(page.locator('#subject')).toHaveText(COMPANY);
  await expect(page.locator('#sources li')).toHaveCount(5);
  await page.getByRole('button', {name: 'Change the company or terms'}).click();
  await expect(page.locator('#proposed')).toHaveText(COMPANY);
  await expect(withheld(page)).toHaveValue('Northgate');
  await expect(page.locator('#confirmed')).toBeHidden();
  await expect(confirm(page)).toBeEnabled();
});

test('a term that names the company is refused, and the form stays as it was', async ({page, host}) => {
  await propose(page, host);
  await withheld(page).fill('Example');
  await confirm(page).click();
  await expect(page.locator('#notice')).toHaveText('That cannot be confirmed. Check the terms: none may be part of the company’s own name or website.');
  await expect(withheld(page)).toHaveValue('Example');
  await expect(confirm(page)).toBeEnabled();
  await expect(page.locator('#log li[data-kind="user"]')).toHaveCount(1);
});

test("changing the person removes the research, also when its records arrive late", async ({page, host}) => {
  await propose(page, host);
  let release = (): void => {};
  const opened = new Promise<void>(done => { release = done; });
  let read = (): void => {};
  const loading = new Promise<void>(done => { read = done; });
  await page.route('**/operations/read_subject', async route => {
    const response = await route.fetch();
    read();
    await opened;
    await route.fulfill({response});
  });
  await page.reload();
  await loading;
  await page.getByLabel('Signed in as').selectOption('reviewer');
  await expect(page.getByRole('button', {name: 'Research a company'})).toBeVisible();
  await page.getByRole('button', {name: 'Research a company'}).click();
  await expect(page.getByRole('heading', {name: 'Company research'})).toBeVisible();
  const late = page.waitForResponse('**/operations/read_subject');
  release();
  await (await late).finished();
  await page.evaluate(() => new Promise(done => setTimeout(done, 200)));
  await expect(page.locator('#research')).toBeHidden();
  expect(await page.locator('#research').textContent()).not.toContain('Example Industries');
});
