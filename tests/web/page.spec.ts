// The page against a served host: streaming, refusals, reload, a second tab and axe.
import type {Page} from '@playwright/test';
import {accessible, answers, ask, expect, signIn, test, tools} from './fixtures';
import type {Host} from './host';

const COSTS = 'Storage costs rose by nine percent, mostly from overtime [doc-harbor-costs].';

async function begin(page: Page, host: Host, person: string, engagement: string): Promise<void> {
  await signIn(page, host, person);
  await page.getByRole('button', {name: engagement}).click();
  await expect(page.getByRole('heading', {name: engagement})).toBeVisible();
}

test('an answer streams after its tool rows and cites the document', async ({page, host}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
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

test('a search shows what was looked for', async ({page, host}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  await ask(page, 'Which documents mention overtime?');
  await expect(tools(page)).toHaveText(['Searching eng-harbor for “overtime”', 'Reading doc-harbor-costs']);
  await expect(answers(page)).toHaveText([COSTS]);
});

test('a first visit lists the engagements once the access rows are there', async ({page, host}) => {
  let listed = 0;
  await page.route('**/operations/list_engagements', route => listed++ ? route.continue() : route.fulfill({json: {status: 'succeeded', invocation: '', result: {engagements: [], more: false}}}));
  await page.route('**/operations/refresh_access', route => route.fulfill({json: {status: 'succeeded', invocation: '', result: {changed: true}}}));
  await signIn(page, host, 'analyst');
  await expect(page.locator('#engagements button')).toHaveText(['Harbor warehouse review']);
  expect(listed).toBe(2);
});

test('people see only their own engagements', async ({page, host}) => {
  await signIn(page, host, 'analyst');
  await expect(page.locator('#engagements button')).toHaveText(['Harbor warehouse review']);
  await page.getByLabel('Signed in as').selectOption('guest');
  await expect(page.getByText('You have no engagements.')).toBeVisible();
  await accessible(page);
});

test('a reload and a second tab follow a running answer without repeating it', async ({page, host, context}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  await ask(page, 'What does the cost summary say?');
  await expect(page.locator('#live')).toBeVisible();
  const second = await context.newPage();
  await Promise.all([page.reload(), second.goto(`${host.url}/apps/quoin/`)]);
  for (const tab of [page, second]) {
    await expect(tab.locator('#working')).toHaveText('The answer is complete.');
    await expect(answers(tab)).toHaveText([COSTS]);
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

test('a conversation that cannot be read says so, and does not stay locked', async ({page, host}) => {
  await page.route('**/snapshot', route => route.fulfill({status: 503, json: {}}));
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  await expect(page.getByRole('status').first()).toContainText('The conversation could not be read.');
  await expect(page.getByRole('button', {name: 'Ask'})).toBeEnabled();
});

test('a person who reads two engagements asks about each in its own session', async ({page, host}) => {
  await begin(page, host, 'lead', 'Harbor warehouse review');
  await ask(page, 'What does the cost summary say?');
  await expect(answers(page)).toHaveText([COSTS]);
  await expect(tools(page)).toHaveText(['Listing the documents of eng-harbor', 'Reading doc-harbor-costs']);
  await page.reload();
  await expect(page.locator('#talk-heading')).toHaveText('Harbor warehouse review');
  // The host fixed what this session is about, so naming another engagement opens nothing.
  await ask(page, 'And what do the notes of eng-meadow say? Read doc-meadow-notes');
  await expect(tools(page).last()).toHaveText('Reading doc-meadow-notes: not available to you');
});

test('changing the person or the session removes the old view and the draft at once', async ({page, host}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  await ask(page, 'What does the cost summary say?');
  await expect(answers(page)).toHaveText([COSTS]);
  const gone = async (): Promise<void> => {
    await expect(page.locator('#talk')).toBeHidden({timeout: 500});
    await expect(page.locator('#log li')).toHaveCount(0, {timeout: 500});
    await expect(page.locator('#question')).toHaveValue('', {timeout: 500});
    await expect(page.locator('#talk-heading')).toHaveText('', {timeout: 500});
  };
  await page.getByLabel('Your question').fill('A draft about costs');
  await page.getByRole('button', {name: 'Start another'}).click();
  await gone();
  await page.getByRole('button', {name: 'Harbor warehouse review'}).click();
  await page.getByLabel('Your question').fill('Another draft about costs');
  // The sign-in is held back: nothing of the analyst may stay on the page while it is.
  let release = (): void => {};
  const held = new Promise<void>(done => { release = done; });
  await page.route('**/local-session', async route => { await held; await route.continue(); });
  await page.getByLabel('Signed in as').selectOption('guest');
  await gone();
  release();
  await expect(page.getByText('You have no engagements.')).toBeVisible();
  await gone();
});

test('tool rows come before the text, and no text shows twice, when the history is slow', async ({page, host}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  await page.evaluate(() => {
    const early: string[] = [];
    Object.assign(window, {early});
    new MutationObserver(() => {
      const text = document.querySelector('#live')?.textContent ?? '';
      const rows = document.querySelectorAll('#log li[data-kind="tool"]').length;
      const whole = document.querySelectorAll('#log li[data-kind="assistant"]').length;
      if (text && (rows < 2 || whole)) early.push(text);
    }).observe(document.body, {childList: true, characterData: true, subtree: true});
  });
  await page.route('**/history?*', async route => {
    await new Promise(done => setTimeout(done, 400));
    await route.continue();
  });
  await ask(page, 'What does the cost summary say?');
  await expect(page.locator('#live')).toBeVisible({timeout: 15_000});
  await expect(answers(page)).toHaveText([COSTS], {timeout: 15_000});
  expect(await page.evaluate(() => (window as unknown as {early: string[]}).early)).toEqual([]);
});

test('a status read while the answer ran does not outlast the answer', async ({page, host, context}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  const second = await context.newPage();
  await ask(page, 'What does the cost summary say?');
  await expect(page.locator('#live')).toBeVisible();
  // The second page reads the session now, and is told only after the answer is complete.
  let release = (): void => {};
  const ended = new Promise<void>(done => { release = done; });
  let read = (): void => {};
  const running = new Promise<void>(done => { read = done; });
  await second.route(/\/agent\/sessions\/[^/]+(\/snapshot)?$/, async route => {
    const response = await route.fetch();
    expect(await response.text()).toContain('"status":"running"');
    read();
    await ended;
    await route.fulfill({response});
  });
  await second.goto(`${host.url}/apps/quoin/`);
  await running;
  await expect(page.locator('#working')).toHaveText('The answer is complete.');
  release();
  await expect(second.locator('#working')).toHaveText('The answer is complete.');
  await expect(answers(second)).toHaveText([COSTS]);
  await expect(second.getByRole('button', {name: 'Ask'})).toBeEnabled();
});

test("one person's slow conversation does not touch the next person's", async ({page, host}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  await ask(page, 'What does the cost summary say?');
  await expect(page.locator('#live')).toBeVisible();
  // Reload during the answer, and hold the analyst's history until the reviewer is at work.
  let release = (): void => {};
  const opened = new Promise<void>(done => { release = done; });
  let read = (): void => {};
  const loading = new Promise<void>(done => { read = done; });
  let first = true;
  await page.route('**/history?*', async route => {
    if (!first) return await route.continue();
    first = false;
    const response = await route.fetch();
    read();
    await opened;
    await route.fulfill({response});
  });
  await page.reload();
  await loading;
  await page.getByLabel('Signed in as').selectOption('reviewer');
  await page.getByRole('button', {name: 'Harbor warehouse review'}).click();
  await expect(page.getByRole('button', {name: 'Ask'})).toBeEnabled();
  const late = page.waitForResponse(/\/history\?/);
  release();
  await (await late).finished();
  await page.evaluate(() => new Promise(done => setTimeout(done, 200)));
  await expect(page.locator('#working')).toHaveText('');
  await expect(page.locator('#log li')).toHaveCount(0);
  await ask(page, 'What does the review plan say?');
  await expect(answers(page)).toHaveText(['The review covers three warehouses and ends in week twelve [doc-harbor-plan].']);
  await expect(page.locator('#working')).toHaveText('The answer is complete.');
});

test('an answer whose host was killed can be continued', async ({page, host}) => {
  await begin(page, host, 'analyst', 'Harbor warehouse review');
  await ask(page, 'What does the cost summary say?');
  await expect(page.locator('#live')).toBeVisible();
  await host.end('SIGKILL');
  await host.serve();
  await signIn(page, host, 'analyst');
  await page.getByRole('button', {name: 'Continue the interrupted answer'}).click({timeout: 30_000});
  await expect(answers(page)).toHaveText([COSTS]);
  await expect(page.locator('#working')).toHaveText('The answer is complete.');
  await expect(page.getByRole('button', {name: 'Continue the interrupted answer'})).toBeHidden();
});
