// Quoin's page: ask about an engagement's documents, research a company or watch a topic.
// It decides no access. The host answers every request as the person signed in.

import {element, entry, type Panel} from './panel';
import {Research} from './research';
import {Watching, type Mine} from './watch';

type Actor = {id: string; name: string};
type Engagement = {id: string; title: string};
type Outcome = {status: string; result?: Record<string, unknown>};
type Call = {id: string; name: string; arguments: Record<string, unknown>};
type Message = {role: string; content: string; tool_calls: Call[]; tool_call_id: string | null; is_error: boolean};
type History = {items: {entry_index: number | string; value: {record?: {message?: Message | null} | null}}[]; next_start: number | string | null};
type Summary = {status: string; active_turn_id: string | null};
type Snapshot = {view: {summary: Summary}; seq: number | string};
type Delta = {turn_id: string; attempt_id: string; offset: number | string; text: string};
type Entry = {kind: string; index: number | string};

const API = new URL('../api/', import.meta.url).href;
const AGENT = 'engagement-qa';
// Workflows that work on something of their own in place of an engagement.
const RESEARCH: Engagement = {id: 'company-research', title: 'Company research'};
const WATCH: Engagement = {id: 'topic-watch', title: 'Topic watch'};
// What this deployment has, and who says who is here: written into the page by `release.py`.
const {signIn = 'local', workflows = ''} = document.documentElement.dataset;
const offered = new Set(workflows.split(' '));
const ENDINGS: Record<string, string> = {
  step_limit: 'The assistant stopped: it took too many steps. Ask a narrower question.',
  cancelled: 'The answer was stopped.',
};

// What to say when the host refuses one of these.
const REFUSALS: Record<string, string> = {
  confirm_subject: 'That cannot be confirmed. Check the terms: none may be part of the company’s own name or website.',
  start_watch: 'The watch could not be started. Check the terms.',
  confirm_watch: 'The watch changed after you read it. This is how it is now.',
  render_brief: 'The brief cannot be shown. A quotation in the newest draft may not be in its source.',
};

const person = element<HTMLSelectElement>('#person');
const notice = element('#notice');
const choose = element('#choose');
const talk = element('#talk');
const log = element('#log');
const live = element('#live');
const working = element('#working');
const resume = element<HTMLButtonElement>('#resume');
const question = element<HTMLTextAreaElement>('#question');
const send = element<HTMLButtonElement>('#send');

let actor: Actor | null = null;
let session: string | null = null;
let engagement: Engagement | null = null;
let events: EventSource | null = null;
let turn: string | null = null; // the running turn, until its ending is shown
let applied = 0; // the position in the event stream of the status now shown
let drawn = -1; // the last history entry on the page
let answered: string | null = null; // the turn whose whole answer is on the page
let view = 0; // raised when the view is cleared, so work begun before that shows nothing
let queue = Promise.resolve(); // events are applied one at a time, in order
// The text of each model attempt while it streams, until the history holds the message.
const replies = new Map<string, string>();
let proposed: string | null = null; // the last company the assistant proposed here
const page = {operation, current: () => view, attempt, tell};
const panels = new Map<Engagement, Panel>([[RESEARCH, new Research(page)], [WATCH, new Watching(page)]]);
const panel = (): Panel | undefined => engagement ? panels.get(engagement) : undefined;

const remembered = (): string => `quoin.session.${actor?.id ?? ''}`;

function say(text: string): void {
  notice.textContent = text;
  notice.hidden = text === '';
}

async function request(method: string, path: string, body?: unknown): Promise<Response> {
  const response = await fetch(API + path, {
    method,
    cache: 'no-store',
    // The local host refuses the call when another tab has signed in as someone else. A workspace has
    // one person in a browser, and its host knows that person by another name than this id.
    headers: {'content-type': 'application/json', ...(actor && signIn === 'local' ? {'x-batten-actor': actor.id} : {})},
    ...(body === undefined ? {} : {body: JSON.stringify(body)}),
  });
  // An operation's own refusal may have this status too. It says which record is in the way.
  if (response.status === 409 && !(await refused(response.clone()))) throw new Error('Someone else is now signed in here, or an answer is still running. Reload the page.');
  return response;
}

async function refused(response: Response): Promise<boolean> {
  const body: {status?: string} | null = await response.json().catch(() => null);
  return body?.status === 'precondition_failed';
}

async function operation(name: string, inputs: Record<string, unknown>, change = false): Promise<Record<string, unknown>> {
  const key = change ? {key: crypto.randomUUID().replaceAll('-', '')} : {};
  const response = await request('POST', `operations/${name}`, {inputs, phase: 'invoke', ...key});
  const outcome: Outcome = await response.json();
  if (outcome.status !== 'succeeded') throw new Error(REFUSALS[name] ?? 'That is not available to you.');
  return outcome.result ?? {};
}

