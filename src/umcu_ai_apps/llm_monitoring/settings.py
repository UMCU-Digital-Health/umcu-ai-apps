"""Configuration of the LLM monitoring app, read from the environment and ``.env``.

Environment variables take precedence over ``.env``. The database configuration is
not here, because ``umcu_ai_utils`` reads it itself. Every field has the full variable
name as alias, so validation errors name the variable to set rather than the field.
"""

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Empty values count as missing, so leaving the Azure variables empty skips the judges.
_CONFIG = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)


class AzureOpenAISettings(BaseSettings):
    """Connection to Azure OpenAI, used by the judge metrics.

    Attributes
    ----------
    endpoint : HttpUrl
        URL of the Azure OpenAI resource, from ``AZURE_OPENAI_ENDPOINT``.
    api_key : SecretStr
        API key of the resource, from ``AZURE_OPENAI_API_KEY``.
    api_version : str
        Azure OpenAI API version, from ``OPENAI_API_VERSION``.
    """

    model_config = _CONFIG

    endpoint: HttpUrl = Field(validation_alias="AZURE_OPENAI_ENDPOINT")
    api_key: SecretStr = Field(validation_alias="AZURE_OPENAI_API_KEY")
    api_version: str = Field(validation_alias="OPENAI_API_VERSION")


class MLflowSettings(BaseSettings):
    """MLflow tracking configuration of the pipeline.

    Attributes
    ----------
    tracking_uri : str
        MLflow tracking URI, from ``MLFLOW_TRACKING_URI``.
    experiment_name : str
        MLflow experiment the runs are logged to, from ``MLFLOW_EXPERIMENT_NAME``.
    """

    model_config = _CONFIG

    tracking_uri: str = Field(validation_alias="MLFLOW_TRACKING_URI")
    experiment_name: str = Field(validation_alias="MLFLOW_EXPERIMENT_NAME")
