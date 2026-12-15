"""
LLM layer, built on LangChain.

- `get_chat_model()` returns a LangChain chat model for the provider chosen by
  LLM_PROVIDER in .env (Claude via langchain-anthropic, DeepSeek via
  langchain-deepseek). Nothing else in the app knows which provider is used.
- `structured_chain(system_prompt, Schema)` returns a runnable chain:

      prompt | model.with_structured_output(Schema)      (primary)
        .with_fallbacks([prompt | model | text -> lenient JSON parse -> Schema])

  The primary path uses the provider's native structured output
  (Claude: method="json_schema"; DeepSeek: method="json_mode"). If that fails
  (unsupported feature, malformed reply), the fallback asks for plain text and
  parses JSON leniently, still validating against the same Pydantic schema.

Note: Claude Sonnet 5.5 rejects forced tool use and custom temperature, so the
Claude path deliberately avoids method="function_calling" and never sets temperature.
"""
import json
import re
import threading

from langchain_core.messages import SystemMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda
from pydantic import BaseModel

from core import config

_lock = threading.Lock()  # resumes are scored from several threads at once
_models: dict = {}
_chains: dict = {}


def get_chat_model(temperature: float = 0.0):
    """LangChain chat model for the configured provider (cached)."""
    if config.OFFLINE_MODE:
        raise RuntimeError(f"{config.LLM_KEY_NAME} is not set (offline mode).")
    key = (config.LLM_PROVIDER, temperature)
    with _lock:
        if key not in _models:
            if config.LLM_PROVIDER == "claude":
                from langchain_anthropic import ChatAnthropic

                _models[key] = ChatAnthropic(model=config.CLAUDE_MODEL,
                                             api_key=config.ANTHROPIC_API_KEY,
                                             max_tokens=16000, timeout=180, max_retries=3)
            else:
                from langchain_deepseek import ChatDeepSeek

                _models[key] = ChatDeepSeek(model=config.DEEPSEEK_MODEL,
                                            api_key=config.DEEPSEEK_API_KEY,
                                            api_base=config.DEEPSEEK_BASE_URL,
                                            temperature=temperature, timeout=90, max_retries=3,
                                            extra_body={"thinking": {"type": "disabled"}})
        return _models[key]


def structured_chain(system_prompt: str, schema: type[BaseModel],
                     temperature: float = 0.0) -> Runnable:
    """Chain that takes {"input": str} and returns a validated `schema` instance."""
    key = (config.LLM_PROVIDER, system_prompt, schema, temperature)
    with _lock:
        if key in _chains:
            return _chains[key]
    model = get_chat_model(temperature)
    # SystemMessage (not a template string) so the JSON braces in the prompt aren't
    # treated as template variables.
    prompt = ChatPromptTemplate.from_messages([SystemMessage(content=system_prompt),
                                               ("human", "{input}")])
    method = "json_schema" if config.LLM_PROVIDER == "claude" else "json_mode"
    fallback = (prompt | model | StrOutputParser()
                | RunnableLambda(lambda text: schema.model_validate(parse_json(text))))
    try:
        primary = prompt | model.with_structured_output(schema, method=method)
        chain = primary.with_fallbacks([fallback])
    except (NotImplementedError, ValueError):  # model without native structured output
        chain = fallback
    with _lock:
        _chains[key] = chain
    return chain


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
