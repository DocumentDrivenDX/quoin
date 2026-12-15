// Quoin's page: choose an engagement, ask about its documents, follow the answer.
// It decides no access. The host answers every request as the person signed in.

type Actor = {id: string; name: string};
type Engagement = {id: string; title: string};
type Outcome = {status: string; result?: Record<string, unknown>};
type Call = {id: string; name: string; arguments: Record<string, unknown>};
type Message = {role: string; content: string; tool_calls: Call[]; tool_call_id: string | null; is_error: boolean};
type History = {items: {value: {record?: {message?: Message | null} | null}}[]; next_start: number | string | null};
type Summary = {status: string; active_turn_id: string | null};
type Delta = {attempt_id: string; offset: number | string; text: string};
type Entry = {kind: string};

const API = new URL('../api/', import.meta.url).href;
const AGENT = 'engagement-qa';
const ENDINGS: Record<string, string> = {
  step_limit: 'The assistant stopped: it took too many steps. Ask a narrower question.',
  cancelled: 'The answer was stopped.',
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
let drawing = 0;
// The text of each model attempt while it streams, until the history holds the message.
const replies = new Map<string, string>();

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

async function operation(name: string, inputs: Record<string, string>, change = false): Promise<Record<string, unknown>> {
  const key = change ? {key: crypto.randomUUID().replaceAll('-', '')} : {};
  const response = await request('POST', `operations/${name}`, {inputs, phase: 'invoke', ...key});
  const outcome: Outcome = await response.json();
  if (outcome.status !== 'succeeded') throw new Error('That is not available to you.');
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
  const doing = {list_engagements: 'Listing your engagements', list_documents: `Listing the documents of ${subject}`, read_document: `Reading ${subject}`}[call.name] ?? call.name;
  if (!result) return row('tool', `${doing}…`);
  const refused = result.is_error || !result.content.startsWith('{');
  const item = row('tool', refused ? `${doing}: not available to you` : doing);
  item.dataset.refused = String(refused);
  return item;
}

async function history(id: string): Promise<Message[]> {
  const found: Message[] = [];
  let start: number | null = 0;
  while (start !== null) {
    const response = await request('GET', `agent/sessions/${id}/history?start=${start}&limit=100`);
    if (!response.ok) throw new Error('The conversation could not be read.');
    const page: History = await response.json();
    for (const item of page.items) if (item.value.record?.message) found.push(item.value.record.message);
    start = page.next_start === null ? null : Number(page.next_start);
  }
  return found;
}

async function draw(): Promise<void> {
  const id = session;
  if (!id) return;
  const mine = ++drawing;
  const ended = [...replies.keys()]; // their text is in the history read below
  const messages = await history(id);
  if (mine !== drawing || id !== session) return;
  const results = new Map(messages.filter(m => m.role === 'tool').map(m => [m.tool_call_id, m]));
  const rows: HTMLLIElement[] = [];
  for (const message of messages) {
    if (message.role === 'tool') continue;
    if (message.content) rows.push(row(message.role, message.content));
    for (const call of message.tool_calls) rows.push(toolRow(call, results.get(call.id)));
  }
  log.replaceChildren(...rows);
  if (messages.at(-1)?.role === 'assistant') for (const attempt of ended) replies.delete(attempt);
  stream();
}

function stream(): void {
  live.textContent = [...replies.values()].at(-1) ?? '';
  live.hidden = !live.textContent;
}

function extend(delta: Delta): void {
  // Offsets count code points, as Python does; a string's own slice counts UTF-16 units.
  const before = Array.from(replies.get(delta.attempt_id) ?? '').slice(0, Number(delta.offset));
  replies.set(delta.attempt_id, before.join('') + delta.text);
  stream();
}

async function status(summary: Summary): Promise<void> {
  const running = summary.status === 'running';
  send.disabled = running;
  resume.hidden = summary.status !== 'interrupted';
  if (running) {
    turn = summary.active_turn_id ?? turn;
    working.textContent = 'Working…';
    return;
  }
  const ended = turn;
  turn = null;
  await draw();
  replies.clear();
  stream();
  working.textContent = ended ? 'The answer is complete.' : '';
  if (summary.status === 'interrupted') working.textContent = 'The answer was interrupted.';
  else if (ended) await ending(ended);
}

async function ending(id: string): Promise<void> {
  const response = await request('GET', `agent/sessions/${session}/turns/${id}`);
  const result: {stop_reason: string} | null = response.ok ? await response.json() : null;
  if (!result || result.stop_reason === 'final') return;
  working.textContent = ENDINGS[result.stop_reason] ?? 'The assistant could not finish this answer.';
}

function follow(id: string): void {
  events?.close();
  events = new EventSource(`${API}agent/events?session_id=${encodeURIComponent(id)}`);
  const on = <T>(name: string, handle: (data: T) => void | Promise<void>): void => {
    events?.addEventListener(name, event => {
      if (id === session) attempt(async () => handle(JSON.parse((event as MessageEvent<string>).data)));
    });
  };
  on<Delta>('reply_text', extend);
  on<{attempt_id: string}>('reply_reset', value => { replies.delete(value.attempt_id); stream(); });
  on<{entries: Entry[]}>('entries_appended', value => value.entries.some(e => e.kind === 'message') ? draw() : undefined);
  on<{summary: Summary}>('session_updated', value => status(value.summary));
}

function attempt(work: () => Promise<void>): void {
  work().catch((error: unknown) => {
    say(error instanceof Error ? error.message : 'Something went wrong.');
    if (!turn) send.disabled = false;
  });
}

// Show one session, or the list of engagements when there is none.
async function show(id: string | null, held: Engagement | null): Promise<void> {
  events?.close();
  session = id;
  engagement = held;
  turn = null;
  replies.clear();
  log.replaceChildren();
  stream();
  working.textContent = '';
  resume.hidden = true;
  talk.hidden = !id;
  choose.hidden = id !== null || !actor;
  if (id && held) {
    localStorage.setItem(remembered(), id);
    element('#talk-heading').textContent = held.title;
    const response = await request('GET', `agent/sessions/${id}`);
    follow(id);
    await draw();
    await status((await response.json()).summary);
  } else if (actor) {
    localStorage.removeItem(remembered());
    await list();
  }
}

async function list(): Promise<void> {
  const found = (await operation('list_engagements', {}))['engagements'] as Engagement[];
  element('#none').hidden = found.length > 0;
  element('#engagements').replaceChildren(...found.map(item => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'secondary';
    button.textContent = item.title;
    button.addEventListener('click', () => attempt(() => begin(item)));
    const entry = document.createElement('li');
    entry.append(button);
    return entry;
  }));
}

