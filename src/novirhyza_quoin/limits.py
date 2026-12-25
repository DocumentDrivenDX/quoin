"""How large a turn, its context and its model calls may get, on every host."""

from __future__ import annotations

from batten.tether import AgentBindingConfig
from tether.client import (
    ClientLimits,
    ContextConfig,
    ExecutionLimits,
    ModelExecutionLimits,
    ModelLimits,
    ModelRequest,
    TokenEstimate,
)

from .workflows import ALIAS, MAX_OUTPUT_TOKENS

HOOK_SECONDS = 10.0
# Tether reads a whole turn at once, with every permission check in it. Fifteen steps of
# company research made about 1,000 entries, which is its default limit. A host's agent store
# must allow as many. The Databricks host takes the number from the agent binding's
# `client_limits.max_lookup_entries` (batten allows 100 to 10,000, and 2,000 when it is not set,
# but a binding that sets it, as `agent_binding` does, replaces that).
TURN_ENTRIES = 5_000
DEFAULT_TURN_ENTRIES = 1_000
RESEARCH_TURN_ENTRIES = 2_000  # a release with company-research


class Estimator:
    """About four characters a token. It errs by some tens of percent, so keep the context
    window below well under the model's own."""

    async def estimate(self, request: ModelRequest) -> TokenEstimate:
        return TokenEstimate(
            tokens=len(request.model_dump_json()) // 4 + 1,
            method="characters",
            revision="1",
            quality="approximate",
        )


def model_limits(seconds: float) -> ModelExecutionLimits:
    """`seconds` is the time one model call may take."""
    return ModelExecutionLimits(
        max_response_bytes=131_072,
        max_tool_argument_bytes=65_536,  # a whole research draft
        max_attempts=1,
        request_timeout_seconds=seconds,
        max_retry_delay_seconds=1,
    )


def agent_binding(
    model: str, *, model_seconds: float, turn_entries: int
) -> AgentBindingConfig:
    """Tether's limits for the model that answers as `assistant`."""
    window = ModelLimits(
        profile_id=model,
        revision="1",
        context_window_tokens=100_000,
        output_tokens=MAX_OUTPUT_TOKENS,
        safety_margin_tokens=1024,
    )
    return AgentBindingConfig(
        context=ContextConfig(limits={ALIAS: window}),
        estimator=Estimator(),
        # A closed page keeps its place until Tether's next heartbeat, so leave room for reloads.
        client_limits=ClientLimits(max_followers=64, max_lookup_entries=turn_entries),
        model_limits=model_limits(model_seconds),
        execution_limits=ExecutionLimits(hook_timeout_seconds=HOOK_SECONDS + 5),
        fact_timeout_seconds=HOOK_SECONDS,
    )
