"""An open model behind an OpenAI-compatible server: the fine-tuned model on vLLM (M7, ADR-0033).

- The same prompt as Azure OpenAI (`prompt.chat_messages`), answered in the same schema. vLLM
  enforces the JSON schema while it generates (structured outputs); Pydantic checks it again here.
- Chat Completions, not the Responses API: it is the endpoint vLLM documents for images and schemas.
- The server's API key goes in the Authorization header (the SDK), never into a URL or the body.
- A server scaled to zero answers 502/503 while it wakes: that is transient, the worker retries.
"""

import hashlib
import json
import time
from typing import Any

import openai
from openai.lib._pydantic import to_strict_json_schema
from pydantic import ValidationError

from belegfluss.extraction import (
    Extraction,
    ExtractionFailedError,
    ExtractorUnavailableError,
    prompt,
)
from belegfluss.extraction.prepare import PDF_MAX_SIDE, PDF_SCALE, PHOTO_MAX_SIDE, Prepared
from belegfluss.extraction.schema import ExtractedInvoice

MAX_OUTPUT_TOKENS = 4000
REQUEST_TIMEOUT_SECONDS = 120
MAX_RETRIES = 2
SCHEMA = to_strict_json_schema(ExtractedInvoice)


def prompt_fingerprint(model: str, max_pages: int) -> str:
    """Like the Azure fingerprint: `model` names the weights, e.g. "<repo>@<revision>"."""
    parts = {
        "instructions": prompt.INSTRUCTIONS,
        "schema": SCHEMA,
        "model": model,
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "max_pages": max_pages,
        "max_text_chars": prompt.MAX_TEXT_CHARS,
        "image": [PDF_SCALE, PDF_MAX_SIDE, PHOTO_MAX_SIDE],
    }
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


class OpenModelExtractor:
    def __init__(self, base_url: str, model: str, api_key: str, client: Any = None) -> None:
        self._model = model
        if client is None:
            client = openai.OpenAI(
                base_url=f"{base_url.rstrip('/')}/v1",
                api_key=api_key,
                timeout=REQUEST_TIMEOUT_SECONDS,
                max_retries=MAX_RETRIES,
            )
        self._client = client

    def request(self, prepared: Prepared) -> dict[str, Any]:
        """The request sent to the server (separate, so tests can check it without a network)."""
        return {
            "model": self._model,
            "messages": prompt.chat_messages(prepared),
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "ExtractedInvoice", "schema": SCHEMA, "strict": True},
            },
            "max_tokens": MAX_OUTPUT_TOKENS,
            "temperature": 0,
        }

    def extract(self, prepared: Prepared) -> Extraction:
        started = time.perf_counter()
        try:
            response = self._client.chat.completions.create(**self.request(prepared))
        except (
            openai.APIConnectionError,
            openai.RateLimitError,
            openai.InternalServerError,
        ) as exc:
            raise ExtractorUnavailableError(type(exc).__name__) from exc
        except openai.APIStatusError as exc:
            if exc.status_code in (408, 409, 429) or exc.status_code >= 500:
                raise ExtractorUnavailableError(f"HTTP {exc.status_code}") from exc
            raise ExtractionFailedError("BF-AI-FAILED") from exc
        choice = response.choices[0]
        if choice.finish_reason != "stop" or not choice.message.content:
            raise ExtractionFailedError("BF-AI-FAILED")  # cut off by the token limit, or empty
        try:
            invoice = ExtractedInvoice.model_validate_json(choice.message.content)
        except ValidationError as exc:
            raise ExtractionFailedError("BF-AI-FAILED") from exc
        usage = response.usage
        return Extraction(
            invoice=invoice,
            model=str(getattr(response, "model", None) or self._model),
            input_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            output_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
            seconds=round(time.perf_counter() - started, 2),
        )
