---
ddx:
  id: ADR-006
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: FEAT-002
      kind: informed_by
    - id: FEAT-003
      kind: informed_by
    - id: FEAT-010
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-008
      kind: informed_by
    - id: ADR-009
      kind: informed_by
    - id: ADR-010
      kind: informed_by
---

# ADR-006: Engagement entitlements use batten's resource authorization port with Quoin policy data, and a materialized access table as backstop

**Status**: Proposed. The declarations, the rows and the row-rule backstop are built for reading
(`operations.py`, `model.py`); the check itself is batten PR 111. Entitlement rows and access records
also change while Quoin runs (`access.py`), which uses `manage`. `write` is declared and unused. Owner
direction (2026-12-14): entitlements
are a batten concept, not Quoin code. The port is batten
CONTRACT-035 (resource entitlements, Proposed, merged in batten PR 80): typed subjects (kind and id), `policy_denied` for a
revoked held scope, and `x.batten.denied` for a record refused at dispatch, with the batten reason
in audit. Batten compares each call with the engagement a session holds since PR 113, and Quoin's
own route starts each session about one (`sessions.py`).

Depends on: batten CONTRACT-035 (Proposed, merged in batten PR 80) and BFR-02 (row-rule
qualification); batten CONTRACT-033 (policy
composition, `before_call`, audit frames).

## Problem

