"""Application configuration loaded from environment / .env.

All tunable limits (context window, iteration cap, summary triggers, etc.)
are defined here so they can be adjusted without code changes.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Phase 2 knowledge assistant.

    Attributes:
        openai_api_key: OpenAI API key. Required for real LLM calls.
        openai_model: Model identifier used for chat and summarisation.
        database_url: SQLAlchemy connection string (SQLite by default).
        max_context_tokens: Total tokens available for the full prompt + completion.
        max_output_tokens: Tokens reserved for the model response before input assembly.
        max_agent_iterations: Hard cap on tool-calling rounds per user turn.
        recent_message_count: Number of recent turns kept after summarisation.
        summary_trigger_messages: When history exceeds this length, older turns are summarised.
        tool_timeout_seconds: Maximum wall-clock time allowed for a single tool call.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    database_url: str = "sqlite:///./phase2.db"
    max_context_tokens: int = 16000
    max_output_tokens: int = 2000
    max_agent_iterations: int = 8
    recent_message_count: int = 10
    summary_trigger_messages: int = 14
    tool_timeout_seconds: int = 20


settings = Settings()
