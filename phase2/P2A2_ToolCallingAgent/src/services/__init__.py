"""Application services.

ConversationService orchestrates the full chat lifecycle (persist user
message, build tool registry, run agent, return answer). LLMService wraps
the OpenAI client for chat completions and plain-text completion used by
the summariser.
"""
