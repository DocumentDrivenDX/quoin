// What the page's tests share: one served host for each worker, and the steps a person takes.
import AxeBuilder from '@axe-core/playwright';
import {expect, test as base, type Page} from '@playwright/test';
import {Host} from './host';

export {expect};
export const test = base.extend<object, {host: Host}>({
  host: [async ({}, use) => {
    const host = await Host.create();
    try { await use(host); } finally { await host.stop(); }
  }, {scope: 'worker', timeout: 120_000}],
});

export const answers = (page: Page) => page.locator('#log li[data-kind="assistant"]');
export const tools = (page: Page) => page.locator('#log li[data-kind="tool"]');

export async function signIn(page: Page, host: Host, person: string): Promise<void> {
  await page.goto(`${host.url}/apps/quoin/`);
  await page.getByLabel('Signed in as').selectOption(person);
}

export async function ask(page: Page, text: string): Promise<void> {
  await page.getByLabel('Your question').fill(text);
  await page.getByRole('button', {name: 'Ask'}).click();
}

export async function accessible(page: Page): Promise<void> {
  const found = await new AxeBuilder({page}).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect(found.violations).toEqual([]);
}
