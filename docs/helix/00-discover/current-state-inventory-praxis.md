---
ddx:
  id: quoin.inventory.praxis
  type: current-state-inventory
  activity: discover
  authoring:
    home: repo
  links:
    - id: quoin.product-vision
      kind: informed_by
---

# Current-State Inventory: praxis-harness

**Status**: Draft

Register of what praxis-harness does at one commit. Each capability has an id (`CAP-nnn`) and an
evidence grade. Quoin's parity matrix, [SD-001](../02-design/solution-designs/SD-001-praxis-feature-parity.md), maps every CAP to a Quoin feature and an
owner. **This is a survey, not a target.** Owners, migration directions and drops are in SD-001
and the ADRs, not here.

## Scope and Boundary

- **Estate:** praxis-harness `origin/main` at `9ac842eb`, committed 2026-11-19. The survey covers
  `docs/helix` (PRD, feature specifications, ADR titles and status, contracts), `praxis/`,
  `plugins/`, `plugins-hosted/`, `servers/`, `packages/`, `frontend/`, `databricks.yml`, and
  the names of the test files under `tests/`.
- **Surveyed:** 2026-12-14. Read-only, with `git show` and `git ls-tree` at that commit. The
  local working branch is stale and was not used.
- **Excluded:**
  - running systems and workspace state: nothing was deployed or run;
  - infrastructure held outside the repository, such as grants and Unity Catalog policies;
  - `docs/helix/00-discover/resources/` (external reading) and the evidence directories;
  - user stories as separate entries: they are cited, not inventoried;
  - one-line helpers with no behaviour of their own (`praxis/scrub.py`, `praxis/dev_log.py`).
- **Neutral wording:** praxis documents name a firm, its people and its design system. None of
  those names is reproduced here. Capabilities are described in neutral terms. The seed ids praxis
  uses are fabricated.
- **Owner:** Erik LaBianca.

**Citation convention.** Each path and record id cites praxis-harness origin/main 9ac842eb, at
the path shown. The date of every citation is the commit date, 2026-11-19. Ids such as FR-n,
ADR-nnn, CONTRACT-nnn, SD-nnn, TD-nnn, US-nnn and SPIKE-nnn are praxis's own records, not Quoin's.
"praxis FEAT-nnn" marks a praxis feature id. A status in parentheses is the status of the praxis
record at that commit. Records with no status shown were not checked.

## Evidence Grades

| Grade | Means here |
|-------|-------|
| **Evidenced** | Code at the commit implements it, and a praxis record or a named test file covers it. The source is the cited path at the commit, dated 2026-11-19. **Tests were not run in this survey.** The grade says the capability exists as declared. It does not say that a run passed. |
| **Partial** | It exists at the commit, but a fact that shapes the design is not recorded there. Examples: it was built offline only, it depends on a system outside the repository, or the module was not traced. |
| **Assumed** | Claimed with no source at the commit. |
| **Aspirational** | A praxis requirement or record asks for it, and no code at the commit implements it. |
| **Spike-open** | A fact that shapes the design is unknown and blocks a named decision. |

An Evidenced entry with no citation would be Assumed. There are none.

## Inventory

One grouping scheme is used throughout: capability area. The areas are: Sessions and turns, Model access, Tools and confirmation, MCP and sandboxed tool servers, Workflows and registry, Identity, personas and authorization, Matters and entitlements, Audit and tracing, Artifacts, Firm context on UMF, Corpus, attachments and retrieval, Legal workflow plug-ins, Court opinion monitoring, Jobs and schedules, Evaluation, Web application and HTTP API, Hosting and deployment, Plugin SDK and platform.