function row(kind: string, text: string): HTMLLIElement {
  const item = document.createElement('li');
  item.dataset.kind = kind;
  item.textContent = text;
  return item;
}

// One line for a tool call: what was asked for and whether it was refused, never its content.
function toolRow(call: Call, result: Message | undefined): HTMLLIElement {
  const subject = String(call.arguments['document_id'] ?? call.arguments['engagement_id'] ?? '');
  const given = (name: string): string => String(call.arguments[name] ?? '');
  const doing = {
    propose_subject: `Proposing ${given('name')}`,
    web_search: `Searching the web for “${given('query')}”`,
    public_filings: `Searching public filings for “${given('query')}”`,
    site_map: `Listing the pages of ${given('website')}`,
    fetch_page: `Reading ${given('url')}`,
    read_source: 'Reading an archived source',
    save_brief_draft: 'Saving a draft of the brief',
    verify_citations: 'Checking every quotation against its source',
    preview_sources: 'Looking at what the sources hold now',
    draft_watch: 'Saving a draft of the watch',
    list_findings: 'Listing what the watch found',
    read_finding: 'Reading a finding',
    pause_watch: 'Pausing the watch',
    render_brief: `Preparing the ${given('version')} brief`,
    list_engagements: 'Listing your engagements', list_documents: `Listing the documents of ${subject}`, search_documents: `Searching ${subject} for “${String(call.arguments['text'] ?? '')}”`, read_document: `Reading ${subject}`,
  }[call.name] ?? call.name;
  if (!result) return row('tool', `${doing}…`);
  const refused = result.is_error || !result.content.startsWith('{');
  const item = row('tool', refused ? `${doing}: ${refusal(result.content)}` : doing);
  item.dataset.refused = String(refused);
  return item;
}

function refusal(content: string): string {
  if (content.includes('withheld_term')) return 'not sent, because it has a term you keep inside';
  if (content.includes('page_not_readable')) return 'could not be read';
  if (content.includes('citations_not_verified')) return 'a quotation is not in its source';
  return 'not available to you';
}

// The subject id in the result of the last proposal the host accepted.
function lastProposed(messages: Message[], results: Map<string | null, Message>): string | null {
  for (const call of messages.flatMap(m => m.tool_calls).reverse()) {
    const content = call.name === 'propose_subject' ? results.get(call.id)?.content : undefined;
    if (content?.startsWith('{')) return String(JSON.parse(content).subject_id);
  }
  return null;
}

async function history(id: string): Promise<{messages: Message[]; last: number}> {
  const messages: Message[] = [];
  let last = -1;
  let start: number | null = 0;
  while (start !== null) {
    const response = await request('GET', `agent/sessions/${id}/history?start=${start}&limit=100`);
    if (!response.ok) throw new Error('The conversation could not be read.');
    const page: History = await response.json();
    for (const item of page.items) {
      last = Number(item.entry_index);
      if (item.value.record?.message) messages.push(item.value.record.message);
    }
    start = page.next_start === null ? null : Number(page.next_start);
  }
  return {messages, last};
}

async function draw(): Promise<void> {
  const mine = view;
  if (!session) return;
  const ended = [...replies.keys()]; // their text is in the history read below
  const {messages, last} = await history(session);
  if (mine !== view) return;
  drawn = last;
  const results = new Map(messages.filter(m => m.role === 'tool').map(m => [m.tool_call_id, m]));
  proposed = lastProposed(messages, results);
  const rows: HTMLLIElement[] = [];
  for (const message of messages) {
    if (message.role === 'tool') continue;
    if (message.content) rows.push(row(message.role, message.content));
    for (const call of message.tool_calls) rows.push(toolRow(call, results.get(call.id)));
  }
  log.replaceChildren(...rows);
  const final = messages.at(-1);
  if (final?.role === 'assistant') {
    for (const attempt of ended) replies.delete(attempt);
    if (!final.tool_calls.length) answered = turn;
  }
  stream();
}

function stream(): void {
  live.textContent = [...replies.values()].at(-1) ?? '';
  live.hidden = !live.textContent;
}

function extend(delta: Delta): void {
  if (delta.turn_id === answered) return;
  // Offsets count code points, as Python does; a string's own slice counts UTF-16 units.
  const before = Array.from(replies.get(delta.attempt_id) ?? '').slice(0, Number(delta.offset));
  replies.set(delta.attempt_id, before.join('') + delta.text);
  stream();
}

