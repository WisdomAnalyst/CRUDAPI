# CRUDAPI: support message classifier (Stage 0)

The provider is configured by three environment variables (LLM_BASE_URL, LLM_API_KEY, LLM_MODEL), so the same code runs against a laptop model or a hosted one. Nothing hard-codes a provider.

Local test: Ollama with gemma3:1b, using LLM_BASE_URL=http://localhost:11434/v1/ and LLM_API_KEY=ollama.
