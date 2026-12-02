"""Tests for content.py — pure text logic."""

from app.services.scrapers.content import (
    cert_headings,
    clean_markdown,
    is_track_link,
    needs_section,
    normalize,
    prepare_catalog_text,
    sanitize,
    sections,
    text_hash,
    validate,
)

CHROME = (
    "UT Dallas 2025 Undergraduate Catalog\n"
    "Download page as a PDF, opens a new tab\n"
    "Download page as a DOCX (MS Word) file\n"
    "Open page in a printable window, opens a new tab\n"
    "Compare Versions\n"
)

COMBINED = (
    CHROME
    + "Example School of Arts\n"
    + "Certificates\n"
    + "Certificate in Alpha Studies\n"
    + "Certificate in Beta Studies\n\n\n"
    + "Certificate in Alpha Studies\n\n6 semester credit hours\n\nAlpha requires ALPHA 1301 and ALPHA 2302.\n\n"
    + "Certificate in Beta Studies\n\n9 semester credit hours\n\nBeta requires BETA 1301 and BETA 2302.\n\n"
    + "Updated: 2025-09-04 16:19:56 v13.4a4822"
)

DEGREE_COPY = (
    CHROME
    + "School of Natural Sciences\nPhysics (BA)\n\nDegree text about physics.\n\n"
    + "Certificates\nCertificate in Quantum Stuff\n\n15 semester credit hours\n\nQuantum requires PHYS 4340.\n"
)

SINGLE = (
    CHROME
    + "Naveen Jindal School of Management\nCertificates\n"
    + "Certificate in Innovation\n\n9 semester credit hours\n\nInnovation requires ENTP 3301.\n"
)


def test_sanitize_matches_folder_names():
    assert sanitize("BA in Education - 4-8 Science") == "ba_in_education_4_8_science"
    assert sanitize("Certificate in Holocaust, Genocide, and Human Rights") == "certificate_in_holocaust_genocide_and_human_rights"
    assert sanitize("Certificate in User Experience (UX) Research") == "certificate_in_user_experience_ux_research"


def test_hash_ignores_updated_stamp_and_whitespace():
    a = "Core courses\n\nCS 1337   Computer Science I\nUpdated: 2025-08-04 08:26:12 v12.c30585"
    b = "Core courses\n\nCS 1337 Computer Science I\nUpdated: 2026-01-01 00:00:00 v99.zzzzzz"
    assert text_hash(a) == text_hash(b)


def test_hash_changes_when_content_changes():
    assert text_hash("CS 1337 Computer Science I") != text_hash("CS 1338 Computer Science II")


def test_normalize_collapses_blank_lines():
    assert normalize("a\n\n\n\nb  c") == "a\n\nb c"


def test_validate():
    long_text = "word " * 40
    assert validate(long_text, 200) is None
    assert validate(long_text, 404) == "HTTP 404"
    assert validate("The University of Texas at Dallas | Privacy Policy", 200).startswith("too short")
    assert validate(None, 200).startswith("too short")


def test_cert_headings_skip_table_of_contents():
    heads = cert_headings(COMBINED.splitlines())
    assert [t for _i, t in heads] == ["Certificate in Alpha Studies", "Certificate in Beta Studies"]


def test_needs_section():
    assert needs_section(COMBINED) is True
    assert needs_section(DEGREE_COPY) is True
    assert needs_section(SINGLE) is False


def test_sections_split_a_combined_page():
    found = dict(sections(COMBINED))
    assert set(found) == {"certificate_in_alpha_studies", "certificate_in_beta_studies"}
    alpha = found["certificate_in_alpha_studies"]
    assert "ALPHA 1301" in alpha and "BETA 1301" not in alpha
    assert "Example School of Arts" in alpha
    assert "Updated:" not in found["certificate_in_beta_studies"]


def test_section_from_a_degree_page_copy_drops_the_degree_text():
    text, err = prepare_catalog_text("certificate_in_quantum_stuff", DEGREE_COPY)
    assert err is None
    assert "PHYS 4340" in text and "Degree text about physics" not in text


def test_prepare_missing_section_is_an_error():
    text, err = prepare_catalog_text("certificate_in_gamma_studies", COMBINED)
    assert text is None and "no certificate section" in err


def test_prepare_leaves_other_pages_whole():
    text, err = prepare_catalog_text("certificate_in_innovation", SINGLE)
    assert err is None and text == SINGLE.strip()
    text, err = prepare_catalog_text("bachelor_of_science_in_computer_science", "CS degree text " * 5)
    assert err is None and text.startswith("CS degree text")