// `seq` is where in the event stream the summary was true. An older one never replaces a newer.
async function status(summary: Summary, seq: number): Promise<void> {
  if (seq < applied) return;
  applied = seq;
  const mine = view;
  const running = summary.status === 'running';
  send.disabled = true; // until the records below say what a message is about
  panel()?.busy(running);
  resume.hidden = summary.status !== 'interrupted';
  if (running) {
    turn = summary.active_turn_id ?? turn;
    if (working.textContent !== 'Working…') working.textContent = 'Working…';
    return;
  }
  const ended = turn;
  turn = null;
  await draw();
  if (mine !== view) return;
  replies.clear();
  stream();
  if (session) await panel()?.refresh(session, proposed);
  if (mine !== view) return;
  send.disabled = false;
  working.textContent = ended ? 'The answer is complete.' : '';
  if (summary.status === 'interrupted') working.textContent = 'The answer was interrupted.';
  else if (ended) await ending(ended);
}

async function ending(id: string): Promise<void> {
  const mine = view;
  const response = await request('GET', `agent/sessions/${session}/turns/${id}`);
  const result: {stop_reason: string} | null = response.ok ? await response.json() : null;
  if (mine !== view || !result || result.stop_reason === 'final') return;
  working.textContent = ENDINGS[result.stop_reason] ?? 'The assistant could not finish this answer.';
}

// Every event waits for the one before it, so a tool's row is drawn before the text that follows it.
function follow(id: string, since: number): void {
  events = new EventSource(`${API}agent/events?session_id=${encodeURIComponent(id)}&since=${since}`);
  const mine = view;
  const on = <T>(name: string, handle: (data: T) => void | Promise<void>): void => {
    events?.addEventListener(name, event => {
      const data: T = JSON.parse((event as MessageEvent<string>).data);
      queue = queue.then(() => attempt(async () => { if (mine === view) await handle(data); }));
    });
  };
  on<Delta>('reply_text', extend);
  on<{attempt_id: string}>('reply_reset', value => { replies.delete(value.attempt_id); stream(); });
  on<{entries: Entry[]}>('entries_appended', value => value.entries.some(e => e.kind === 'message' && Number(e.index) > drawn) ? draw() : undefined);
  on<{summary: Summary; seq: number | string}>('session_updated', value => status(value.summary, Number(value.seq)));
  events.addEventListener('error', () => {
    if (mine === view && events?.readyState === EventSource.CLOSED) say('The connection to this conversation was lost. Reload the page.');
  });
  on('resync_required', () => show(session, engagement));
}

async function attempt(work: () => Promise<void>): Promise<void> {
  const mine = view;
  try {
    await work();
  } catch (error) {
    if (mine !== view) return;
    say(error instanceof Error ? error.message : 'Something went wrong.');
    if (!turn) send.disabled = false;
  }
}

// Remove everything that belongs to the session or the person shown, before anything is awaited.
function clear(): void {
  view += 1;
  queue = Promise.resolve(); // nothing new waits for what the old view still loads
  events?.close();
  events = null;
  session = engagement = turn = answered = proposed = null;
  for (const each of panels.values()) each.clear();
  applied = 0;
  drawn = -1;
  replies.clear();
  log.replaceChildren();
  stream();
  question.value = '';
  working.textContent = '';
  element('#talk-heading').textContent = '';
  element('#engagements').replaceChildren();
  element('#watches').replaceChildren();
  element('#none').hidden = true;
  resume.hidden = talk.hidden = choose.hidden = true;
  send.disabled = false;
  say('');
}

// Show one session, or the list of engagements when there is none.
async function show(id: string | null, held: Engagement | null): Promise<void> {
  clear();
  // A failure from here on belongs to the new view, so it is reported there.
  await attempt(() => load(id, held));
}

async function load(id: string | null, held: Engagement | null): Promise<void> {
  const mine = view;
  if (!id || !held) {
    if (!actor) return;
    localStorage.removeItem(remembered());
    choose.hidden = false;
    return await list();
  }
  session = id;
  engagement = held;
  localStorage.setItem(remembered(), panels.has(held) ? `${held.id}:${id}` : id);
  element('#talk-heading').textContent = held.title;
  talk.hidden = false;
  send.disabled = true;
  // The snapshot says how far it goes; the events after that point bring it up to date.
  const response = await request('GET', `agent/sessions/${id}/snapshot`);
  if (!response.ok) throw new Error('The conversation could not be read.');
  const snapshot: Snapshot = await response.json();
  if (mine !== view) return;
  await draw();
  if (mine !== view) return;
  await status(snapshot.view.summary, Number(snapshot.seq));
  if (mine === view) follow(id, Number(snapshot.seq));
}

