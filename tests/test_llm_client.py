import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from openai import AsyncAzureOpenAI
from pydantic import ValidationError

from umcu_ai_apps.llm_monitoring.pipeline.llm_client import (
    AzureOpenAIClient,
    get_llm_client,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import GenerationSettings


class FakeCompletions:
    def __init__(self, content: str | None) -> None:
        self.content = content
        self.kwargs: dict[str, Any] = {}

    async def create(self, **kwargs: Any) -> SimpleNamespace:
        self.kwargs = kwargs
        message = SimpleNamespace(content=self.content)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def make_client(content: str | None = "answer") -> tuple[AzureOpenAIClient, Any]:
    completions = FakeCompletions(content)
    fake = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return AzureOpenAIClient(cast(AsyncAzureOpenAI, fake)), completions


AZURE_ENV_VARS = ("AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_API_KEY", "OPENAI_API_VERSION")


@pytest.fixture
def no_azure_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Isolates the tests from a developer's own environment and .env file.
    monkeypatch.chdir(tmp_path)
    for name in AZURE_ENV_VARS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def azure_env(no_azure_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "key")
    monkeypatch.setenv("OPENAI_API_VERSION", "2024-10-21")


def test_complete_sends_settings() -> None:
    client, completions = make_client()
    settings = GenerationSettings(model="gpt-judge", max_tokens=50)

    assert asyncio.run(client.complete("prompt", settings)) == "answer"
    assert completions.kwargs == {
        "model": "gpt-judge",
        "messages": [{"role": "user", "content": "prompt"}],
        "max_completion_tokens": 50,
    }


def test_complete_adds_system_prompt() -> None:
    client, completions = make_client()
    settings = GenerationSettings(model="gpt-judge", system_prompt="Be strict.")

    asyncio.run(client.complete("prompt", settings))

    assert completions.kwargs["messages"] == [
        {"role": "system", "content": "Be strict."},
        {"role": "user", "content": "prompt"},
    ]


def test_complete_returns_empty_string_without_content() -> None:
    client, _ = make_client(content=None)

    settings = GenerationSettings(model="gpt-judge")

    assert asyncio.run(client.complete("prompt", settings)) == ""


def test_get_llm_client_without_config_returns_none(no_azure_env: None) -> None:
    assert get_llm_client() is None


def test_get_llm_client_with_empty_config_returns_none(
    no_azure_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in AZURE_ENV_VARS:
        monkeypatch.setenv(name, "")

    assert get_llm_client() is None


def test_get_llm_client_with_partial_config_raises(
    azure_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("AZURE_OPENAI_API_KEY")

    with pytest.raises(ValidationError, match="AZURE_OPENAI_API_KEY"):
        get_llm_client()


def test_get_llm_client_with_invalid_endpoint_raises(
    azure_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "not a url")

    with pytest.raises(ValidationError, match="AZURE_OPENAI_ENDPOINT"):
        get_llm_client()


def test_get_llm_client_reads_env_file(no_azure_env: None, tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(
        'AZURE_OPENAI_ENDPOINT = "https://example.openai.azure.com/"\n'
        'AZURE_OPENAI_API_KEY = "key"\n'
        'OPENAI_API_VERSION = "2024-10-21"\n'
    )

    assert isinstance(get_llm_client(), AzureOpenAIClient)