async function begin(item: Engagement): Promise<void> {
  const created = await request('POST', 'agent/sessions', {request_id: crypto.randomUUID(), spec: AGENT});
  if (created.status !== 201) throw new Error('A conversation could not be started.');
  const id: string = (await created.json()).id;
  await operation('hold_engagement', {session_id: id, engagement_id: item.id}, true);
  await show(id, item);
  question.focus();
}

async function ask(): Promise<void> {
  const said = question.value.trim();
  if (!said || !session || !engagement) return;
  say('');
  send.disabled = true;
  // The model is not told which engagement is held, so the message names it, in plain sight.
  const text = `About ${engagement.title} (${engagement.id}): ${said}`;
  const response = await request('POST', `agent/sessions/${session}/turns`, {request_id: crypto.randomUUID(), text});
  if (response.status !== 202) throw new Error('The assistant could not take that question.');
  turn = (await response.json()).turn_id;
  question.value = '';
}

async function start(): Promise<void> {
  say('');
  actor = null;
  actor = (await (await request('GET', 'session')).json()).actor;
  person.value = actor?.id ?? '';
  const known = actor && localStorage.getItem(remembered());
  if (!known) return await show(null, null);
  const held = (await operation('held_engagement', {session_id: known}))['engagement'] as Engagement | null;
  await show(held && known, held);
}

person.addEventListener('change', () => attempt(async () => {
  if (!person.value) return;
  actor = null;
  const response = await request('POST', 'local-session', {actor: person.value});
  if (!response.ok) throw new Error('You could not be signed in.');
  await start();
}));
element('#leave').addEventListener('click', () => attempt(() => show(null, null)));
resume.addEventListener('click', () => attempt(async () => {
  resume.hidden = true;
  const response = await request('POST', `agent/sessions/${session}/resume`);
  if (!response.ok) throw new Error('The answer could not be continued.');
}));
element('#ask').addEventListener('submit', event => {
  event.preventDefault();
  attempt(ask);
});
attempt(start);