### Sessions and turns

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-001 | Start a session from a request with no matter; conversation needs no matter, matter work does | FR-1, FR-24; ADR-020 (Accepted); `praxis/turn_start.py`, `praxis/sessions.py`; `tests/test_prompt_first_start.py`, `tests/test_workflow_needs_matter.py` | Evidenced |  |
| CAP-002 | Turn loop: model steps, tool calls, stop reasons | `praxis/harness.py`, `praxis/turn_loop.py`, `praxis/turn_types.py`; `tests/test_harness.py` | Evidenced |  |
| CAP-003 | Per-workflow step budget | `praxis/step_budget.py` | Evidenced | No dedicated test file found; exercised through `tests/test_harness.py`. |
| CAP-004 | At most one turn per session across app instances (turn lock) | FR-4; US-004; `praxis/postgres_sessions.py` (session advisory lock); `tests/test_postgres_locks.py` | Evidenced |  |
| CAP-005 | Streamed turn over server-sent events | `praxis/stream_routes.py`, `praxis/turn_routes.py`; `tests/test_harness_stream.py`, `tests/test_message_stream.py` | Evidenced |  |
| CAP-006 | Turn events kept in the store and followed from any window of the owner | ADR-049 (Proposed), CONTRACT-010; `praxis/turn_events.py`, `praxis/postgres_turn_events.py`, `praxis/session_watch.py`, `praxis/watch_routes.py`; `tests/test_session_watch.py` | Evidenced |  |
| CAP-007 | Session state derived by the harness and reported to the UI | ADR-015 (Proposed), FR-18; `praxis/session_state.py`; `tests/test_session_state.py` | Evidenced |  |
| CAP-008 | A session is invisible to other principals | FR-3; US-003; TD-003; `tests/test_session_isolation.py` | Evidenced |  |
| CAP-009 | Close a session, keep its record, resume after a redeploy | FR-2, FR-6; US-002, US-006; ADR-028 (Accepted); `praxis/postgres_sessions.py` | Evidenced |  |
| CAP-010 | Session list: find by matter or tag, labels, hide | FR-23, US-026; `praxis/label_routes.py`, `frontend/src/hiddenSessions.ts`; `tests/test_sessions_api_labels.py` | Evidenced |  |
| CAP-011 | Session facts and composer choices kept beyond a turn and correctable by the person | FR-22; `praxis/settings_changes.py`, `praxis/session_model.py`; migration `0007_session_context` | Partial | Which facts survive a workflow switch was not traced in this survey. |
| CAP-012 | Suggested next message from one gated quick-tier call | ADR-035 (Proposed), CONTRACT-008, FR-29; `praxis/suggest.py`; `tests/test_suggest_turn.py` | Evidenced |  |
| CAP-013 | Session naming from the first request | `praxis/naming.py`, `praxis/naming_task.py`; migration `0004_generated_title`; `tests/test_session_naming.py` | Evidenced |  |
| CAP-014 | Fold turns and copy the transcript as text | FR-31, FR-32; `frontend/src/components/Transcript.tsx`, `frontend/src/components/CopyForSlack.tsx` | Evidenced |  |
| CAP-015 | Dictate a message instead of typing | FR-20 | Aspirational | No dictation or speech code found in `praxis/` or `frontend/src`. |
| CAP-016 | Switch off a tool for one session | FR-21, US-023; `praxis/settings_changes.py`; `tests/test_composer_tools.py` | Evidenced |  |
| CAP-017 | Per-person rate and message limits | `praxis/limits.py`, `praxis/postgres_limits.py`; migration `0017_rate_limit_calls`; `tests/test_message_limit.py` | Evidenced |  |
| CAP-018 | Model-written content renders as sanitized markdown and never fetches an address the model chose | ADR-026 (Proposed), ADR-052 (Proposed), FR-35; `frontend/src/canvasPolicy.ts` | Partial | The renderer module was not traced in this survey; the policy file and ADRs were. |

### Model access

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-019 | Model tiers are gateway services; a tier must accept function tools | ADR-014 (Proposed), ADR-017 (Accepted), US-018; `praxis/model.py` | Evidenced |  |
| CAP-020 | Reasoning effort chosen per session | US-027; `tests/test_composer_model_effort.py` | Evidenced |  |
| CAP-021 | Gateway client: wire format, streaming, transport, error mapping | `praxis/gateway.py`, `praxis/gateway_wire.py`, `praxis/gateway_stream.py`, `praxis/gateway_transport.py`, `praxis/gateway_errors.py`; `tests/test_gateway_stream.py`, `tests/test_gateway_errors.py` | Evidenced |  |
| CAP-022 | Model calls run on behalf of the person, with `traceparent` and request tags | ADR-012 (Proposed); `praxis/user_token.py`, `praxis/gateway_transport.py`; `tests/test_gateway_identity.py`, `tests/test_gateway_request.py` | Partial | Whether every production tier call runs as the person is not attested by a live record in this survey. |
| CAP-023 | Model gate: authorize a tier call, record it, lock the matter once sent to a model | `praxis/model_gate.py` | Evidenced |  |
| CAP-024 | Plugin model port: calls as the app with a per-person budget | `praxis/plugin_models_port.py`; `tests/test_plugin_models_port.py` | Evidenced |  |
| CAP-025 | Deterministic demo model for offline runs | `praxis/demo_model.py`; `tests/test_demo_model.py` | Evidenced |  |
| CAP-026 | Gateway inference-table reads joined to the session record | `praxis/gateway_log.py`, `praxis/gateway_log_user.py`, `praxis/gateway_log_discovery.py`; `tests/test_gateway_log_user.py` | Evidenced |  |

### Tools and confirmation

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-027 | Tool execution with typed results through the harness gate pipeline | CONTRACT-001, TD-009, FR-9; `praxis/tool_runner.py`, `praxis/tools.py`; `tests/test_tools.py`, `tests/test_run_gates.py` | Evidenced |  |
| CAP-028 | Typed denials returned to the model, with a denial threshold | FR-11, TD-010; `tests/test_mcp_denials.py`, `tests/test_view_denied_payload.py` | Evidenced |  |
| CAP-029 | A person approves a tool call before it runs, seeing what will be held; narrowed arguments | ADR-060 (Proposed), US-021; `praxis/confirmation.py`; `tests/test_composer_approval.py`, `tests/test_counsel_approval_each.py` | Evidenced |  |
| CAP-030 | Administrator tool policy for everyone | US-029; `praxis/tools_config.py`; `tests/test_tool_policy.py` | Evidenced |  |
| CAP-031 | Tool results scanned for prompt injection before the model sees them | FR-10, US-028; `praxis/scan.py`; `tests/test_scan.py` | Evidenced |  |
| CAP-032 | Harness floor on a connected tool's result | ADR-008 (Accepted) key point 3b; `praxis/result_floor.py`; `tests/test_drawn_from_floor.py` | Evidenced |  |
| CAP-033 | Web search as a gated tool behind a provider port | ADR-021 (Proposed), US-024; `praxis/web.py`; `tests/test_web_search.py` | Evidenced |  |
| CAP-034 | Load a web page only at an address the person or a search supplied | ADR-022 (Proposed), US-025; `praxis/fetch.py`, `praxis/page_mcp.py`; `tests/test_load_url.py` | Evidenced |  |
| CAP-035 | Tool views render in an opaque-origin sandbox and take the harness gates | ADR-025 (Accepted), CONTRACT-006, FR-15, US-011; `praxis/views.py`, `praxis/view_routes.py`, `praxis/view_controls.py`; `tests/test_view_routes.py` | Evidenced |  |

