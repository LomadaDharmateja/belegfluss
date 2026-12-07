"""The open model behind an OpenAI-compatible server (vLLM, M7), without a network."""

from typing import Any

import httpx2
import openai
import pytest

from belegfluss.extraction import ExtractionFailedError, ExtractorUnavailableError, prompt
from belegfluss.extraction.open_model import OpenModelExtractor, prompt_fingerprint
from belegfluss.extraction.prepare import Prepared
from tests.ai_answers import good_answer

PREPARED = Prepared(
    images=[("image/png", b"\x89PNG..."), ("image/png", b"\x89PNG2")],
    text="x" * (prompt.MAX_TEXT_CHARS + 500),
    pages=2,
)


class _Message:
    def __init__(self, content: str | None) -> None:
        self.content = content


class _Choice:
    def __init__(self, content: str | None, finish_reason: str) -> None:
        self.message = _Message(content)
        self.finish_reason = finish_reason


class _Usage:
    prompt_tokens = 3100
    completion_tokens = 450


class _Response:
    def __init__(self, content: str | None, finish_reason: str = "stop") -> None:
        self.choices = [_Choice(content, finish_reason)]
        self.usage = _Usage()
        self.model = "belegfluss-invoice"


class _Completions:
    def __init__(self, outcome: Any) -> None:
        self.outcome = outcome
        self.kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


class _Client:
    def __init__(self, outcome: Any) -> None:
        self.chat = type("Chat", (), {})()
        self.chat.completions = _Completions(outcome)


def _extractor(outcome: Any) -> tuple[OpenModelExtractor, _Client]:
    client = _Client(outcome)
    extractor = OpenModelExtractor("https://gpu.example", "belegfluss-invoice", "k", client=client)
    return extractor, client


def test_the_request_is_the_shared_prompt_with_a_strict_schema_and_no_tools() -> None:
    extractor, client = _extractor(_Response(good_answer().model_dump_json()))
    extraction = extractor.extract(PREPARED)
    sent = client.chat.completions.kwargs
    assert sent["model"] == "belegfluss-invoice"
    assert sent["messages"] == prompt.chat_messages(PREPARED)
    assert sent["messages"][0]["content"] == prompt.INSTRUCTIONS
    user = sent["messages"][1]["content"]
    assert user[0]["type"] == "text" and len(user[0]["text"]) < prompt.MAX_TEXT_CHARS + 100
    assert [part["type"] for part in user[1:]] == ["image_url", "image_url"]
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["response_format"]["json_schema"]["strict"] is True
    assert sent["temperature"] == 0
    assert "tools" not in sent
    assert extraction.invoice == good_answer()
    assert (extraction.input_tokens, extraction.output_tokens) == (3100, 450)


def test_the_key_is_never_part_of_the_request_body() -> None:
    extractor, client = _extractor(_Response(good_answer().model_dump_json()))
    extractor.extract(PREPARED)
    assert "k" not in client.chat.completions.kwargs
    assert "api_key" not in client.chat.completions.kwargs


def test_a_server_that_is_starting_or_overloaded_is_transient() -> None:
    request = httpx2.Request("POST", "https://gpu.example/v1/chat/completions")
    for error in (
        openai.APIConnectionError(request=request),
        openai.APIStatusError("waking", response=httpx2.Response(503, request=request), body=None),
        openai.RateLimitError("busy", response=httpx2.Response(429, request=request), body=None),
    ):
        with pytest.raises(ExtractorUnavailableError):
            _extractor(error)[0].extract(PREPARED)


@pytest.mark.parametrize(
    "outcome",
    [
        _Response('{"is_invoice": true, "number": "RE-1"'),  # cut off by the token limit
        _Response(good_answer().model_dump_json(), finish_reason="length"),
        _Response("not json"),
        _Response(None),
    ],
)
def test_an_answer_that_is_not_the_schema_fails_permanently(outcome: _Response) -> None:
    with pytest.raises(ExtractionFailedError) as caught:
        _extractor(outcome)[0].extract(PREPARED)
    assert caught.value.code == "BF-AI-FAILED"


def test_a_bad_request_fails_permanently() -> None:
    request = httpx2.Request("POST", "https://gpu.example/v1/chat/completions")
    bad = openai.BadRequestError("bad", response=httpx2.Response(400, request=request), body=None)
    with pytest.raises(ExtractionFailedError):
        _extractor(bad)[0].extract(PREPARED)


def test_the_fingerprint_names_the_model_revision_and_the_shared_prompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = prompt_fingerprint("org/model@abc123", 3)
    assert base == prompt_fingerprint("org/model@abc123", 3)
    assert base != prompt_fingerprint("org/model@def456", 3)
    assert base != prompt_fingerprint("org/model@abc123", 2)
    monkeypatch.setattr(prompt, "INSTRUCTIONS", prompt.INSTRUCTIONS + " Be brief.")
    assert base != prompt_fingerprint("org/model@abc123", 3)
