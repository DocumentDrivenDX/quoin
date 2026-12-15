import {spawn, spawnSync, type ChildProcess} from 'node:child_process';
import {existsSync, mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {createServer} from 'node:net';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

const PYTHON = '.venv/bin/python';
const MODULE = ['-m', 'novirhyza_quoin'];

async function freePort(): Promise<number> {
  const probe = createServer();
  await new Promise<void>(done => probe.listen(0, '127.0.0.1', done));
  const address = probe.address();
  await new Promise(done => probe.close(done));
  if (!address || typeof address === 'string') throw new Error('no free port');
  return address.port;
}

/** A fresh installation, served as a person would serve it, with a slower demo model. */
export class Host {
  private child: ChildProcess | null = null;
  private constructor(private readonly port: number, private readonly root: string) {}

  get url(): string { return `http://127.0.0.1:${this.port}`; }
  private get data(): string { return join(this.root, 'data'); }

  static async create(): Promise<Host> {
    const host = new Host(await freePort(), mkdtempSync(join(tmpdir(), 'quoin-web-')));
    const init = spawnSync(PYTHON, [...MODULE, 'init', '--data', host.data], {encoding: 'utf8'});
    if (init.status !== 0) throw new Error(init.stderr);
    await host.serve();
    return host;
  }

  async serve(): Promise<void> {
    const child = spawn(PYTHON, [...MODULE, 'serve', '--data', this.data, '--port', String(this.port), '--pause', '0.15']);
    this.child = child;
    let output = '';
    await new Promise<void>((ready, failed) => {
      const read = (chunk: Buffer): void => {
        output += chunk.toString();
        if (output.includes('"ready": true')) ready();
      };
      child.stdout.on('data', read);
      child.stderr.on('data', read);
      child.once('exit', () => failed(new Error(output)));
    });
  }

  // One firing of a schedule, by the command a platform's scheduler would call. The server is stopped.
  scheduled(cadence: string): string {
    const run = spawnSync(PYTHON, [...MODULE, cadence, '--data', this.data], {encoding: 'utf8'});
    if (run.status !== 0) throw new Error(run.stderr);
    return run.stdout;
  }

  recorded(): string {
    return ['audit.jsonl', 'spans.jsonl'].map(name => readFileSync(join(this.data, name), 'utf8')).join('');
  }

  async end(signal: 'SIGINT' | 'SIGKILL'): Promise<void> {
    const child = this.child;
    if (!child) return;
    const gone = new Promise(done => child.once('exit', done));
    child.kill(signal);
    await gone;
    this.child = null;
  }

  async stop(): Promise<void> {
    await this.end('SIGINT');
    // A killed process leaves its PostgreSQL server running.
    const server = join(this.data, 'pgdata/postmaster.pid');
    if (existsSync(server)) process.kill(Number(readFileSync(server, 'utf8').split('\n')[0]), 'SIGINT');
    while (existsSync(server)) await new Promise(done => setTimeout(done, 100));
    rmSync(this.root, {recursive: true, force: true});
  }
}
