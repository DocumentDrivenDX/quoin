// Topic watch on the page: start, confirm what was drafted, and see what scheduled runs found.
import type {Page} from '@playwright/test';
import {accessible, answers, ask, expect, signIn, test, tools} from './fixtures';
import type {Host} from './host';

const FEED = 'https://shelf-trade.example/news.xml';
const GONE = 'https://nowhere.example/feed';
const state = (page: Page) => page.locator('#watch-state');
const button = (page: Page, name: string) => page.getByRole('button', {name, exact: true});

async function start(page: Page, host: Host, person: string, terms = ''): Promise<void> {
  await signIn(page, host, person);
  await button(page, 'Watch a topic').click();
  await expect(page.getByLabel('Your question')).toBeHidden(); // nothing is asked before the terms are set
  await page.getByLabel('Terms to keep inside, one on each line').fill(terms);
  await button(page, 'Start the watch').click();
  await expect(state(page)).toHaveText('Tell the assistant what to watch for and where.');
}

async function draft(page: Page, text: string): Promise<void> {
  await ask(page, text);
  await expect(state(page)).toHaveText('Draft. It does not run until you confirm it.');
  await expect(button(page, 'Confirm this watch')).toBeEnabled();
}

test('a confirmed watch runs on its schedule and shows what it found', async ({page, host}) => {
  test.setTimeout(120_000);
  await start(page, host, 'analyst', 'Northgate');
  await accessible(page);
  await draft(page, `Watch for warehouse: ${FEED}, ${GONE}`);
  await expect(tools(page)).toHaveText(['Looking at what the sources hold now', 'Saving a draft of the watch']);
  await expect(page.locator('#watch-content dd')).toHaveText(['warehouse', FEED, GONE, 'Analyst', 'daily']);
  await expect(page.locator('#watch-kept-inside')).toHaveText('Kept out of addresses: Northgate');
  await button(page, 'Confirm this watch').click();
  await expect(state(page)).toHaveText('Confirmed. It runs daily.');
  await expect(page.locator('#no-runs')).toBeVisible();
  await accessible(page);

  await page.goto('about:blank'); // the server waits for an open page
  await host.end('SIGINT');
  const output = host.scheduled('daily');
  expect(output).toContain("{'succeeded': 1}");
  expect(output).toContain('New for your watch: Example Industries opens a third warehouse');
  await host.serve();
  await signIn(page, host, 'analyst');
  await expect(page.locator('#findings li')).toHaveCount(1);
  await expect(page.locator('#findings')).toContainText('Example Industries opens a third warehouse');
  await expect(page.locator('#coverage ul li')).toHaveText([`${FEED}: 1 found`, `${GONE}: could not be read`]);
  await expect(page.locator('#alerts')).toHaveText('Alerts: 1 sent.');
  await accessible(page);
  await ask(page, 'What is new?');
  await expect(answers(page).last()).toContainText('[fin-');
});

test('the owner sees alerts that may be lost', async ({page, host}) => {
  await start(page, host, 'lead');
  await draft(page, `Watch for paint: ${FEED}`);
  await expect(page.locator('#lost-alerts')).toBeHidden();
  await page.route('**/operations/watch_coverage', async route => {
    const response = await route.fetch();
    const answer = await response.json();
    answer.result.alerts = {waiting: 0, sent: 3, refused: 0, unsure: 2};
    await route.fulfill({response, json: answer});
  });
  await page.reload();
  await expect(page.locator('#alerts')).toHaveText('Alerts: 3 sent.');
  await expect(page.locator('#lost-alerts')).toHaveText('2 alerts may not have arrived, and will not be sent again. What was found is in the list above.');
  await accessible(page);
});

test('a watch is found again, paused and resumed', async ({page, host}) => {
  await start(page, host, 'reviewer');
  await draft(page, `Watch for paint: ${FEED}`);
  await button(page, 'Confirm this watch').click();
  await button(page, 'Pause').click();
  await expect(state(page)).toHaveText('Paused.');
  await button(page, 'Start another').click();
  await button(page, 'paint (paused)').click();
  await expect(state(page)).toHaveText('Paused.');
  await button(page, 'Resume').click();
  await expect(state(page)).toHaveText('Confirmed. It runs daily.');
});

test('a draft changed in another tab is shown again and not confirmed', async ({page, host, context}) => {
  await start(page, host, 'lead');
  await draft(page, `Watch for paint: ${FEED}`);
  await page.route('**/api/agent/events*', route => route.abort()); // this tab hears nothing more
  await page.reload();
  await expect(page.locator('#watch-content dd').first()).toHaveText('paint');
  const other = await context.newPage();
  await other.goto(page.url());
  await draft(other, `Watch for depot: ${FEED}`);
  await expect(other.locator('#watch-content dd').first()).toHaveText('depot');
  await button(page, 'Confirm this watch').click();
  await expect(page.locator('#notice')).toHaveText('The watch changed after you read it. This is how it is now.');
  await expect(page.locator('#watch-content dd').first()).toHaveText('depot');
  await expect(state(page)).toHaveText('Draft. It does not run until you confirm it.');
  await expect(button(page, 'Confirm this watch')).toBeEnabled();
});

test('changing the person removes the watch', async ({page, host}) => {
  await start(page, host, 'lead', 'Northgate');
  await draft(page, `Watch for paint: ${FEED}`);
  await page.getByLabel('Signed in as').selectOption('guest');
  await expect(button(page, 'Watch a topic')).toBeVisible();
  await expect(page.locator('#watches li')).toHaveCount(0);
  const left = await page.locator('main').textContent();
  for (const text of ['Northgate', FEED]) expect(left).not.toContain(text);
});