### MCP and sandboxed tool servers

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-036 | MCP client for connected servers; the operator names the tools a server offers | ADR-023 (Accepted), ADR-024 (Accepted), US-031; `praxis/mcp.py`, `praxis/mcp_client.py`, `praxis/mcp_adapter.py`, `praxis/mcp_config.py`; `tests/test_mcp_adapter.py` | Evidenced |  |
| CAP-037 | Workspace-hosted MCP servers, read as the app and called as the person | ADR-039 (Proposed), US-041; `praxis/mcp_hosted.py`; `tests/test_mcp_identity.py` | Evidenced |  |
| CAP-038 | Remote MCP servers with retry and secret handling | `praxis/mcp_remote.py`, `praxis/mcp_retry.py`; `tests/test_mcp_remote.py`, `tests/test_mcp_remote_secrecy.py` | Evidenced |  |
| CAP-039 | A plugin brings its own tool server, run only when approved | ADR-034 (Proposed), CONTRACT-009, US-040; `praxis/owned_servers.py`, `praxis/server_bundle.py`, `praxis/server_launch.py`; `tests/test_server_launch.py` | Evidenced |  |
| CAP-040 | Namespace sandbox for tool servers inside a Databricks Apps container | SPIKE-013; `praxis/server_sandbox.py`; `tests/test_server_sandbox.py` | Evidenced | SPIKE-013 records a run in an Apps container. |
| CAP-041 | Stdio MCP servers exist only in the local dev host; deployed praxis stays a client | ADR-091 (Proposed); `packages/praxis-host-dev`; `tests/test_no_mcp_server_in_praxis.py` | Evidenced |  |
| CAP-042 | An operator lists a plugin tool as firm-wide so it runs without a matter | ADR-040 (Proposed); `tests/test_plugin_mcp_firm_wide.py` | Evidenced |  |

### Workflows and registry

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-043 | Workflow declared as a manifest in a registry source, with a schema version | ADR-003, ADR-005 (Proposed), CONTRACT-002, FR-8, FR-14, US-007; `praxis/workflows.py`, `praxis/plugins.py`, `praxis/plugin_registry.py`; `tests/test_plugins_registry.py` | Evidenced |  |
| CAP-044 | An open session keeps its pinned workflow version | FR-12, US-008, TD-008; `tests/test_sessions_api_pinning.py`, `tests/test_workflows_version.py` | Evidenced |  |
| CAP-045 | Default workflow as the front door; a person can request a workflow that does not exist | ADR-031 (Proposed), FR-27, FR-28, US-034; `praxis/workflow_requests.py`; `tests/test_default_workflow.py` | Evidenced |  |
| CAP-046 | Routing picks the workflow from the request and offers a switch | US-014, US-019, US-033; `praxis/routing.py`; `tests/test_routing.py`, `tests/test_workflow_opens_switch.py` | Evidenced |  |
| CAP-047 | Workflow menu and catalog | US-017, TD-007; `praxis/catalog_routes.py`; `frontend/src/pages/WorkflowMenu.tsx`; `tests/test_catalog_search.py` | Evidenced |  |
| CAP-048 | Workflow states over what the session holds, resolved each model step | ADR-063 (Proposed); `praxis/states.py`; `tests/test_workflow_states.py` | Evidenced |  |
| CAP-049 | Workflow inputs and getting-started opens | ADR-063, CONTRACT-002; `praxis/workflow_inputs.py`, `praxis/workflow_opens.py`; `tests/test_workflow_inputs.py` | Evidenced |  |
| CAP-050 | Skills: digest-pinned text a workflow binds and the model loads through a gated tool | ADR-055 (Proposed), CONTRACT-011, US-048; `praxis/skills.py`, `praxis/skill_tools.py`; `tests/test_skills_turn.py` | Evidenced |  |
| CAP-051 | Plugin author checks: validate, eval, scaffold, schema | FR-25, US-030; `praxis/authoring.py`; `tests/test_authoring_checks.py` | Evidenced |  |

### Identity, personas and authorization

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-052 | Identity from the Databricks Apps proxy headers only | ADR-011 (Proposed); `praxis/identity.py`; `tests/test_identity.py` | Evidenced |  |
| CAP-053 | Per-request person token and token-scope diagnostics | ADR-012 (Proposed); `praxis/user_token.py`, `praxis/token_scopes.py`; `tests/test_token_identity.py`, `tests/test_token_scopes.py` | Evidenced |  |
| CAP-054 | Workspace directory lookup for details the proxy headers lack | `praxis/directory.py`; `tests/test_directory.py` | Evidenced |  |
| CAP-055 | Persona separate from the login, with kinds and a picker | ADR-029 (Proposed); `praxis/persona.py`; `tests/test_persona.py`, `tests/test_persona_selection.py` | Evidenced |  |
| CAP-056 | Groups mapped to persona kinds | `praxis/persona_groups.py`; `tests/test_persona_groups.py` | Evidenced |  |
| CAP-057 | Administrator-editable identity map with timekeeper link | `praxis/identity_map.py`, `praxis/identity_routes.py`; `frontend/src/pages/Identities.tsx`; `tests/test_identity_routes.py` | Evidenced |  |
| CAP-058 | A person sees who praxis thinks they are | US-032, CONTRACT-007; `praxis/catalog_routes.py` | Evidenced |  |
| CAP-059 | One deny-by-default decision point with typed reasons | ADR-013 (Proposed); security requirement SEC-003; `praxis/authz.py`; `tests/test_authz.py` | Evidenced |  |
| CAP-060 | Hohfeld per-module grant model in its own database, reached as the person | ADR-050 (Proposed); `praxis/hohfeld_world.py`, `praxis/hohfeld_database.py`; `tests/test_hohfeld_database.py` | Evidenced |  |