async function list(): Promise<void> {
  const mine = view;
  await choices(mine);
  // On a first visit, or after a team or an exclusion has ended by itself, what was drawn is out of date.
  if (mine !== view || !offered.has(AGENT)) return;
  const now = await operation('refresh_access', {}, true).catch(() => null); // the list drawn still holds
  if (now?.['changed'] && mine === view) await choices(mine);
}

async function choices(mine: number): Promise<void> {
  const found = offered.has(AGENT) ? (await operation('list_engagements', {}))['engagements'] as Engagement[] : [];
  const watches = offered.has(WATCH.id) ? (await operation('list_watches', {}))['watches'] as Mine[] : [];
  if (mine !== view) return;
  element('#none').hidden = found.length > 0;
  element('#engagements').replaceChildren(...found.map(item => choice(item.title, () => begin(item))));
  element('#watches').replaceChildren(...watches.map(item => choice(
    `${item.topics.join(', ') || 'A watch with no topic yet'} (${item.status})`, () => show(item.session_id, WATCH),
  )));
}

function choice(text: string, work: () => Promise<void>): HTMLLIElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'secondary';
  button.textContent = text;
  button.addEventListener('click', () => void attempt(work));
  return entry(button);
}

async function begin(item: Engagement): Promise<void> {
  const mine = view;
  // The host fixes what a session about an engagement may reach, so it starts that one itself.
  const own = panels.has(item);
  const created = await request('POST', own ? 'agent/sessions' : 'engagement-sessions', {
    request_id: crypto.randomUUID(), ...(own ? {spec: item.id} : {engagement_id: item.id}),
  });
  if (created.status !== 201) throw new Error('A conversation could not be started.');
  const id: string = (await created.json()).id;
  if (mine !== view) return;
  await show(id, item);
  if (!question.form?.hidden) question.focus();
}

async function ask(): Promise<void> {
  const mine = view;
  const said = question.value.trim();
  if (!said || !session || !engagement) return;
  say('');
  send.disabled = true;
  await tell(said);
  if (mine === view) question.value = '';
}

// The model is not told which engagement, company or watch the session holds, so the message names it,
// in plain sight.
async function tell(said: string): Promise<void> {
  const mine = view;
  const own = panel();
  const about = own ? own.about() : engagement;
  const text = about ? `About ${about.title} (${about.id}): ${said}` : said;
  const response = await request('POST', `agent/sessions/${session}/turns`, {request_id: crypto.randomUUID(), text});
  if (mine === view && response.status !== 202) throw new Error('The assistant could not take that message.');
}

async function start(): Promise<void> {
  clear();
  const mine = view;
  actor = null;
  const found: Actor | null = (await (await request('GET', 'session')).json()).actor;
  if (mine !== view) return;
  actor = found;
  if (signIn === 'local') person.value = actor?.id ?? '';
  else element('#signed-in').textContent = `Signed in as ${actor?.name ?? 'nobody'}`;
  const known = actor && localStorage.getItem(remembered());
  if (!known) return await show(null, null);
  for (const place of panels.keys()) {
    if (offered.has(place.id) && known.startsWith(`${place.id}:`)) return await show(known.slice(place.id.length + 1), place);
  }
  const held = (await operation('held_engagement', {session_id: known}))['engagement'] as Engagement | null;
  if (mine === view) await show(held && known, held);
}

element('#sign-in').hidden = signIn !== 'local';
element('#signed-in').hidden = signIn === 'local';
for (const part of document.querySelectorAll<HTMLElement>('[data-workflow]')) part.hidden = !offered.has(part.dataset.workflow ?? '');
person.addEventListener('change', () => {
  const chosen = person.value;
  if (!chosen) {
    person.value = actor?.id ?? '';
    return;
  }
  clear();
  actor = null;
  const mine = view;
  void attempt(async () => {
    const response = await request('POST', 'local-session', {actor: chosen});
    if (mine !== view) return;
    if (!response.ok) throw new Error('You could not be signed in.');
    await start();
  });
});
element('#begin-research').addEventListener('click', () => void attempt(() => begin(RESEARCH)));
element('#begin-topic').addEventListener('click', () => void attempt(() => begin(WATCH)));
element('#leave').addEventListener('click', () => void attempt(() => show(null, null)));
resume.addEventListener('click', () => void attempt(async () => {
  resume.hidden = true;
  const response = await request('POST', `agent/sessions/${session}/resume`);
  if (!response.ok) throw new Error('The answer could not be continued.');
}));
element('#ask').addEventListener('submit', event => {
  event.preventDefault();
  void attempt(ask);
});
void attempt(start);
