"""Thin wrapper over the Claude API: one structured (JSON-schema) call per step.

Copied from services/engine/engine/llm.py so the two services deploy separately.
Keep the two in step when changing the model, pricing or call options."""
from __future__ import annotations

import json
import os
from typing import Any, Protocol

MODEL = os.environ.get("JUDGINGLY_MODEL", "claude-opus-5-5")

# USD per million tokens (Claude API list price, Dec 2026). Used for quotes.
PRICES = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-fable-5-2": (8.00, 40.00),
    "claude-haiku-5-5": (0.10, 0.50),
}


class LLM(Protocol):
    model: str

    def structured(self, system: str, content: list[dict], schema: dict, effort: str = "high",
                   max_tokens: int = 64000) -> dict[str, Any]: ...

    def count_tokens(self, system: str, content: list[dict]) -> int | None: ...


class RefusedError(RuntimeError):
    pass


class ClaudeLLM:
    """Real Claude client. Needs ANTHROPIC_API_KEY or an `ant auth login` profile."""

    def __init__(self, model: str = MODEL):
        import anthropic  # imported here so tests run without credentials
        self.client = anthropic.Anthropic()
        self.model = model

    def structured(self, system, content, schema, effort="high", max_tokens=64000):
        # Streaming because decisions can be long; server-side fallback in case
        # a safety classifier declines (e.g. a dispute involving weapons or drugs).
        with self.client.beta.messages.stream(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": content}],
            thinking={"type": "adaptive"},
            output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as stream:
            msg = stream.get_final_message()
        if msg.stop_reason == "refusal":
            raise RefusedError(getattr(msg, "stop_details", None))
        if msg.stop_reason == "max_tokens":
            raise RuntimeError("Output hit max_tokens; raise the limit or split the step")
        text = next(b.text for b in msg.content if b.type == "text")
        return json.loads(text)

    def count_tokens(self, system, content):
        try:
            r = self.client.messages.count_tokens(model=self.model, system=system,
                                                  messages=[{"role": "user", "content": content}])
            return r.input_tokens
        except Exception:  # no credentials or offline: caller falls back to heuristic
            return None


def schema_of(model_cls, drop: tuple[str, ...] = ()) -> dict:
    """JSON schema for structured outputs: inline $defs, strict objects.
    LLM-facing models must not use dict fields (use a list of small models)."""
    raw = model_cls.model_json_schema()
    defs = raw.pop("$defs", {})

    def fix(node):
        if isinstance(node, dict):
            if "$ref" in node:
                return fix(dict(defs[node["$ref"].split("/")[-1]]))
            node = {k: fix(v) for k, v in node.items() if k not in ("title", "default", "format")}
            if node.get("type") == "object" and "properties" in node:
                node["properties"] = {k: v for k, v in node["properties"].items() if k not in drop}
                node["required"] = list(node["properties"])
                node["additionalProperties"] = False
            return node
        if isinstance(node, list):
            return [fix(x) for x in node]
        return node

    return fix(raw)