### Matters and entitlements

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-061 | Matter taken from the request when it names an entitled matter | FR-17, US-013; `praxis/matters.py`; `tests/test_harness_matter.py` | Evidenced |  |
| CAP-062 | Matter entitlement: team minus ethical walls, fail closed | ADR-013 (Proposed); `praxis/entitlements.py`, `praxis/matter_gate.py`; `tests/test_authz.py` | Evidenced |  |
| CAP-063 | Matter lock: a session keeps its matter once a model has worked under it | ADR-008 (Accepted), FR-16, US-015; `praxis/context_gate.py`, `praxis/scope.py`; `tests/test_context_gate.py`, `tests/test_scope_context.py` | Evidenced |  |
| CAP-064 | Dataset rows governed by Unity Catalog policies on governed tags through one identity table | ADR-107 (Proposed); `praxis/dataset_scope.py`; origin/main head commit subject | Partial | The policy half lives in infrastructure outside this repository and was open at the commit. |
| CAP-065 | Matter close, retention and legal hold | PRD (FR-6 close); no retention module found | Partial | Close is built; retention and legal hold are named in the plan (A.2 table 4) but no module was found. |

### Audit and tracing

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-066 | Audit record: one entry per step and per gate decision, as OpenTelemetry spans | ADR-002 (Accepted), CONTRACT-003, FR-5; `praxis/audit.py`, `praxis/recorder.py`, `praxis/spans.py`; `tests/test_audit.py`, `tests/test_span_contract.py` | Evidenced |  |
| CAP-067 | Trace export joined with the model gateway collector by `traceparent` | ADR-002, ADR-006 (Proposed); `praxis/tracing.py`; `tests/test_tracing_turns.py` | Evidenced | ADR-002 carries a provisional-risk note on the gateway join. |
| CAP-068 | Browser spans reach the collector through the app | ADR-007 (Proposed); `frontend/src/telemetry.ts`; `tests/test_tracing_relay.py` | Evidenced |  |
| CAP-069 | Audit spans name the client through the matter | ADR-030 (Proposed) | Partial | Implementation not traced in this survey. |
| CAP-070 | Session record the owner reads: model and tool calls with time, tokens, cost and the gateway row | FR-7, US-005, TD-005; `praxis/record.py`; `tests/test_record_turns.py`, `tests/test_record_gateway.py` | Evidenced |  |
| CAP-071 | Plugin audit and telemetry registry | `praxis/plugin_audit.py`, `praxis/plugin_telemetry.py`; `tests/test_plugin_audit.py` | Evidenced |  |
| CAP-072 | Report of what Unity Catalog enforces on the attachment chunk table | ADR-033 key point 10; `praxis/uc_audit.py`; `tests/test_uc_audit.py` | Evidenced |  |

### Artifacts

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-073 | A harness-held, versioned artifact the model writes and revises through tools, read beside the transcript | ADR-051 (Proposed), CONTRACT-012, FR-33, FR-34, US-045, US-046; `praxis/artifacts.py`, `praxis/artifact_tools.py`, `praxis/postgres_artifacts.py`; `tests/test_artifacts.py` | Evidenced |  |
| CAP-074 | An artifact saved as a PDF | `praxis/markdown_pdf.py`, `praxis/pdf_style.py`; `tests/test_artifact_pdf_route.py` | Evidenced |  |
| CAP-075 | PDF viewer with stored highlights and annotations | ADR-097; `praxis/pdf_annotations.py`, `frontend/src/pdf/`; migration `0016_pdf_annotations`; `tests/test_pdf_annotations.py` | Evidenced |  |

### Firm context on UMF

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-076 | Firm context as UMF's legal pack, unchanged, in a fabricated data plugin providing `praxis.firm-context@1` | ADR-069, ADR-070 (Proposed), praxis FEAT-012; `plugins/legal-firm`; `praxis/firm_context.py`; `tests/test_firm_context_contract.py` | Evidenced | Every row is fabricated (`plugins/legal-firm/README.md`). |
| CAP-077 | Dataset component: a plugin provides governed tables and matter-bound statements | ADR-071 (Proposed); `praxis/dataset_registry.py`, `praxis/data_port.py`, `praxis/data_statement_registry.py`, `praxis/core_data.py`; `tests/test_datasets.py` | Evidenced |  |
| CAP-078 | Legal example tables generated and loaded by a workspace job | ADR-056 (Proposed); `.github/workflows/legal-examples.yml`; `tests/test_legal_examples_job.py` | Evidenced |  |
| CAP-079 | Use-case inventory and catalog page read from Hohfeld | `praxis/inventory.py`, `praxis/inventory_reads.py`, `frontend/src/pages/UseCase.tsx`; `tests/test_inventory_use_cases.py` | Evidenced |  |
| CAP-080 | Hohfeld console for engineer and administrator personas | ADR-050; `praxis/hohfeld_console.py`, `praxis/hohfeld_routes.py`; `tests/test_hohfeld_console.py` | Evidenced |  |
| CAP-081 | Ontology port an app's code reads and writes through | CONTRACT-033 §6, §16; `praxis/ontology_port.py`, `praxis/ontology_reads.py`, `praxis/ontology_writes.py`; `tests/test_ontology_port.py` | Evidenced |  |

