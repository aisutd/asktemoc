# Week 6: locked generation config (2026-11-29)

| Setting | Value | Was | Why |
| --- | --- | --- | --- |
| Prompt | `revised` (`prompt_drafts.revised_template`) | main's prompt | 87% vs. 77% verbatim citations, same facts (Weeks 4-5) |
| Model | `gpt-4o-mini` (`OPENAI_MODEL`) | same | Not compared against other models |
| Temperature / top_p | 0.0 / 1.0 | 0.15 / 0.9 | The settings every evaluation run used |
| k | 5 | 5 | k=3 and k=8 found the same facts; no significant gain either way (Week 5) |
| Chain-of-thought | not used | not used | Output format failures, slower, would need stripping before streaming |

Applied in `rag_chain_service.py` and `prompt_service.py`. The Ollama fallback gets the same sampling
settings but was not evaluated.
