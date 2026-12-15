// The research panel: confirm the company, see its sources, read the brief.
// The assistant cannot confirm a company; only this form asks for it, as the person signed in.

type Subject = {id: string; name: string; website: string; kind: string; confirmed: boolean; withheld_terms: string[]};
type Source = {id: string; track: string; url: string; title: string; archived_on: string};
type Progress = {subject: Subject | null; sources: Source[]; draft: string | null};

export type Page = {
  operation: (name: string, inputs: Record<string, unknown>, change?: boolean) => Promise<Record<string, unknown>>;
  current: () => number; // changes when the page moves to another person or session
  attempt: (work: () => Promise<void>) => Promise<void>;
  tell: (text: string) => Promise<void>; // send the assistant a message
};

const VERSIONS = ['internal', 'shareable'] as const;

function element<T extends HTMLElement>(selector: string): T {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`missing ${selector}`);
  return found;
}

const panel = element('#research');
const form = element<HTMLFormElement>('#confirm');
const terms = element<HTMLTextAreaElement>('#withheld');
const confirmed = element('#confirmed');
const brief = element('#brief');
const buttons = [...panel.querySelectorAll('button')];

export class Research {
  subject: Subject | null = null; // the confirmed one
  private proposed: string | null = null; // the one the form is about
  private session = '';
  private asked = 0; // only the newest reading of the records is shown

  constructor(private readonly page: Page) {
    form.addEventListener('submit', event => {
      event.preventDefault();
      void page.attempt(() => this.changing(() => this.confirm()));
    });
    element('#reopen').addEventListener('click', () => void page.attempt(() => this.changing(() => this.reopen())));
    for (const version of VERSIONS) {
      element(`#${version}`).addEventListener('click', () => void page.attempt(() => this.open(version)));
    }
  }

  clear(): void {
    this.asked += 1;
    this.subject = null;
    this.proposed = null;
    panel.hidden = form.hidden = confirmed.hidden = true;
    terms.value = '';
    for (const part of ['#proposed', '#subject', '#kept-inside', '#sources']) element(part).replaceChildren();
    this.close();
  }

  // Nothing here may change while the assistant works.
  busy(running: boolean): void {
    for (const button of buttons) button.disabled = running;
  }

  // Read the records again. `proposed` is the last company the assistant proposed.
  async refresh(session: string, proposed: string | null): Promise<void> {
    const [view, mine] = [this.page.current(), ++this.asked];
    const progress = await this.page.operation('research_progress', {session_id: session}) as Progress;
    const waiting = !progress.subject && proposed
      ? await this.page.operation('read_subject', {subject_id: proposed}) as Subject
      : null;
    if (view !== this.page.current() || mine !== this.asked) return;
    this.session = session;
    this.subject = progress.subject;
    if (this.subject) this.show(this.subject, progress);
    else this.ask(waiting);
    panel.hidden = !this.subject && !waiting;
  }

  private ask(waiting: Subject | null): void {
    confirmed.hidden = true;
    this.close();
    form.hidden = !waiting;
    if (!waiting || waiting.id === this.proposed) return; // what the person is typing stays
    this.proposed = waiting.id;
    element('#proposed').textContent = describe(waiting);
    terms.value = waiting.withheld_terms.join('\n');
  }

  private show(subject: Subject, progress: Progress): void {
    form.hidden = true;
    this.proposed = null;
    confirmed.hidden = false;
    element('#subject').textContent = describe(subject);
    element('#kept-inside').textContent = subject.withheld_terms.length
      ? `Kept out of searches: ${subject.withheld_terms.join(', ')}`
      : 'No terms are kept out of searches.';
    element('#sources').replaceChildren(...progress.sources.map(source => {
      const link = document.createElement('a');
      link.href = source.url;
      link.target = '_blank';
      link.rel = 'noopener noreferrer';
      link.textContent = source.title;
      const item = document.createElement('li');
      item.append(link, ` (${source.track.replace('_', ' ')}, archived ${source.archived_on})`);
      return item;
    }));
    element('#versions').hidden = !progress.draft;
    this.close(); // a newer draft may have replaced the one shown
  }

  private close(): void {
    brief.hidden = true;
    element('#brief-text').textContent = '';
    const link = element<HTMLAnchorElement>('#download');
    if (link.href) URL.revokeObjectURL(link.href);
    link.removeAttribute('href');
  }

  // One change at a time. A failed one leaves the buttons usable.
  private async changing(change: () => Promise<void>): Promise<void> {
    const view = this.page.current();
    this.busy(true);
    try {
      await change();
    } catch (error) {
      if (view === this.page.current()) this.busy(false);
      throw error;
    }
  }

  private async confirm(): Promise<void> {
    const [view, session, subject] = [this.page.current(), this.session, this.proposed];
    if (!subject) return;
    const withheld = terms.value.split('\n').map(term => term.trim()).filter(Boolean);
    await this.page.operation('confirm_subject', {session_id: session, subject_id: subject, withheld_terms: withheld}, true);
    if (view !== this.page.current()) return;
    await this.refresh(session, subject);
    if (view === this.page.current()) await this.page.tell('Start the research.'); // busy until it ends
  }

  private async reopen(): Promise<void> {
    const [view, session, subject] = [this.page.current(), this.session, this.subject];
    if (!subject) return;
    await this.page.operation('reopen_subject', {subject_id: subject.id}, true);
    if (view !== this.page.current()) return;
    await this.refresh(session, subject.id);
    if (view === this.page.current()) this.busy(false);
  }

  private async open(version: typeof VERSIONS[number]): Promise<void> {
    const [view, mine, subject] = [this.page.current(), this.asked, this.subject];
    if (!subject) return;
    const found = await this.page.operation('render_brief', {subject_id: subject.id, version});
    if (view !== this.page.current() || mine !== this.asked) return;
    this.close();
    const text = String(found['markdown']);
    element('#brief-title').textContent = version === 'internal' ? 'Internal brief' : 'Shareable brief';
    element('#brief-text').textContent = text;
    const link = element<HTMLAnchorElement>('#download');
    link.href = URL.createObjectURL(new Blob([text], {type: 'text/markdown'}));
    link.download = `${version}-brief.md`;
    brief.hidden = false;
  }
}

function describe(subject: Subject): string {
  return `${subject.name}, ${subject.website} (${subject.kind})`;
}
