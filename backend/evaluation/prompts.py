"""The four prompt variants under test, by name."""

from app.services.prompt_drafts import DRAFT_PROMPTS
from evaluation.baseline_prompt import baseline_prompt_template

VARIANTS = {"current": baseline_prompt_template, **DRAFT_PROMPTS}
