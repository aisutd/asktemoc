"""export_neon_docs rebuilds a document from its overlapping chunks; these tests pin that logic."""

import importlib.util
from pathlib import Path

import tiktoken

SPEC = importlib.util.spec_from_file_location("export_neon_docs", Path(__file__).resolve().parents[1] / "scripts" / "export_neon_docs.py")
export_neon_docs = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(export_neon_docs)

ENC = tiktoken.get_encoding("cl100k_base")


def cut(text: str, size: int = 512, overlap: int = 64) -> list[tuple[int, str]]:
    """The same windows embed_pipeline and the re-scrape use."""
    toks = ENC.encode(text)
    out, start = [], 0
    while start < len(toks):
        end = min(start + size, len(toks))
        out.append((len(out), ENC.decode(toks[start:end])))
        if end == len(toks):
            break
        start += size - overlap
    return out


def sample(n_words: int) -> str:
    return "\n".join(f"Line {i}: ECS {1000 + i} Course Title Number {i} (3 semester credit hours)" for i in range(n_words))


def test_a_long_document_is_rebuilt_exactly_from_its_chunks():
    text = sample(400)
    chunks = cut(text)
    assert len(chunks) > 3
    assert export_neon_docs.rebuild(chunks, 64, ENC) == text


def test_a_single_chunk_document_is_returned_unchanged():
    text = sample(10)
    assert len(cut(text)) == 1
    assert export_neon_docs.rebuild(cut(text), 64, ENC) == text


def test_a_missing_chunk_means_the_document_cannot_be_rebuilt():
    chunks = cut(sample(400))
    assert export_neon_docs.rebuild(chunks[:1] + chunks[2:], 64, ENC) is None      # chunk 1 is stored elsewhere
    assert export_neon_docs.rebuild([], 64, ENC) is None


def test_the_overlap_must_match_the_one_used_to_cut():
    text = sample(400)
    assert export_neon_docs.rebuild(cut(text, 768, 96), 96, ENC) == text
    assert export_neon_docs.rebuild(cut(text, 768, 96), 64, ENC) != text