def test_clean_markdown_strips_nav_footer_and_links():
    md = (
        "[Skip](https://x/#main)\n"
        "  * [Students](https://x/students/)\n"
        "# Tuition Rates\n"
        "See [the bursar](https://x/bursar \"Bursar\") for details.\n"
        "Email: bursar@utdallas.edu\n"
        "[Privacy Policy](https://x/privacy/)\n"
        "![](https://tracker/pixel)\n"
    )
    out = clean_markdown(md)
    assert out.startswith("# Tuition Rates")
    assert "See the bursar for details." in out
    assert "Students" not in out and "Privacy" not in out and "pixel" not in out


def test_track_links_are_recognised():
    assert is_track_link("BA in Education - EC-6 Core Subjects")
    assert is_track_link("BS in Education - 4-8 Mathematics")
    assert is_track_link("BA in Media Arts and Design - Critical Media Studies Concentration")
    assert not is_track_link("Bachelor of Arts in Education")
    assert not is_track_link("Certificate in Cyber Defense")
    assert not is_track_link("Undergraduate Minors")


# --- pages that hold two degrees ---------------------------------------------

import sys
from pathlib import Path

from app.services.scrapers.content import degree_sections, prepare_catalog_text

_BACKEND = Path(__file__).resolve().parents[4]
_DATA = _BACKEND / "app" / "services" / "data"

_TWO = (
    "UT Dallas 2025 Undergraduate Catalog\nSchool of X\nChemistry (BA, BS)\n\nIntro text for both.\n\n"
    "Bachelor of Arts in Chemistry\n\nDegree Requirements (120 semester credit hours)\n\nBA core courses CHEM 1311.\n\n"
    "Bachelor of Science in Chemistry\n\nDegree Requirements (120 semester credit hours)\n\nBS core courses CHEM 3320.\n"
)


def test_two_degrees_are_cut_into_one_document_each():
    parts = degree_sections(_TWO, "bachelor_of_arts_in_chemistry")
    assert [n for n, _ in parts] == ["bachelor_of_arts_in_chemistry", "bachelor_of_science_in_chemistry"]
    ba, bs = parts[0][1], parts[1][1]
    assert "BA core" in ba and "BS core" not in ba and "Bachelor of Science in Chemistry" not in ba
    assert "BS core" in bs and "BA core" not in bs and "Intro text for both" in bs


def test_prepare_catalog_text_keeps_only_the_pages_own_degree():
    text, err = prepare_catalog_text("bachelor_of_arts_in_chemistry", _TWO)
    assert err is None and "BA core" in text and "BS core" not in text


def test_one_degree_and_certificate_pages_are_left_alone():
    one = _TWO.split("Bachelor of Science in Chemistry")[0]
    assert degree_sections(one, "bachelor_of_arts_in_chemistry") == []
    assert degree_sections(_TWO, "certificate_in_something") == []


def test_option_of_the_same_degree_gets_its_own_name():
    page = (
        "Header\nIntro\n\nBachelor of Science in Education with 4-8 Mathematics\n\nDegree Requirements (120 semester credit hours)\n\nA\n\n"
        "Bachelor of Science in Education with 4-8 Mathematics\n\n(UTeach/School of Natural Sciences and Mathematics Option)\n\n"
        "Degree Requirements (120 semester credit hours)\n\nB\n"
    )
    names = [n for n, _ in degree_sections(page, "bs_in_education_4_8_mathematics")]
    assert names == ["bs_in_education_4_8_mathematics", "bs_in_education_4_8_mathematics_uteach"]


def test_real_catalog_has_no_page_left_with_two_degrees_in_one_document():
    if not _DATA.exists():
        return
    sys.path.insert(0, str(_BACKEND))
    import corpus_prep

    docs, _dropped, _flagged = corpus_prep.prepare_documents()
    for d in docs:
        if d["title"].endswith("/requirements") and d["kind"] != "catalog-overview":
            assert len(corpus_prep.degree_starts(d["text"].splitlines())) <= 1, d["title"]
    titles = {d["title"] for d in docs}
    assert "bachelor_of_science_in_chemistry/requirements" in titles
    # the two copies of the rule (content.py and corpus_prep.py) agree on every stored page
    for p in sorted(_DATA.glob("*/requirements.txt")):
        text = p.read_text(encoding="utf-8", errors="replace").strip()
        assert degree_sections(text, p.parent.name) == corpus_prep.degree_sections(text, p.parent.name), p.parent.name
