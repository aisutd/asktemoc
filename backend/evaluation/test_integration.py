"""The app's chain with retrieval and the model faked: no network, no database."""

import asyncio
import os

os.environ.setdefault("DATABASE_URL", "sqlite://")

from langchain_core.messages import AIMessageChunk

from app.api.endpoints.rag_endpoint import _citations
from app.services import rag_chain_service as chain_module
from app.services.prompt_drafts import revised_template

HITS = [{"text": f"Body number {i}.", "source": f"https://x.test/{i}", "title": f"doc{i}"}
        for i in range(1, 6)]


class FakeLLM:
    prompt = ""

    async def astream(self, messages):
        FakeLLM.prompt = messages[0].content
        for piece in ['Third fact [3, "Body num', 'ber 3."].']:
            yield AIMessageChunk(content=piece)


def test_source_numbers_match_prompt_and_citations(monkeypatch):
    monkeypatch.setattr(chain_module.retriever_service, "search", lambda q, k: HITS[:k])
    service = chain_module.RagChainService()
    service._llm = FakeLLM()

    async def collect():
        return [e async for e in service.astream_rag("question?")]

    events = asyncio.run(collect())
    sources = {e["index"]: e for e in events if e["type"] == "source"}
    assert FakeLLM.prompt.startswith(revised_template.split("{context}")[0])
    for index, event in sources.items():
        block = FakeLLM.prompt.rsplit(f"### Source {index}\n", 1)[1].split("###")[0]
        assert event["source"] in block and f"Body number {index}." in block
    answer = "".join(e["delta"] for e in events if e["type"] == "text")
    assert _citations(answer, sources) == [
        {"source_index": 3, "quote": "Body number 3.", "url": "https://x.test/3", "title": "doc3"}]


def test_locked_generation_config():
    assert (chain_module.GENERATION_TEMPERATURE, chain_module.GENERATION_TOP_P,
            chain_module.RETRIEVAL_K) == (0.0, 1.0, 5)
    assert chain_module.retriever_service is not None
