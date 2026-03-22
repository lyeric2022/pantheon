from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Protocol

import httpx

from pantheon_lab.tools import TOOL_SPECS

# Presets: only defaults for base URL and model — keys always from env / args, never embedded.
_CHAT_COMPLETIONS_SUFFIX = "/chat/completions"

_PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        # GPT-5.4 line: mini = fast capable; nano = cheaper (see platform.openai.com/docs/models)
        "model_default": "gpt-5.4-mini",
    },
    "google": {
        # Gemini via OpenAI-compatible HTTP API (same request shape as this client).
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        # 2.0 Flash is deprecated; 3 Flash preview is current frontier Flash (override with LLM_MODEL).
        "model_default": "gemini-3-flash-preview",
    },
}


class LLMClient(Protocol):
    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]: ...


def _strip_trailing_slash(url: str) -> str:
    return url.rstrip("/")


def _google_retry_seconds_hint(text: str) -> str:
    m = re.search(r"Please retry in ([\d.]+)s", text or "")
    if m:
        return f" API response suggests waiting ~{m.group(1)}s before the next request."
    return ""


def _http_error_code_from_body(text: str) -> str | None:
    """Best-effort parse of OpenAI-style {\"error\": {\"code\": ...}}."""
    if not text or not text.lstrip().startswith("{"):
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    err = data.get("error")
    if isinstance(err, dict):
        code = err.get("code")
        return str(code) if code else None
    return None


def resolve_api_key(explicit: str | None = None, provider: str | None = None) -> str:
    """
    Resolve API key from explicit arg or env.

    When `provider` is ``openai`` or ``google``, only env keys appropriate for that
    provider are considered. Provider-specific vars are tried **before** ``LLM_API_KEY`` so a
    stale shell ``export LLM_API_KEY=sk-...`` does not override ``GOOGLE_API_KEY`` for Gemini.
    """
    if explicit:
        return explicit.strip()
    prov = (provider or "").strip().lower()
    if prov == "google":
        for key in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "LLM_API_KEY"):
            v = os.environ.get(key, "").strip()
            if v:
                return v
        return ""
    if prov == "openai":
        for key in ("OPENAI_API_KEY", "LLM_API_KEY"):
            v = os.environ.get(key, "").strip()
            if v:
                return v
        return ""
    for key in (
        "LLM_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
    ):
        v = os.environ.get(key, "").strip()
        if v:
            return v
    return ""


def resolve_chat_config(
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    provider: str | None = None,
) -> tuple[str, str, str]:
    """
    Return (api_key, base_url_without_suffix, model).

    base_url is the origin + prefix *before* /chat/completions (e.g. .../v1 or .../openai).
    Resolution: LLM_BASE_URL env > provider preset > error.
    Provider: LLM_PROVIDER env or `provider` arg (e.g. openai, google).
    """
    prov = (provider or os.environ.get("LLM_PROVIDER", "")).strip().lower()
    key = resolve_api_key(
        api_key,
        provider=prov if prov in _PROVIDER_PRESETS else None,
    )
    if not key:
        if prov == "google":
            raise ValueError(
                "No Google API key. Set GOOGLE_API_KEY or GEMINI_API_KEY or LLM_API_KEY "
                "(create a key at https://aistudio.google.com/apikey )."
            )
        if prov == "openai":
            raise ValueError("No OpenAI API key. Set OPENAI_API_KEY or LLM_API_KEY.")
        raise ValueError(
            "No API key found. Set LLM_API_KEY (or GOOGLE_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY)."
        )
    url = (base_url or os.environ.get("LLM_BASE_URL", "")).strip()
    mdl = (model or os.environ.get("LLM_MODEL", "")).strip()

    if url:
        base = _strip_trailing_slash(url)
        if base.endswith("/chat/completions"):
            base = base[: -len(_CHAT_COMPLETIONS_SUFFIX)]
        if not mdl:
            if prov in _PROVIDER_PRESETS:
                mdl = _PROVIDER_PRESETS[prov]["model_default"]
            else:
                raise ValueError(
                    "Set LLM_MODEL when using LLM_BASE_URL without LLM_PROVIDER "
                    f"({', '.join(sorted(_PROVIDER_PRESETS))})."
                )
    elif prov in _PROVIDER_PRESETS:
        base = _PROVIDER_PRESETS[prov]["base_url"]
        if not mdl:
            mdl = _PROVIDER_PRESETS[prov]["model_default"]
    elif prov:
        raise ValueError(
            f"Unknown LLM_PROVIDER={prov!r}. Use one of: {', '.join(sorted(_PROVIDER_PRESETS))}, "
            "or set LLM_BASE_URL to your chat-completions base."
        )
    else:
        raise ValueError(
            "Set LLM_BASE_URL to the API prefix before /chat/completions "
            "(e.g. your gateway’s /v1 equivalent), or set LLM_PROVIDER to "
            + ", ".join(sorted(_PROVIDER_PRESETS))
            + "."
        )

    if not mdl:
        raise ValueError("LLM_MODEL is empty; set it explicitly for your endpoint.")

    return key, base, mdl