### Corpus, attachments and retrieval

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-082 | Attach files to a message; bytes are volume files referenced from the session | ADR-016 (Proposed), FR-19, US-035; `praxis/attachments.py`, `praxis/uploads.py`, `praxis/asset_files.py`, `praxis/volume_files_databricks.py`; `tests/test_attachments.py` | Evidenced |  |
| CAP-083 | Attachment text from the platform parser behind a port | ADR-032 (Proposed), SPIKE-016; `praxis/extract.py`, `praxis/documents/`; `tests/test_extract.py`, `tests/test_parse_pages.py` | Evidenced |  |
| CAP-084 | Attachments chunked, embedded and searched through session tools | ADR-033 (Proposed), US-036; `praxis/chunking.py`, `praxis/chunk_store.py`, `praxis/attachment_tools.py`, `praxis/embeddings.py`; `tests/test_chunk_store.py` | Evidenced |  |
| CAP-085 | Attachment processing as background jobs, with a wait for readiness | `praxis/attachment_jobs.py`, `praxis/attachment_wait.py`; `tests/test_attachment_jobs.py`, `tests/test_attachment_wait.py` | Evidenced |  |
| CAP-086 | Chunk stores: pgvector, Delta plus Vector Search, hybrid keyword search | `praxis/chunk_postgres.py`, `praxis/chunk_databricks.py`; `tests/test_chunk_hybrid.py`, `tests/test_chunk_postgres.py` | Spike-open | Vector Search is unverified live (`plugins/example/README.md`). Blocks the store-of-record decision (gap analysis Q16) and plan C13. |
| CAP-087 | Corpus spec: a recipe-versioned pipeline that reads, embeds and enriches documents | ADR-064 (Proposed), SD-004, CONTRACT-030, CONTRACT-031; `packages/docproc` | Partial | Collection runs offline on saved pages only (`packages/docproc/README.md`). |
| CAP-088 | Firm corpus readable only by the matter team, enforced by the platform | ADR-065 (Proposed); `praxis/corpus.py` | Partial | Platform enforcement depends on infrastructure policies not in this repository. |
| CAP-089 | Document pipeline plugin: administrator sources, download queue, originals volume, retries | ADR-098, ADR-099 (Proposed); `plugins/docproc`; `tests/test_docproc_end_to_end_pg.py` | Partial | Built and tested against embedded PostgreSQL; live collection is not scoped (`plugins/docproc/README.md`). |
| CAP-090 | Matter documents listed and read for a session | `praxis/matter_documents.py`, `servers/matter_documents.py`; `tests/test_matter_documents.py` | Evidenced |  |
| CAP-091 | Plugin search port over vectors | `praxis/plugin_search_port.py`, `praxis/plugin_search_vector.py`; `tests/test_plugin_search_port_pg.py` | Evidenced |  |

### Legal workflow plug-ins

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-092 | `assistant`: default workflow that answers, looks up public information and finds or requests a workflow | `plugins/assistant/plugin.toml` (11 eval cases) | Evidenced |  |
| CAP-093 | `matter-query`: answer a question from one matter's documents | `plugins/matter-query/plugin.toml` (5 eval cases) | Evidenced |  |
| CAP-094 | `precedent-search`: find prior work product like a described clause | `plugins/precedent-search/plugin.toml` (3 eval cases) | Evidenced |  |
| CAP-095 | `nda-review-playbook`: compare an NDA with a playbook, with a clause-risk skill | `plugins/nda-review-playbook/plugin.toml` (3 eval cases), `plugins/nda-review-playbook/skills/clause-risk-rating/SKILL.md` | Evidenced | Runs on a fabricated NDA and sample playbook. |
| CAP-096 | `prebill-review`: work a pre-bill time-entry review queue | `plugins/prebill-review/plugin.toml` (1 eval case); `servers/prebill_demo.py`; `tests/test_prebill_contract.py` | Partial | The online path reads a separately deployed pre-bill application whose contract is outside this repository. |
| CAP-097 | `public-research`: look up public information and read pages | `plugins/public-research/plugin.toml` (1 eval case) | Evidenced |  |
| CAP-098 | `legal-firm-billing`: time booked on one matter | `plugins/legal-firm/src/praxis_legal_firm/workflows/billing/plugin.toml` (2 eval cases) | Evidenced |  |
| CAP-099 | `example`: SDK showcase task board | `plugins/example/README.md` | Evidenced | Local only; unverified on Lakebase and a workspace (its README). |
| CAP-100 | `genie-ask`: ask a business question of a workspace Genie space through MCP | `plugins-hosted/genie-ask/plugin.toml` (3 eval cases) | Partial | Depends on a workspace Genie space and hosted MCP server not in this repository. |
| CAP-101 | `trace-search`: read-only SQL over gateway traces and inference tables | `plugins-hosted/trace-search/plugin.toml` (3 eval cases); `servers/dbsql_demo.py`; `tests/test_dbsql_mcp_declarations.py` | Evidenced |  |
| CAP-102 | `opposing-party-bio`: confirm opposing counsel found in documents, research each on the public web into a sourced profile | praxis FEAT-008; ADR-059..ADR-063 (Proposed); `plugins/opposing-party-bio/plugin.toml` (5 eval cases); `praxis/research.py`, `praxis/research_gate.py`, `praxis/counsel_check.py`; migration `0012_party_research`; `tests/test_research_record.py` | Evidenced |  |
| CAP-103 | Party document written by the harness and saved as a PDF by printing the pane | ADR-062 (Proposed); `praxis/research_pdf.py`; `tests/test_research_pdf.py` | Evidenced |  |

