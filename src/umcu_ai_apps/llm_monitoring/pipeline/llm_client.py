"""LLM clients that judge metrics use to call an LLM.

Each client satisfies the ``LLMClient`` protocol. To support another provider, add
a class with a ``complete`` method and select it in ``get_llm_client``.
"""

import logging

from openai import AzureOpenAI
from openai.types.chat import ChatCompletionMessageParam
from pydantic import ValidationError

from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
)
from umcu_ai_apps.llm_monitoring.settings import AzureOpenAISettings

logger = logging.getLogger(__name__)

# A judge run makes many calls, so transient rate limits should be retried
# rather than failing the whole metric.
MAX_RETRIES = 5
TIMEOUT_SECONDS = 120.0


class AzureOpenAIClient:
    """LLM client backed by an Azure OpenAI resource.

    Parameters
    ----------
    client : AzureOpenAI
        Configured Azure OpenAI client.
    """

    def __init__(self, client: AzureOpenAI) -> None:
        self._client = client

    @classmethod
    def from_settings(cls, settings: AzureOpenAISettings) -> "AzureOpenAIClient":
        """Create a client from Azure OpenAI settings.

        Parameters
        ----------
        settings : AzureOpenAISettings
            Connection settings of the Azure OpenAI resource.

        Returns
        -------
        AzureOpenAIClient
            Client connected to the configured Azure OpenAI resource.
        """
        client = AzureOpenAI(
            azure_endpoint=str(settings.endpoint),
            api_key=settings.api_key.get_secret_value(),
            api_version=settings.api_version,
            max_retries=MAX_RETRIES,
            timeout=TIMEOUT_SECONDS,
        )
        return cls(client)

    def complete(self, prompt: str, settings: GenerationSettings) -> str:
        """Send a prompt to the Azure deployment and return its answer.

        Parameters
        ----------
        prompt : str
            The prompt to send.
        settings : GenerationSettings
            Generation settings; ``settings.model`` is the Azure deployment name.

        Returns
        -------
        str
            The answer of the LLM, or an empty string if it returned no content.
        """
        messages: list[ChatCompletionMessageParam] = []
        if settings.system_prompt:
            messages.append({"role": "system", "content": settings.system_prompt})
        messages.append({"role": "user", "content": prompt})

        # max_completion_tokens instead of max_tokens, because reasoning models
        # on Azure reject max_tokens.
        response = self._client.chat.completions.create(
            model=settings.model,
            messages=messages,
            temperature=settings.temperature,
            max_completion_tokens=settings.max_tokens,
        )
        return response.choices[0].message.content or ""


def _all_fields_missing(error: ValidationError) -> bool:
    errors = error.errors()
    return len(errors) == len(AzureOpenAISettings.model_fields) and all(
        e["type"] == "missing" for e in errors
    )


def get_llm_client() -> LLMClient | None:
    """Create the LLM client for judge metrics from the environment and ``.env``.

    Returns
    -------
    LLMClient | None
        The configured client, or None if no LLM provider is configured.

    Raises
    ------
    ValidationError
        If the provider is only partly or wrongly configured.
    """
    try:
        settings = AzureOpenAISettings()
    except ValidationError as error:
        # Not configuring a provider at all is a valid choice to run only the
        # simple metrics; a partial configuration is a mistake.
        if _all_fields_missing(error):
            logger.warning("No Azure OpenAI configuration found.")
            return None
        raise
    return AzureOpenAIClient.from_settings(settings)
