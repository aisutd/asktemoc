"""OpenAI calls for the evaluation, with a spend ledger and a hard cap."""

import json
import time
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

MODEL = "gpt-4o-mini"
EMBED_MODEL = "text-embedding-3-small"
# USD per million tokens (list prices; check the OpenAI dashboard for actuals).
PRICES = {MODEL: (0.15, 0.60), EMBED_MODEL: (0.02, 0.0)}
CAP_USD = 3.00
LEDGER = Path(__file__).parent / "results" / "usage_ledger.jsonl"


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    return sum(json.loads(line)["usd"] for line in LEDGER.read_text().splitlines())


class LLM:
    def __init__(self, env_file: Path):
        key = dotenv_values(env_file).get("OPENAI_API_KEY")
        if not key:
            raise SystemExit(f"OPENAI_API_KEY is not set in {env_file}")
        self.client = OpenAI(api_key=key, max_retries=5)

    def _record(self, label: str, model: str, tokens_in: int, tokens_out: int) -> float:
        price_in, price_out = PRICES[model]
        usd = (tokens_in * price_in + tokens_out * price_out) / 1_000_000
        LEDGER.parent.mkdir(exist_ok=True)
        with LEDGER.open("a") as f:
            f.write(json.dumps({"label": label, "model": model, "in": tokens_in,
                                "out": tokens_out, "usd": usd}) + "\n")
        return usd

    def chat(self, prompt: str, *, label: str, temperature: float = 0.0,
             top_p: float = 1.0, json_mode: bool = False) -> dict:
        if spent() >= CAP_USD:
            raise SystemExit(f"spend cap of ${CAP_USD} reached")
        extra = {"response_format": {"type": "json_object"}} if json_mode else {}
        start = time.perf_counter()
        r = self.client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": prompt}],
            temperature=temperature, top_p=top_p, seed=42, max_tokens=900, **extra)
        ms = int((time.perf_counter() - start) * 1000)
        u = r.usage
        usd = self._record(label, MODEL, u.prompt_tokens, u.completion_tokens)
        return {"text": r.choices[0].message.content or "", "ms": ms,
                "tokens_in": u.prompt_tokens, "tokens_out": u.completion_tokens,
                "usd": usd, "model": r.model, "finish": r.choices[0].finish_reason}

    def embed(self, texts: list[str], *, label: str) -> list[list[float]]:
        r = self.client.embeddings.create(model=EMBED_MODEL, input=texts)
        self._record(label, EMBED_MODEL, r.usage.prompt_tokens, 0)
        return [d.embedding for d in sorted(r.data, key=lambda d: d.index)]
