---
ddx:
  id: FEAT-008
  type: feature-specification
  activity: frame
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: quoin.inventory.praxis
      kind: informed_by
    - id: quoin.product-vision
      kind: informed_by
---

# FEAT-008: MCP tool sources and sandboxed workers

**Status**: Draft. Deferred: MCP waits for Tether (BFR-06, owner 2026-12-14). Until then every
tool is a batten operation (FEAT-007).
**Feature ID**: FEAT-008
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: MCP tool sources and sandboxed workers
**Covered PRD Requirements**: FR-46–50
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Tools can come from MCP servers: operator-listed remote or hosted servers, and servers
a plug-in brings. Their tools take the same gates as built-in tools. Third-party code
runs only in sandboxed workers without host credentials.

## Ideal Future State

An operator adds a workspace-hosted search server to reviewed settings. An analyst's
call to it runs as them. A plug-in's own tool server runs in a worker that has no host
credentials and reaches only the hosts it declared.

## Problem Statement

- **Current situation**: praxis has its own MCP client and adapter, a namespace
  sandbox, and a plugin process and broker.
- **Pain points**: batten has no MCP client and no worker transport; praxis's are not
  shared.
- **Desired outcome**: batten's MCP client half and worker transport.

## Traceability

- praxis FEAT-002 (Plug-in tool servers); praxis ADR-023 (MCP tool adapter), ADR-024
  (tool allowlist), ADR-034 (plug-in tool servers), ADR-039 (workspace-hosted servers);
  praxis SPIKE-013 (sandbox in an Apps container).
- praxis modules: `mcp.py`, `mcp_client.py`, `mcp_adapter.py`, `server_sandbox.py`,
  `plugin_process.py`, `plugin_broker.py` (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: MCP client binding (BFR-06, deferred until Tether has MCP), worker transport and warm pools (batten ROADMAP (worker transport),
  ROADMAP (worker transport)), egress and credentials.
- **Tether mechanism**: tool provider interface (Tether has no MCP client yet).
- **Quoin policy and content**: the server list, which tools are enabled, per-server
  identity mode.

## Requirements

- **MCP-01**: Server tools must take the same validation, authorization, engagement and
  audit gates as built-in tools. (FR-46)
- **MCP-02**: Only servers in reviewed settings may connect. (FR-46)
- **MCP-03**: Workspace-hosted servers must be called with the person's credential.
  (FR-47)
- **MCP-04**: A plug-in's server must run in a worker with no host credentials and
  only declared network access. (FR-48)
- **MCP-05**: Admitted third-party code must never run in the host process. (FR-49)
- **MCP-06**: A server failure must yield a typed tool error; the turn continues.
  (FR-50)

### Non-Functional Requirements

- **Security**: Worker network denial is tested with a negative control.

## User Stories

None yet.

## Acceptance Criteria

- A server tool call produces the same audit fields as a built-in tool.
- A worker attempting an undeclared host is refused.
- Killing a server mid-call yields a typed error and a completed turn.

## Edge Cases and Error Handling

- **Server advertises a tool name colliding with a built-in**: refused at connect.

## Constraints and Assumptions

- Out of the prototype (plan B.1).

## Dependencies

- **Other features**: FEAT-007, FEAT-015 (warm pools share job limits).
- **External**: BFR-06 (deferred), batten ROADMAP (worker transport).

## Out of Scope

- Exposing Quoin as an MCP server.

## Open Questions

- Is `batten.mcp` a client, a server or both (gap analysis Q6)? Owner.
