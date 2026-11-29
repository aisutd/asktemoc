from app.services.prompt_service import format_numbered_retrieval_context
from evaluation.prompts import VARIANTS

CONTEXT = format_numbered_retrieval_context([("Body {with braces}.", "https://x.test/a", "A")])


def test_variants():
    assert list(VARIANTS) == ["current", "direct", "few_shot", "chain_of_thought",
                              "revised"]


def test_all_render_same_context_and_question():
    for name, template in VARIANTS.items():
        assert set(template.input_variables) == {"context", "question"}, name
        text = template.format(context=CONTEXT, question="How many hours?")
        assert CONTEXT in text and "How many hours?" in text, name
        assert "<<" not in text, name