class ChatCompletionsClient:
    """
    HTTP client for OpenAI-style POST .../chat/completions.
    Works with OpenAI, Gemini (Google AI OpenAI-compat), and other compatible gateways.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
    ) -> None:
        self.api_key = api_key
        self.base_url = _strip_trailing_slash(base_url)
        self.model = model

    @classmethod
    def from_env(
        cls,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        provider: str | None = None,
    ) -> ChatCompletionsClient:
        k, b, m = resolve_chat_config(
            api_key=api_key,
            base_url=base_url,
            model=model,
            provider=provider,
        )
        return cls(k, b, m)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}{_CHAT_COMPLETIONS_SUFFIX}"
        max_attempts = 3
        last: httpx.Response | None = None
        with httpx.Client(timeout=120.0) as client:
            for attempt in range(max_attempts):
                r = client.post(url, headers=headers, json=payload)
                last = r
                if r.status_code == 200:
                    return r.json()
                if r.status_code == 429:
                    err_code = _http_error_code_from_body(r.text or "")
                    if err_code == "insufficient_quota":
                        snippet = (r.text or "")[:500]
                        raise RuntimeError(
                            f"HTTP 429 insufficient_quota from {url} (model={self.model!r}). "
                            "Your API key is accepted, but this account has no usable billing/credits for "
                            "chat completions — add payment method or credits at platform.openai.com/settings/organization/billing "
                            "(or use a different org's key). Retrying will not help. "
                            f"Body: {snippet!r}"
                        ) from None
                    if attempt < max_attempts - 1:
                        ra = r.headers.get("Retry-After")
                        try:
                            wait = min(90, max(2, int(float(ra)))) if ra else 3 + attempt * 6
                        except (TypeError, ValueError):
                            wait = 3 + attempt * 6
                        time.sleep(wait)
                        continue
                try:
                    r.raise_for_status()
                except httpx.HTTPStatusError as exc:
                    if r.status_code == 429:
                        snippet = (r.text or "")[:800]
                        hint = (
                            f"HTTP 429 from {url} (model={self.model!r}). "
                            "Rate limited — wait and retry, check usage limits (OpenAI: platform.openai.com, "
                            "Google: AI Studio), try a smaller model, or switch LLM_PROVIDER."
                        )
                        if "generativelanguage.googleapis.com" in url and (
                            "free_tier" in snippet
                            or "RESOURCE_EXHAUSTED" in snippet
                            or "generate_content_free_tier" in snippet
                        ):
                            hint += (
                                " **Gemini free tier:** short windows (often ~20 requests per minute per model "
                                "family) — you hit the cap. Wait for reset, try `LLM_MODEL=gemini-2.5-flash` "
                                "in `.env` for a different bucket, or add billing / higher limits "
                                "(https://ai.google.dev/gemini-api/docs/rate-limits)."
                            )
                        hint += _google_retry_seconds_hint(snippet)
                        hint += f" Body: {snippet!r}"
                        raise RuntimeError(hint) from exc
                    if r.status_code == 400:
                        snippet = (r.text or "")[:2000]
                        hint = (
                            f"HTTP 400 from {url} (model={self.model!r}). "
                            "Bad request — check message/tool payload for this provider. "
                        )
                        if "generativelanguage.googleapis.com" in url and "thought_signature" in snippet:
                            hint += (
                                "Gemini 3 requires preserving assistant tool_calls exactly as returned "
                                "(including vendor fields); do not strip extra_content before the next turn. "
                            )
                        if "API_KEY_INVALID" in snippet or "API key not valid" in snippet:
                            hint += (
                                "Google rejected the API key — fix GOOGLE_API_KEY in the repo `.env`, "
                                "remove stale keys from `~/.env` if you start the UI from $HOME, rotate the key "
                                "in AI Studio if it was leaked, and restart `pantheon-lab ui`. "
                            )
                        hint += f"Body: {snippet!r}"
                        raise RuntimeError(hint) from exc
                    raise
                return r.json()
        raise RuntimeError(f"Unexpected LLM HTTP state: {last!r}")


def message_from_completion(data: dict[str, Any]) -> dict[str, Any]:
    choice = data["choices"][0]
    return choice["message"]


def summarize_tool_calls(message: dict[str, Any]) -> list[dict[str, Any]]:
    raw = message.get("tool_calls") or []
    out: list[dict[str, Any]] = []
    for tc in raw:
        fn = tc.get("function") or {}
        name = fn.get("name", "")
        args_raw = fn.get("arguments") or "{}"
        try:
            args = json.loads(args_raw) if isinstance(args_raw, str) else args_raw
        except json.JSONDecodeError:
            args = {}
        out.append({"id": tc.get("id", ""), "name": name, "arguments": args})
    return out


def tools_for_request() -> list[dict[str, Any]]:
    return TOOL_SPECS


# Backwards compatibility for imports
OpenAICompatibleClient = ChatCompletionsClient
