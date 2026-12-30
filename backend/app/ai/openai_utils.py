"""Shared OpenAI request options for standard and reasoning models."""

from typing import Any, Dict, List, Optional


def create_chat_completion(
    client: Any,
    model: str,
    messages: List[Dict[str, str]],
    max_output_tokens: int,
    temperature: Optional[float] = 0.2,
) -> Any:
    """Call Chat Completions with parameters supported by the selected model."""
    reasoning_model = model.lower().startswith(("gpt-5", "gpt-6", "o1", "o3", "o4"))
    options: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_completion_tokens": max_output_tokens,
    }
    if reasoning_model:
        options["reasoning_effort"] = "low"
    elif temperature is not None:
        options["temperature"] = temperature
    return client.chat.completions.create(**options)
