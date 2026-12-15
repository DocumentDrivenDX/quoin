// The page against a served host: streaming, refusals, reload, a second tab and axe.
import AxeBuilder from '@axe-core/playwright';
import {expect, test as base, type Page} from '@playwright/test';
import {Host} from './host';

const test = base.extend<object, {host: Host}>({
  host: [async ({}, use) => {
    const host = await Host.create();
    try { await use(host); } finally { await host.stop(); }
  }, {scope: 'worker', timeout: 120_000}],
});

const COSTS = 'Storage costs rose by nine percent, mostly from overtime [doc-harbor-costs].';
const answers = (page: Page) => page.locator('#log li[data-kind="assistant"]');
const tools = (page: Page) => page.locator('#log li[data-kind="tool"]');

async function signIn(page: Page, host: Host, person: string): Promise<void> {
  await page.goto(`${host.url}/apps/quoin/`);
  await page.getByLabel('Signed in as').selectOption(person);
}

async function begin(page: Page, host: Host, person: string, engagement: string): Promise<void> {
  await signIn(page, host, person);
  await page.getByRole('button', {name: engagement}).click();
  await expect(page.getByRole('heading', {name: engagement})).toBeVisible();
}

async function ask(page: Page, text: string): Promise<void> {
  await page.getByLabel('Your question').fill(text);
  await page.getByRole('button', {name: 'Ask'}).click();
}

async function accessible(page: Page): Promise<void> {
  const found = await new AxeBuilder({page}).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect(found.violations).toEqual([]);
}

test('an answer streams after its tool rows and cites the document', async ({page, host}) => {
  await begin(page, host, 'lead', 'Harbor warehouse review');
  await page.evaluate(() => {
    const seen: {text: string; tools: number}[] = [];
    Object.assign(window, {seen});
    new MutationObserver(() => {
      const text = document.querySelector('#live')?.textContent ?? '';
      if (text && text !== seen.at(-1)?.text) seen.push({text, tools: document.querySelectorAll('#log li[data-kind="tool"]').length});
    }).observe(document.querySelector('#live')!, {childList: true, characterData: true, subtree: true});
  });
  await ask(page, 'What does the cost summary say?');
  await expect(answers(page)).toHaveText([COSTS]);
  await expect(page.locator('#live')).toBeHidden();
  await expect(tools(page)).toHaveText(['Listing the documents of eng-harbor', 'Reading doc-harbor-costs']);
  await expect(page.locator('#working')).toHaveText('The answer is complete.');
  const seen = await page.evaluate(() => (window as unknown as {seen: {text: string; tools: number}[]}).seen);
  expect(seen.length).toBeGreaterThanOrEqual(3);
  for (const step of seen) {
    expect(COSTS.startsWith(step.text.trimEnd())).toBe(true);
    expect(step.tools).toBe(2);
  }
  await accessible(page);
});

test('a document the person is excluded from is refused with none of its text', async ({page, host}) => {
  await begin(page, host, 'reviewer', 'Harbor warehouse review');
  await ask(page, 'What does doc-harbor-costs say?');
  await expect(tools(page).last()).toHaveText('Reading doc-harbor-costs: not available to you');
  await expect(answers(page)).toHaveText(['I could not open that. It may not be available to you.']);
  const shown = await page.content();
  expect(shown).not.toContain('MARKER-');
  expect(shown).not.toContain('nine percent');
  expect(host.recorded()).not.toContain('MARKER-');
  await accessible(page);
});

test('people see only their own engagements', async ({page, host}) => {
  await signIn(page, host, 'analyst');
  await expect(page.locator('#engagements button')).toHaveText(['Harbor warehouse review']);
  await page.getByLabel('Signed in as').selectOption('guest');
  await expect(page.getByText('You have no engagements.')).toBeVisible();
  await accessible(page);
});

test('a reload and a second tab follow a running answer without repeating it', async ({page, host, context}) => {
  await begin(page, host, 'lead', 'Meadow store survey');
  await ask(page, 'What do the survey notes say?');
  await expect(page.locator('#live')).toBeVisible();
  const second = await context.newPage();
  await Promise.all([page.reload(), second.goto(`${host.url}/apps/quoin/`)]);
  for (const tab of [page, second]) {
    await expect(tab.locator('#working')).toHaveText('The answer is complete.');
    await expect(answers(tab)).toHaveText(['Forty shoppers were asked about opening hours [doc-meadow-notes].']);
    await expect(tab.locator('#log li[data-kind="user"]')).toHaveCount(1);
    await expect(tab.locator('#live')).toBeHidden();
    await expect(tab.getByRole('button', {name: 'Ask'})).toBeEnabled();
  }
});

test('a page left open after someone else signs in can do nothing', async ({page, host, context}) => {
  await begin(page, host, 'lead', 'Meadow store survey');
  const second = await context.newPage();
  await signIn(second, host, 'analyst');
  await expect(second.locator('#engagements button')).toHaveCount(1);
  await ask(page, 'What do the survey notes say?');
  await expect(page.getByRole('status').first()).toContainText('Someone else is now signed in here');
  await expect(answers(page)).toHaveCount(0);
});

test('an answer whose host was killed can be continued', async ({page, host}) => {
  await begin(page, host, 'lead', 'Harbor warehouse review');
  await ask(page, 'What does the cost summary say?');
  await expect(page.locator('#live')).toBeVisible();
  await host.end('SIGKILL');
  await host.serve();
  await signIn(page, host, 'lead');
  await page.getByRole('button', {name: 'Continue the interrupted answer'}).click({timeout: 30_000});
  await expect(answers(page)).toHaveText([COSTS]);
  await expect(page.locator('#working')).toHaveText('The answer is complete.');
  await expect(page.getByRole('button', {name: 'Continue the interrupted answer'})).toBeHidden();
});
