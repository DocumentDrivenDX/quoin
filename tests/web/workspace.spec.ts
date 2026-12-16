// The page as a workspace deployment serves it: the workspace says who is signed in, the page offers
// only what the release has, and a proxy cuts the event stream.
import {spawnSync} from 'node:child_process';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {createServer, request, type ServerResponse} from 'node:http';
import type {AddressInfo} from 'node:net';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {accessible, answers, ask, expect, signIn, test, tools} from './fixtures';

const COSTS = 'Storage costs rose by nine percent, mostly from overtime [doc-harbor-costs].';

/** A proxy in front of the host, as Databricks Apps has one. `cut` ends the open event streams. */
async function proxied(target: string): Promise<{url: string; cut: () => number; asked: (string | undefined)[]; close: () => void}> {
  const {port, host} = new URL(target);
  const streams = new Set<ServerResponse>();
  const asked: (string | undefined)[] = []; // where each stream was asked to go on from
  const server = createServer((incoming, outgoing) => {
    const headers = {...incoming.headers, host, ...(incoming.headers.origin ? {origin: target} : {})};
    const onward = request({host: '127.0.0.1', port, path: incoming.url, method: incoming.method, headers}, answer => {
      outgoing.writeHead(answer.statusCode ?? 502, answer.headers);
      answer.pipe(outgoing);
    });
    if (incoming.url?.includes('/agent/events')) {
      streams.add(outgoing);
      asked.push(incoming.headers['last-event-id'] as string | undefined);
      outgoing.once('close', () => { streams.delete(outgoing); onward.destroy(); });
    }
    onward.on('error', () => outgoing.destroy());
    incoming.pipe(onward);
  });
  await new Promise<void>(done => server.listen(0, '127.0.0.1', done));
  const cut = (): number => {
    const open = [...streams];
    for (const stream of open) stream.destroy();
    return open.length;
  };
  return {url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, cut, asked, close: () => { server.closeAllConnections(); server.close(); }};
}

test('a release with one workflow offers that one, and the workspace says who is here', async ({page, host}) => {
  const folder = mkdtempSync(join(tmpdir(), 'quoin-release-'));
  try {
    const made = spawnSync('.venv/bin/python', ['-m', 'novirhyza_quoin.release', join(folder, 'out'), '--people', 'deploy/people.example.json', '--page', 'web/dist'], {encoding: 'utf8'});
    expect(made.stderr).toBe('');
    const body = readFileSync(join(folder, 'out/page/index.html'), 'utf8');
    await signIn(page, host, 'analyst'); // the local host stands in for the workspace's sign-in
    await expect(page.locator('#engagements button')).toHaveCount(1);
    const called: string[] = [];
    const named: string[] = [];
    page.on('request', sent => {
      called.push(new URL(sent.url()).pathname);
      if (sent.headers()['x-batten-actor']) named.push(sent.url());
    });
    await page.route('**/apps/quoin/', route => route.fulfill({contentType: 'text/html', body, headers: {'content-security-policy': "default-src 'self'"}})); // as databricks.py sends it
    await page.goto(`${host.url}/apps/quoin/`);
    await expect(page.locator('#engagements button')).toHaveText(['Harbor warehouse review']);
    await expect(page.getByText(/^Signed in as ./)).toBeVisible();
    await expect(page.getByLabel('Signed in as')).toBeHidden();
    await expect(page.getByRole('button', {name: 'Research a company'})).toBeHidden();
    await expect(page.getByRole('button', {name: 'Watch a topic'})).toBeHidden();
    expect(called.filter(path => path.includes('watch'))).toEqual([]);
    await accessible(page);
    await page.getByRole('button', {name: 'Harbor warehouse review'}).click();
    await ask(page, 'What does the cost summary say?');
    await expect(answers(page)).toHaveText([COSTS]);
    expect(named).toEqual([]); // batten's Databricks host would refuse the id this page knows
  } finally { rmSync(folder, {recursive: true, force: true}); }
});

test('an answer goes on when the proxy cuts its event stream', async ({page, host}) => {
  const proxy = await proxied(host.url);
  try {
    await page.goto(`${proxy.url}/apps/quoin/`);
    await page.getByLabel('Signed in as').selectOption('analyst');
    await page.getByRole('button', {name: 'Harbor warehouse review'}).click();
    await ask(page, 'What does the cost summary say?');
    await expect(tools(page)).not.toHaveCount(0);
    expect(proxy.cut()).toBe(1);
    await expect(answers(page)).toHaveText([COSTS], {timeout: 30_000});
    await expect(page.locator('#working')).toHaveText('The answer is complete.');
    await expect(page.locator('#notice')).toBeHidden();
    expect(proxy.asked).toHaveLength(2);
    expect(Number(proxy.asked[1])).toBeGreaterThan(0);
  } finally { proxy.close(); }
});
