// The watch panel: start a watch, confirm what the assistant drafted, see what it found.
// The assistant cannot confirm or resume a watch; only this panel asks for it, as the person
// signed in.
import {changing, element, entry, lines, outside, type Page, type Panel} from './panel';

type Watch = {
  id: string; topics: string[]; sources: string[]; recipients: string[]; cadence: string;
  withheld_terms: string[]; status: 'draft' | 'running' | 'paused'; revision: string;
};
type Finding = {id: string; title: string; source: string; evidence: string; found_at: string};
type Covered = {source: string; result: string; code?: string; found?: number; unscreened?: number};
type Run = {from: string; to: string; skipped: string; sources: Covered[]};
type Coverage = {runs: Run[]; alerts: Record<string, number>};
export type Mine = {id: string; session_id: string; topics: string[]; status: string};

const STATES = {draft: 'Draft. It does not run until you confirm it.', running: 'Confirmed. It runs', paused: 'Paused.'};

const panel = element('#watch');
const begin = element<HTMLFormElement>('#begin-watch');
const terms = element<HTMLTextAreaElement>('#watch-withheld');
const shown = element('#watch-shown');
const content = element('#watch-content');
const ask = element('#ask');
const actions = {confirm: element('#confirm-watch'), pause: element('#pause-watch'), resume: element('#resume-watch')};
const buttons = [...panel.querySelectorAll('button')];

export class Watching implements Panel {
  private watch: Watch | null = null;
  private session = '';
  private asked = 0; // only the newest reading of the records is shown

  constructor(private readonly page: Page) {
    begin.addEventListener('submit', event => {
      event.preventDefault();
      this.change(() => page.operation('start_watch', {session_id: this.session, withheld_terms: lines(terms.value)}, true));
    });
    actions.confirm.addEventListener('click', () => this.change(watch => page.operation('confirm_watch', {watch_id: watch.id, revision: watch.revision}, true)));
    actions.pause.addEventListener('click', () => this.change(watch => page.operation('pause_watch', {watch_id: watch.id}, true)));
    actions.resume.addEventListener('click', () => this.change(watch => page.operation('resume_watch', {watch_id: watch.id}, true)));
  }

  about(): {id: string; title: string} | null {
    return this.watch && {id: this.watch.id, title: 'this watch'};
  }

  clear(): void {
    this.asked += 1;
    this.watch = null;
    panel.hidden = begin.hidden = shown.hidden = true;
    ask.hidden = false;
    terms.value = '';
    for (const part of ['#watch-state', '#watch-kept-inside', '#watch-content', '#findings', '#coverage', '#alerts', '#lost-alerts']) element(part).replaceChildren();
  }

  busy(running: boolean): void {
    for (const button of buttons) button.disabled = running;
  }

  async refresh(session: string): Promise<void> {
    const [view, mine] = [this.page.current(), ++this.asked];
    const watch = (await this.page.operation('session_watch', {session_id: session}))['watch'] as Watch | null;
    const found = watch ? (await this.page.operation('list_findings', {watch_id: watch.id}))['findings'] as Finding[] : [];
    const coverage = watch ? await this.page.operation('watch_coverage', {watch_id: watch.id}) as Coverage : null;
    if (view !== this.page.current() || mine !== this.asked) return;
    this.session = session;
    this.watch = watch;
    panel.hidden = false;
    begin.hidden = !!watch;
    ask.hidden = !watch; // the terms to keep inside come before any request
    shown.hidden = !watch;
    if (watch) this.show(watch);
    element('#findings').replaceChildren(...found.map(item => entry(
      outside(item.source, item.title), ` (${day(item.found_at)}) `, quoted(item.evidence),
    )));
    element('#no-findings').hidden = found.length > 0;
    element('#coverage').replaceChildren(...(coverage?.runs ?? []).map(run => entry(ran(run), sources(run))));
    element('#no-runs').hidden = !!coverage?.runs.length;
    element('#alerts').textContent = coverage ? told(coverage.alerts) : '';
    const lost = coverage?.alerts['unsure'] ?? 0;
    element('#lost-alerts').textContent = `${lost} ${lost === 1 ? 'alert' : 'alerts'} may not have arrived, and will not be sent again. What was found is in the list above.`;
    element('#lost-alerts').hidden = lost === 0;
  }

  private show(watch: Watch): void {
    const drafted = watch.revision !== '';
    element('#watch-state').textContent = !drafted
      ? 'Tell the assistant what to watch for and where.'
      : STATES[watch.status] + (watch.status === 'running' ? ` ${watch.cadence}.` : '');
    element('#watch-kept-inside').textContent = watch.withheld_terms.length
      ? `Kept out of addresses: ${watch.withheld_terms.join(', ')}`
      : 'No terms are kept out of addresses.';
    content.hidden = !drafted;
    content.replaceChildren(
      ...row('Looks for', watch.topics), ...row('Reads', watch.sources),
      ...row('Tells', watch.recipients.map(named)), ...row('Runs', [watch.cadence]),
    );
    actions.confirm.hidden = !drafted || watch.status !== 'draft';
    actions.pause.hidden = watch.status !== 'running';
    actions.resume.hidden = watch.status !== 'paused';
  }

  // Make the change, then show the records again, also when it was refused: they may have moved on.
  private change(make: (watch: Watch) => Promise<unknown>): void {
    const [view, session] = [this.page.current(), this.session];
    void this.page.attempt(() => changing(this.page, this, async () => {
      try {
        await make(this.watch as Watch);
      } finally {
        if (view === this.page.current()) await this.refresh(session);
      }
      if (view === this.page.current()) this.busy(false);
    }));
  }
}

function row(term: string, values: string[]): HTMLElement[] {
  const name = document.createElement('dt');
  name.textContent = term;
  return [name, ...values.map(value => {
    const item = document.createElement('dd');
    item.textContent = value;
    return item;
  })];
}

// A person's name as the page's own list of people has it.
const named = (id: string): string =>
  document.querySelector(`#person option[value="${CSS.escape(id)}"]`)?.textContent ?? id;

const day = (moment: string): string => new Date(moment).toLocaleString('en-GB', {dateStyle: 'medium', timeStyle: 'short'});

function quoted(text: string): HTMLQuoteElement {
  const quote = document.createElement('q');
  quote.textContent = text;
  return quote;
}

function ran(run: Run): string {
  if (run.skipped) return `${day(run.to)}: did nothing, because the watch or its owner was not active.`;
  return run.from ? `${day(run.to)}, for the time since ${day(run.from)}:` : `${day(run.to)}, the first run:`;
}

function sources(run: Run): HTMLUListElement {
  const list = document.createElement('ul');
  if (!run.skipped) list.append(...run.sources.map(source => entry(`${source.source}: ${covered(source)}`)));
  return list;
}

function covered(source: Covered): string {
  if (source.result === 'not_attempted') return 'not read in this run';
  if (source.result === 'failed') return 'could not be read';
  const parts = [source.found ? `${source.found} found` : 'nothing new found'];
  if (source.unscreened) parts.push(`${source.unscreened} not judged yet`);
  if (source.code === 'more_items_than_read') parts.push('it shows more than was read');
  return parts.join(', ');
}

function told(alerts: Record<string, number>): string {
  const texts: Record<string, string> = {
    sent: 'sent', waiting: 'waiting for the next run', refused: 'refused',
  };
  const parts = Object.entries(texts).filter(([state]) => alerts[state]).map(([state, text]) => `${alerts[state]} ${text}`);
  return parts.length ? `Alerts: ${parts.join(', ')}.` : 'No alert was sent.';
}
