// Quoin's page: ask about an engagement's documents or research a company, and follow the answer.
// It decides no access. The host answers every request as the person signed in.

import {Research} from './research';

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
const RESEARCH: Engagement = {id: 'company-research', title: 'Company research'}; // in place of an engagement
const ENDINGS: Record<string, string> = {
  step_limit: 'The assistant stopped: it took too many steps. Ask a narrower question.',
  cancelled: 'The answer was stopped.',
};

// What to say when the host refuses one of these.
const REFUSALS: Record<string, string> = {
  confirm_subject: 'That cannot be confirmed. Check the terms: none may be part of the company’s own name or website.',
  render_brief: 'The brief cannot be shown. A quotation in the newest draft may not be in its source.',
};

function element<T extends HTMLElement>(selector: string): T {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`missing ${selector}`);
  return found;
}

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
const research = new Research({operation, current: () => view, attempt, tell});

const remembered = (): string => `quoin.session.${actor?.id ?? ''}`;

function say(text: string): void {
  notice.textContent = text;
  notice.hidden = text === '';
}

async function request(method: string, path: string, body?: unknown): Promise<Response> {
  const response = await fetch(API + path, {
    method,
    cache: 'no-store',
    // The host refuses the call when another tab has signed in as someone else.
    headers: {'content-type': 'application/json', ...(actor ? {'x-batten-actor': actor.id} : {})},
    ...(body === undefined ? {} : {body: JSON.stringify(body)}),
  });
  if (response.status === 409) throw new Error('Someone else is now signed in here, or an answer is still running. Reload the page.');
  return response;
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
  send.disabled = running;
  research.busy(running);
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
  if (session && engagement === RESEARCH) await research.refresh(session, proposed);
  if (mine !== view) return;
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
  research.clear();
  applied = 0;
  drawn = -1;
  replies.clear();
  log.replaceChildren();
  stream();
  question.value = '';
  working.textContent = '';
  element('#talk-heading').textContent = '';
  element('#engagements').replaceChildren();
  element('#none').hidden = true;
  resume.hidden = talk.hidden = choose.hidden = true;
  send.disabled = false;
  say('');
}

// Show one session, or the list of engagements when there is none.
async function show(id: string | null, held: Engagement | null): Promise<void> {
  clear();
  const mine = view;
  if (!id || !held) {
    if (!actor) return;
    localStorage.removeItem(remembered());
    choose.hidden = false;
    return await list();
  }
  session = id;
  engagement = held;
  localStorage.setItem(remembered(), held === RESEARCH ? `${RESEARCH.id}:${id}` : id);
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
  const found = (await operation('list_engagements', {}))['engagements'] as Engagement[];
  if (mine !== view) return;
  element('#none').hidden = found.length > 0;
  element('#engagements').replaceChildren(...found.map(item => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'secondary';
    button.textContent = item.title;
    button.addEventListener('click', () => void attempt(() => begin(item)));
    const entry = document.createElement('li');
    entry.append(button);
    return entry;
  }));
}

async function begin(item: Engagement): Promise<void> {
  const mine = view;
  const created = await request('POST', 'agent/sessions', {request_id: crypto.randomUUID(), spec: item === RESEARCH ? RESEARCH.id : AGENT});
  if (created.status !== 201) throw new Error('A conversation could not be started.');
  const id: string = (await created.json()).id;
  if (item !== RESEARCH) await operation('hold_engagement', {session_id: id, engagement_id: item.id}, true);
  if (mine !== view) return;
  await show(id, item);
  question.focus();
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

// The model is not told which engagement or company the session holds, so the message names it,
// in plain sight.
async function tell(said: string): Promise<void> {
  const mine = view;
  const about = engagement === RESEARCH ? research.subject && {id: research.subject.id, title: research.subject.name} : engagement;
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
  person.value = actor?.id ?? '';
  const known = actor && localStorage.getItem(remembered());
  if (!known) return await show(null, null);
  const researched = known.split(`${RESEARCH.id}:`)[1];
  if (researched) return await show(researched, RESEARCH);
  const held = (await operation('held_engagement', {session_id: known}))['engagement'] as Engagement | null;
  if (mine === view) await show(held && known, held);
}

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