OR-6 requires per-user authorization: a person reaches an engagement's documents only if they are on
the engagement team and not behind an exclusion, deny by default, with typed denials. praxis does
this in one PDP (praxis-harness origin/main 9ac842eb, `praxis/authz.py`, `praxis/entitlements.py`,
praxis's organization-context module; praxis ADR-013).

batten authorizes operation × role and app × capability, never person × resource instance, and
allows every operation when no grants are declared
(`packages/batten-local/src/batten/hosting/databricks/identity.py:431-436`). UMF row rules cannot
negate, so "team minus exclusions" cannot be a row rule alone.

## Decision

We will enforce engagement access in two layers, both batten mechanism, with Quoin supplying
only declarations and data.

1. **Declarations.** Quoin declares `batten.entitlements` with resource kinds `engagement` and
   `document` (parent `engagement`), actions `read`, `write` and `manage`, and a `resolve` query
   operation for `document` that returns `{id, parent_id}` read from the record.
2. **Operations name the record, not the scope, and the action they perform.** Each
   entitlement-bearing operation declares `resource: {kind, input, action}` with the action it
   actually performs: `read` for reads, `write` for mutations. Every engagement-scoped operation in
   Quoin's specs:

   | Operation | Spec | Resource (input) | Action |
   |---|---|---|---|
   | `list_engagements` | FEAT-012 | none; returns only engagements `EngagementAccess` lets the caller read | — |
   | `list_documents` | FEAT-012 | `engagement` (`engagement_id`) | `read` |
   | `read_document` | FEAT-012 | `document` (`document_id`) | `read` |
   | Corpus and attachment search | FEAT-011 | `engagement` (`engagement_id`) | `read` |
   | Engagement-bound statements | FEAT-010 | `engagement` (`engagement_id`) | `read` |
   | `annotate_document` (highlights and notes) | FEAT-017 | `document` (`document_id`) | `write` |
   | Create or revise an artifact on an engagement | FEAT-009 | `engagement` (`engagement_id`) | `write` |
   | `change_access`: write entitlement rows (team membership, exclusions) | FEAT-002 | `engagement` (`engagement_id`) | `manage` |
   | `refresh_access` | FEAT-002 | none; writes only the caller's own access records, from the entitlement rows | — |

   `hold_engagement` is a mutation that declares `engagement` (`engagement_id`) and `read`. It adds a
   row to the caller's own session and changes nothing in the engagement, so whoever may read the
   engagement may hold it. That row is for the page and the audit record only. What batten compares
   calls with is the scope the host sets when Quoin's route starts the session (`sessions.py`).
   **Known limit:** a person can call `hold_engagement` themselves on a session of their own that has
   no such row, for example one started on batten's own route. The page heading and the `engagement`
   attribute of the audit record then name that engagement, although the session was not started about
   it. It opens nothing: the session is offered no document tool, and the person must be allowed to
   read the engagement they name. So that attribute alone does not show what a session could reach;
   the resource facts and refusals that batten records for each call do.
   The record of the session's start is made before that row, so it names the session and not the engagement.
   `locate_engagement` and `locate_document` are the `resolve` queries.

   `manage` is never granted by team membership; it belongs to the access administrator's role
   grant plus a `manage` allow row. Records owned by one person (`company-research` subjects and
   sources, `topic-watch` watches and findings, sessions) are guarded by the `owner` row rule and
   carry no entitlement declaration. No operation takes an `engagement` input as its authority
   for a document. batten reads the id, resolves the document's engagement
   **from the record, as the caller**, and decides on that chain (CONTRACT-035 rule 4). A caller
   entitled to engagements A and B therefore cannot read a B document through a session pinned to
   A: at dispatch batten compares the resolved engagement with the held scope and refuses
   `x.batten.denied` (audit `outside_scope`) before anything is invoked.
3. **Policy data as CONTRACT-035 rows.** Quoin writes entitlement rows through its own operations:
   - team membership: `allow` rows, subject `{kind: person, id}` or `{kind: group, id}`, action
     `read` and, for members who may change content, `write`, resource `engagement:<id>`; never
     `*`, so membership cannot grant `manage`;
   - an exclusion: a `deny` row, subject `{kind: person, id}`, action `*`, resource
     `engagement:<id>` (or `document:<id>` for one record);
   - a narrower denial: a `deny` row with action `write` only, which leaves reading intact.
   A deny row anywhere in the parent chain wins; no allow row means `not_entitled`.

   `change_access` adds or removes one of two things: a team (an `allow` row, a group, `read`, the
   whole engagement) or an exclusion (a `deny` row, a person, `*`, the engagement or one of its
   documents). Either may have an end. Adding one that is there replaces its end. It writes no
   `manage` row, so nobody can make themselves or somebody else an administrator with it; the first
   `manage` row of an engagement comes from whoever installs or loads the records. It refuses a
   change about the caller (`own_access`). Batten checks `manage` on the engagement and not on its
   documents, so an administrator excluded from one document could otherwise let themselves back in.
   It also refuses to remove a team when the caller could then not read the engagement, because they
   could not undo it: batten finds an engagement as the caller. An administrator **can** exclude
   another administrator. An exclusion from the whole engagement is from every action, so it takes
   `manage` away from that person too, until somebody else ends it. It refuses a team whose members the host does
   not know (`team_not_known`). A person row names the permanent id (batten SD-042), which Quoin takes from the
   people installed on the host. An exclusion of a login nobody installed has an id for is kept as a pending grant
   by login (the owner's decision on item 174), in its own record outside the entitlement rows; the answer says
   `pending`. `refresh_access` turns it into an entitlement row on the caller's id at their first visit, and
   removing it by login withdraws it while it waits.
4. **Refusals by surface** (CONTRACT-035 error semantics and Tether binding):

   | Surface | Condition | Refusal |
   |---|---|---|
   | `Host.invoke` (browser, scripts, GraphQL) | no allow row, or the document is invisible to the caller or absent (the answer does not reveal which) | `not_entitled` |
   | `Host.invoke` | matching deny row on a record the caller can still resolve, for example `annotate_document` (action `write`) under a `write`-only deny on a readable document | `excluded` |
   | `Host.invoke` | `document_id` missing | `resource_required` |
   | `Host.invoke` | resolve or row read fails | `entitlement_unavailable` |
   | Agent dispatch | resolved engagement differs from the held engagement | `x.batten.denied` (audit `outside_scope`) |
   | Agent dispatch | held engagement still entitled, but the document is hidden from the caller (a `read` deny row, or no allow reaches it) | `x.batten.denied` (audit `not_entitled`); the session goes on |
   | Agent dispatch | a tool declaring action `write` on a readable document that has a `write`-only deny row | `x.batten.denied` (audit `excluded`) |
   | Agent session policy | the held engagement loses its allow row or gains a deny row | Tether `policy_denied`: a new turn at once, a running turn at its first policy gate one second or more later (batten PRs 169 and 171) |
   | Agent dispatch | the same revocation, first seen after the `call_tool` gate passed | `x.batten.denied` (audit `not_entitled`); nothing invoked |
   | Agent session policy | no held engagement where one is required | Tether `scope_required` |
   | Agent session policy | row read fails | Tether `policy_unavailable` |

   A `read` deny row also removes the document from `DocumentAccess` (decision 5), so the
   caller-side resolve cannot see it and the outcome is `not_entitled`, never `excluded`: a hidden
   document is indistinguishable from an absent one. `excluded` is returned only where the caller
   can still resolve the record, such as a denied `write` on a readable document.
   The batten reason (`not_entitled`, `excluded`, `outside_scope`) is kept in every audit frame;
   at dispatch it is in audit only, because the hook is boolean (CONTRACT-035 open question 4).
   Quoin registers no reason of its own for engagements.
5. **Row-rule backstop at document level.** An engagement-level access record would leak a
   document that has its own deny row, so the backstop is per document. Quoin keeps
   `DocumentAccess(login, document_id)`, written only by the batch role from allow rows minus deny
   rows evaluated on each document's chain (engagement and document rows; CONTRACT-035 rules 2
   and 6), and recomputed when rows or documents change. It records **effective `read`
   permission only**: an allow row counts when its action is `read` or `*`, and a deny row hides
   the document only when its action is `read` or `*`. A `write`-only deny leaves the document in
   `DocumentAccess`, so the caller-side resolve still sees it and the write is refused `excluded`. `Document` uses
   `related(DocumentAccess on id, owner(login))`, so a direct read returns only permitted
   documents: an engagement-wide exclusion hides all of them, and a document deny row hides only
   that document. `EngagementAccess(login, engagement_id)`, built the same way from effective
   `read` permission, guards the `Engagement` records.

   **When they are written.** At install, by the fabricated loader, and while Quoin runs:
   - `change_access` writes the entitlement row first, then compares the engagement's access records
     with what all its entitlement rows say now, and writes the difference. What somebody loses goes
     first. It answers when nothing differs any more, so a change reported as done is done. It is
     not one transaction. A call that stopped half-way leaves batten's own check right and is simply
     made again. Two changes at once each look again after their last write, so the later one
     corrects the other.
   - `refresh_access` does the same for the caller alone, in every engagement. The page calls it
     each time it lists the engagements. It is how a person who gets a database role after the install
     gets their first access records. In a deployment that cannot happen until the work that FR-19
     waits for is done.
   - **An end is not an event.** At the end of a row batten decides by it at the next call. The access
     records follow at the next `change_access` on that engagement, or the next `refresh_access` of
     that person. Until then, after an allow row has ended, the person can still see the engagement's
     title in their list, and a read that went around batten's check would still find its documents.
     After an exclusion has ended, they still see nothing. **So access records alone never decide.**
     Every operation on an engagement or a document, also a future one, must declare it as its
     `resource`, or a person whose access has ended still passes.

   Known limits of `refresh_access`: it runs four batch queries for each engagement each time the page
   lists them; it refuses with `too_many_rows` above 1,000 engagements; and for a person with two
   database roles it writes the records of the first one only.

   Both write as the batch role and read other people's rows as it. Nothing read that way goes back to
   a person, except how many people can read the engagement and whether the named one is known.
   Everything a person is shown is still read as that person.
6. The data, its fill timing, engagement resolution and inference, and combinability are Quoin's.
   The decision, resolution from data, refusal mapping, record shape, batch write and `related` rule
   are batten's (ADR-003 refinement 3).
7. Hosts deny by default (CONTRACT-035 rule 7).
8. Denials are audited with their code and Quoin attributes, never with document text (ADR-010).

## Why We Chose This

### Over Quoin code behind the CONTRACT-033 `authorize` hook
The hook runs only for agent tool calls, so non-agent operations would need a second copy of
the check, and every other batten application with resource-level access would build its own.
The owner wants one batten mechanism that Quoin feeds with data.

### Over app code plus row rules only
Every operation would repeat the check by hand, and a forgotten one is open. The port is
declared per operation and enforced at admission.

### Over the port only
A direct table read, or a future operation that omits its declaration, would bypass exclusions. The
backstop holds when the port is misdeclared.

### Over a negating UMF row rule
Needs an upstream UMF change (plan C.6) with no date.

## Consequences

**Good**: typed, fail-closed decisions before any data is touched; a storage-level guarantee
that does not depend on operation authors.

**Trade-offs**:
- Two representations of access must agree. A grant or exclusion change is visible only after the
  access records are recomputed (decision 5 says when). One row is written for each person and
  document that changes, each in its own transaction, so a large engagement takes long. The document-level
  record grows with documents × people; that is the price of hiding a single denied document.
- `related` is untested in batten (plan B.4, risk 2). Fallback `via`, then an app-side guard.

**Drift signals to watch**: an engagement-scoped operation without a resource declaration, one
whose declared action differs from what it does (a mutation declared `read`), or one that
takes an `engagement` input as its authority for a document; a person
role with write access to `DocumentAccess` or `EngagementAccess`; a deny row honoured by the port
but not by the access records.

## Validation

**Result**: partly tested (`tests/engagements`): `not_entitled`, `excluded`,
`resource_required`, `entitlement_unavailable`, the direct read, and access that changes while Quoin
runs (`test_change_access.py`: teams, exclusions, ends, a person added later, two changes at once, a
call that stopped half-way). Not tested: the agent gates and
a refused `write`.
**Evidence**: plan M3 and M8 native tests (`not_entitled` on `Host.invoke` for a document hidden
by a deny row, `excluded` for a `write` deny on a readable document; `x.batten.denied` with audit
`outside_scope` or `not_entitled` at dispatch; a direct read that hides
only the individually denied sibling document); batten feature request BFR-02 rule matrix rows 1, 2, 7.

## Open questions

- Answered (owner, 2026-12-14): entitlements are a batten concept; CONTRACT-035 reads
  them as UMF rows the application writes.
- Is the batch-written access table acceptable, or should UMF gain a negating rule (plan C.6)?
- Answered: `outside_scope` from CONTRACT-035 replaces praxis's `outside_session_engagement`.
- per-module grant model: a second provider later, or out of parity scope?

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.2 table 2, B.1 "Enforcement", B.4.
- batten CONTRACT-035 (Proposed); batten feature request BFR-02.
