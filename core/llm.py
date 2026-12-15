"""
Thin LLM client. Supports two providers, chosen by LLM_PROVIDER in .env:

- claude:   official Anthropic SDK (`anthropic`).
- deepseek: DeepSeek's OpenAI-compatible API via the `openai` SDK.

Model names come from .env so a model rename never needs a code change.
Both providers expose the same `chat_json(system, user)` function.
"""
import json
import re
import threading

from core import config

_client = None
_client_lock = threading.Lock()  # resumes are scored from several threads at once

# Appended to every system prompt for Claude so the reply is a bare JSON object.
_JSON_RULE = ("\n\nRespond with a single valid JSON object only: no markdown fences, "
              "no text before or after it.")


def get_client():
    with _client_lock:
        return _get_client_locked()


def _get_client_locked():
    global _client
    if _client is None:
        if config.OFFLINE_MODE:
            raise RuntimeError(f"{config.LLM_KEY_NAME} is not set (offline mode).")
        if config.LLM_PROVIDER == "claude":
            import anthropic
            _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY, timeout=180.0)
        else:
            from openai import OpenAI
            _client = OpenAI(api_key=config.DEEPSEEK_API_KEY,
                             base_url=config.DEEPSEEK_BASE_URL, timeout=90.0)
    return _client


def chat_json(system: str, user: str, temperature: float = 0.0) -> dict:
    """Ask the model for a JSON object and return it parsed.

    `temperature` is used for DeepSeek only. Current Claude models reject
    non-default sampling settings, so Claude requests leave it out."""
    if config.LLM_PROVIDER == "claude":
        return _claude_json(system, user)
    return _deepseek_json(system, user, temperature)


def _claude_json(system: str, user: str) -> dict:
    client = get_client()
    # Server-side fallbacks: if the model declines on safety grounds, the API
    # retries the same request on a suitable fallback model inside this call.
    resp = client.beta.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=16000,
        system=system + _JSON_RULE,
        messages=[{"role": "user", "content": user}],
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this request.")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Claude's reply was cut off (max_tokens reached).")
    text = "".join(b.text for b in resp.content if b.type == "text")
    return parse_json(text)


def _deepseek_json(system: str, user: str, temperature: float) -> dict:
    from openai import BadRequestError

    client = get_client()
    kwargs = dict(
        model=config.DEEPSEEK_MODEL,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        temperature=temperature,
        extra_body={"thinking": {"type": "disabled"}},
    )
    try:
        resp = client.chat.completions.create(response_format={"type": "json_object"}, **kwargs)
    except BadRequestError:
        # Older/other models may not accept JSON mode; fall back to plain text.
        resp = client.chat.completions.create(**kwargs)
    return parse_json(resp.choices[0].message.content or "")


def parse_json(text: str) -> dict:
    """Parse JSON even if the model wrapped it in ```json fences or extra text."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            return json.loads(m.group(0))
        raise ValueError(f"Model did not return JSON: {text[:200]}")