### Court opinion monitoring

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-104 | `court-findings`: chat workflow over the monitor's findings | `plugins/court-findings/plugin.toml` (4 eval cases); `praxis/findings_tools.py` | Evidenced |  |
| CAP-105 | Collection of newly posted decisions, tiered by what each court permits | praxis FEAT-009, ADR-077 (Proposed), SD-003; `praxis/monitor/collector.py`, `praxis/monitor/acquisition.py`; `tests/test_monitor_collector.py` | Partial | Built offline on fabricated data; live paths deferred (praxis feature registry, FEAT-009 status). |
| CAP-106 | A finding is screened by a model and verified by code; evidence is verbatim with its location | ADR-078 (Proposed), CONTRACT-032, FR-55, FR-56; `praxis/monitor/screen.py`, `praxis/monitor/verify.py`; `tests/test_monitor_screen.py` | Partial | Offline on fabricated opinions only. |
| CAP-107 | Counsel from the opinion, optionally from the federal court records service | ADR-079 (Proposed), SPIKE-018, FR-59; `praxis/monitor/counsel.py`; `tests/test_monitor_counsel.py` | Partial | SPIKE-018 is listed as planned in the praxis feature registry. |
| CAP-108 | Findings browse routes and screens over a pinned snapshot on an app-owned volume | ADR-095, ADR-108 (Proposed), FR-57; `praxis/findings_routes.py`, `praxis/findings_volume.py`; `tests/test_findings_routes.py` | Evidenced |  |
| CAP-109 | Subscriptions as structured filters, with email alerts that send each decision once | ADR-075, ADR-076 (Proposed), FR-58; `praxis/subscriptions.py`, `praxis/alerts.py`, `praxis/alert_jobs.py`, `praxis/mail_outbox.py`; `tests/test_subscriptions.py`, `tests/test_alerts.py` | Partial | Live email delivery is not attested at the commit. |
| CAP-110 | Coverage: which courts and windows were and were not collected | FR-60; `praxis/coverage_routes.py`; `tests/test_alert_coverage.py` | Evidenced |  |
| CAP-111 | Review records, assignments, inter-reviewer agreement and a labeled set | TD-018, TD-020; `praxis/review_records.py`, `praxis/assignment_records.py`, `praxis/review_agreement.py`, `praxis/monitor/labeled.py`; `tests/test_review_records.py` | Evidenced |  |
| CAP-112 | Monitor shell app and its control screens | TD-021, TD-026; `praxis/monitor_app.py`, `praxis/monitor_control_routes.py`, `frontend/apps/monitor`; `tests/test_monitor_app.py` | Evidenced |  |

### Jobs and schedules

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-113 | Durable job queue on Lakebase: lease, heartbeat, retry, progress | ADR-036 (Proposed); `praxis/jobs.py`, `praxis/postgres_jobs.py`, `praxis/job_workers.py`; migration `0008_jobs`; `tests/test_jobs.py` | Evidenced |  |
| CAP-114 | Job fairness and job kinds | `praxis/job_fairness.py`, `praxis/job_kinds.py`; `tests/test_job_fairness.py` | Evidenced |  |
| CAP-115 | One scheduler with two drivers: Databricks jobs and an in-app tick | ADR-087 (Part B Accepted), CONTRACT-034; `praxis/schedule_tick.py`, `praxis/schedule_service.py`, `praxis/cron.py`; migration `0013_schedules`; `tests/test_schedule_tick.py` | Evidenced |  |
| CAP-116 | Person-acting schedules with owner confirmation and per-app limits | ADR-087; `praxis/schedule_acting.py`, `praxis/schedule_limits.py`; `frontend/src/pages/Schedules.tsx`; `tests/test_schedule_acting.py` | Evidenced |  |
| CAP-117 | Plugin jobs and requests run as a person through a Postgres `SET ROLE` ladder | ADR-089; `praxis/plugin_job_identity.py`, `praxis/plugin_person_roles.py`; `tests/test_plugin_job_identity.py`, `tests/test_plugin_person_roles.py` | Evidenced |  |
| CAP-118 | Databricks job runs: trigger, watch, and a lineage drift check | CONTRACT-034 §7; `praxis/databricks_jobs.py`, `praxis/plugin_job_runs.py`, `praxis/lineage_drift.py`; `tests/test_lineage_drift.py` | Evidenced |  |
| CAP-119 | Plugin events and event workers | `praxis/plugin_events.py`, `praxis/plugin_event_workers.py`; `tests/test_plugin_events_pg.py` | Evidenced |  |

