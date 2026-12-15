// What the page gives a workflow's panel, and what a panel gives the page.

export type Page = {
  operation: (name: string, inputs: Record<string, unknown>, change?: boolean) => Promise<Record<string, unknown>>;
  current: () => number; // changes when the page moves to another person or session
  attempt: (work: () => Promise<void>) => Promise<void>;
  tell: (text: string) => Promise<void>; // send the assistant a message
};

export type Panel = {
  about: () => {id: string; title: string} | null; // what a message to the assistant names
  clear: () => void;
  busy: (running: boolean) => void; // nothing may change while the assistant works
  refresh: (session: string, proposed: string | null) => Promise<void>; // read the records again
};

export function element<T extends HTMLElement>(selector: string): T {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`missing ${selector}`);
  return found;
}

// A public page, opened apart from this one.
export function outside(url: string, text: string): HTMLAnchorElement {
  const link = document.createElement('a');
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.textContent = text;
  return link;
}

export function entry(...parts: (string | Node)[]): HTMLLIElement {
  const item = document.createElement('li');
  item.append(...parts);
  return item;
}

export const lines = (text: string): string[] => text.split('\n').map(line => line.trim()).filter(Boolean);

// One change at a time. A failed one leaves the buttons usable.
export async function changing(page: Page, panel: Panel, change: () => Promise<void>): Promise<void> {
  const view = page.current();
  panel.busy(true);
  try {
    await change();
  } catch (error) {
    if (view === page.current()) panel.busy(false);
    throw error;
  }
}