### Evaluation

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-120 | Graders: tool called, tool denied, cites a document | `praxis/graders.py`; `tests/test_harness_workflows.py` | Evidenced |  |
| CAP-121 | Workflow eval runner over each manifest's `evals.jsonl` suite | FR-13; `praxis/workflow_evals.py` | Evidenced |  |
| CAP-122 | Monitor evaluation bench over a labeled set | `praxis/monitor/evaluate.py`, `praxis/monitor/bench.py`; `tests/test_monitor_evaluate.py` | Evidenced |  |

### Web application and HTTP API

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-123 | HTTP API of FastAPI handlers with a generated schema behind the actor | `praxis/api.py`, `praxis/schema_routes.py`, `praxis/route_deps.py`; `tests/test_api.py` | Evidenced | The gap analysis counts about 102 handlers. |
| CAP-124 | React single-page app with deep links, its own CSP and legacy redirects | ADR-044 (Proposed); `frontend/src/App.tsx`, `frontend/src/legacyRedirects.ts` | Evidenced |  |
| CAP-125 | Component library and theme tokens from a firm design system | ADR-010, ADR-042, ADR-043 (Proposed) | Evidenced |  |
| CAP-126 | In-shell app frames: call/result protocol, host-drawn confirms, downloads | CONTRACT-033, ADR-083 (superseded); `praxis/plugin_screens.py`, `praxis/plugin_mount.py`, `frontend/src/sdk/`; `tests/test_plugin_mount.py` | Evidenced |  |
| CAP-127 | A frontend-only app is a declared script bundle rendered full page in the sandbox | ADR-080 (Proposed), SPIKE-021; `praxis/plugin_views.py` | Partial | Not traced to a test in this survey. |
| CAP-128 | Administration screens: plugin wheels, schedules, identities, dashboards | `frontend/src/pages/PluginWheels.tsx`, `frontend/src/pages/Schedules.tsx`, `frontend/src/pages/Identities.tsx`, `frontend/src/pages/Dashboards.tsx` | Evidenced |  |
| CAP-129 | Uploads and single-use downloads | `praxis/uploads.py`, `praxis/plugin_downloads.py`; `tests/test_plugin_downloads.py` | Evidenced |  |
| CAP-130 | Per-person SQL warehouse choice for plugin statements | FR-52; `praxis/warehouse_choice.py`, `praxis/warehouse_routes.py`; migration `0015_warehouse_choices`; `tests/test_warehouse_choice.py` | Evidenced |  |

### Hosting and deployment

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-131 | Databricks bundle with four targets: `ci-dev`, `ci-preview`, `stable`, `prod` | `databricks.yml` | Evidenced |  |
| CAP-132 | Administrative state on Lakebase; embedded PostgreSQL locally; 17 Alembic revisions | ADR-001 (Accepted), ADR-028 (Accepted), CONTRACT-004; `praxis/database.py`, `praxis/persistence.py`, `praxis/migrations/versions/`; `tests/test_migrations.py` | Evidenced |  |
| CAP-133 | Lakebase password handling and read grants | `praxis/database.py`, `praxis/read_grants.py`; `tests/test_read_grants.py` | Evidenced |  |
| CAP-134 | A release tag deploys the stable app on the Lakebase root; dev and previews on branches | ADR-068; `.github/workflows/preview.yml`, `.github/workflows/preview-sweep.yml`; `tests/test_deploy_preview.py` | Evidenced |  |
| CAP-135 | One typed settings model over layered files; the bundle declares command and settings | ADR-057 (Proposed), ADR-058 (Accepted), ADR-102, CONTRACT-005; `praxis/settings.py`, `praxis/setting_homes.py`; `tests/test_settings.py` | Evidenced |  |
| CAP-136 | Health and readiness routes with model, MCP and database probes | `praxis/readiness.py`, `praxis/health_probes.py`; `tests/test_readiness.py` | Evidenced |  |
| CAP-137 | Build information badge | `praxis/build_info.py`; `tests/test_build_info.py` | Evidenced |  |
| CAP-138 | uv runs from the committed lock; CI builds the SPA and the platform runs no npm | ADR-009, ADR-044 (Proposed); `.github/workflows/ci.yml` | Evidenced |  |
| CAP-139 | Infrastructure grants on what exists before a deploy; the deploy grants on what it creates | ADR-103 | Partial | The pre-deploy half lives in an infrastructure repository outside this one. |
| CAP-140 | An administrator operation may run its own declared warehouse writes as the app | ADR-106 (Proposed); `praxis/admin_admission.py` | Evidenced |  |
| CAP-141 | Architecture views and the guide generated by the HELIX documentor | ADR-104, ADR-105 | Evidenced |  |

### Plugin SDK and platform

| CAP | Capability | praxis evidence | Grade | Notes |
|---|---|---|---|---|
| CAP-142 | A plugin is one spec in one wheel with a manifest of components | ADR-089, praxis FEAT-011, FR-41; `packages/praxis-plugins-sdk` (`spec.py`, `manifest.py`); `tests/test_plugin_sdk_wheel.py` | Evidenced |  |
| CAP-143 | Plugin routes sit behind a gate the plugin cannot bypass | FR-42; `praxis/plugin_gate.py`; `tests/test_plugin_gate.py` | Evidenced |  |
| CAP-144 | A plugin holds no connection, token or credential; it reaches files, search and models only through ports | FR-43, FR-47; `praxis/plugin_ports.py`, `praxis/plugin_platform_ports.py`; `tests/test_plugin_ports.py` | Evidenced |  |
| CAP-145 | Plugin tables declared in UMF in a schema of their own, with NOLOGIN roles | FR-44, ADR-092 (Proposed); `packages/praxis-plugins-sdk/src/praxis_plugins_sdk/umf/` (DDL emitter); `praxis/plugin_schema.py`, `praxis/plugin_lakebase_roles.py`; `tests/test_plugin_schema.py` | Evidenced |  |
| CAP-146 | Plugin operations: one operation serves a route, a chat tool and a bundle step | FR-45; `praxis/plugin_operations.py`, SDK `operation_shapes.py`; `tests/test_plugin_operations.py` | Evidenced |  |
| CAP-147 | Plugin typed settings and secret references the operator sets | FR-46; `praxis/plugin_settings.py`, `praxis/plugin_secrets.py`; `tests/test_plugin_typed_settings.py` | Evidenced |  |
| CAP-148 | Plugin packaging: build, check, digest | `packages/praxis-plugins-sdk/src/praxis_plugins_sdk/packaging/`; `tests/test_plugin_sdk_wheel.py` | Evidenced |  |
| CAP-149 | Plugin wheels load from a Unity Catalog volume, approved by digest, imported only in a sandboxed worker | ADR-090 (Proposed), US-016; `praxis/plugin_wheel_loader.py`, `praxis/plugin_wheel_store.py`; migration `0014_plugin_wheel_adoptions`; `tests/test_plugin_wheel_host.py` | Evidenced |  |
| CAP-150 | Sandboxed per-owner workers, a JSON-RPC broker and warm pools | FR-50, SPIKE-020; `praxis/plugin_process.py`, `praxis/plugin_broker.py`, `praxis/plugin_pools.py`, `praxis/plugin_worker_supervisor.py`; `tests/test_plugin_process_sandbox.py` | Evidenced |  |
| CAP-151 | Plugin direct SQL only by declared permission | ADR-089; `praxis/plugin_direct_sql.py`, `praxis/plugin_permissions.py`; `tests/test_plugin_direct_sql.py` | Evidenced |  |
| CAP-152 | Plugin ontology types and the Unity Catalog grants a plugin needs, with a privilege report | FR-49, FR-53; `praxis/plugin_ontology.py`, `praxis/plugin_uc_grants.py`; `tests/test_plugin_uc_grants.py` | Evidenced |  |
| CAP-153 | Plugin removal | `praxis/plugin_removal.py`, `praxis/plugin_removal_routes.py`; `tests/test_plugin_removal.py` | Evidenced |  |
| CAP-154 | First-party plugin ships as a wheel the deploy builds and pins | ADR-094 (Proposed); `tests/test_ship_plugins.py` | Evidenced |  |
| CAP-155 | Local dev host that runs one plugin on the real host with embedded PostgreSQL | ADR-091; `packages/praxis-host-dev/README.md`; `tests/test_dev_host_lifecycle.py` | Evidenced | Not published; runs only beside a praxis checkout (its README). |
| CAP-156 | SDK command line: scaffold, check, build, test, generated documentation | FR-51; SDK `cli.py`, `dev_cli.py`, `docs_generated.py`; `tests/test_developer_workflow.py` | Evidenced |  |

## Totals

Tallied from the 156 rows above in this revision.

| Grade | Count | Share |
|-------|-------|-------|
| Evidenced | 137 | 88 % |
| Partial | 17 | 11 % |
| Aspirational | 1 | 1 % |
| Assumed | 0 | 0 % |
| Spike-open | 1 | 1 % |
| **Total** | **156** | 100 % |

**1 of 156 entries have no evidence they exist.** That is the 1 Aspirational row.
No row is Assumed. 17 rows are Partial and 1 is Spike-open. In those rows the capability
exists, but a fact that shapes the design is missing: a live path, an external dependency, or a
module this survey did not trace. Every Evidenced row rests on code and record names at one
commit, **not on a test run**. The commit's own CI record was not read.

## Open Questions

| # | Question | Blocks | Owner |
|---|----------|--------|-------|
| 1 | Which praxis workflows are in scope for parity, and which are dropped? Candidates are `prebill-review` (CAP-096), `genie-ask` (CAP-100), `trace-search` (CAP-101), `example` (CAP-099) and the court monitor (CAP-104..112). | Parity stages in SD-001; FEAT-012 and FEAT-014 scope | Erik LaBianca |
| 2 | Do praxis's test suites pass at 9ac842eb? Is there a CI run record for that commit? | Treating Evidenced rows as run-attested | Erik LaBianca |
| 3 | Does every production model-tier call run as the person (ADR-012 is Proposed)? | CAP-022; FEAT-005 acceptance | Erik LaBianca |
| 4 | Which chunk store is the store of record: Delta plus Vector Search, or pgvector? Has Vector Search run live? | CAP-086; FEAT-011 design; plan decision C13 | Erik LaBianca |
| 5 | Do the court monitor's live collection, counsel lookup and email delivery run anywhere, or only offline? | CAP-105, CAP-106, CAP-107, CAP-109; FEAT-014 parity stage | Erik LaBianca |
| 6 | Is matter retention or legal hold implemented anywhere (for example in infrastructure), or is it only named? | CAP-065; FEAT-002 | Erik LaBianca |
| 7 | Which session facts survive a workflow switch (FR-22)? | CAP-011; the FEAT-001 data model | Erik LaBianca |
| 8 | What is the contract of the external pre-bill application that `prebill-review` reads online? | CAP-096 | Erik LaBianca |
| 9 | Is dictation (FR-20) still wanted? | CAP-015 | Erik LaBianca |
