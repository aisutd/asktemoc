from evaluation.check_numbers import unsupported_hours


def test_figure_absent_from_sources():
    assert unsupported_hours("A total of 120 semester credit hours.", "36 semester credit hours") == ["120"]


def test_figure_present_or_only_inside_a_citation():
    assert unsupported_hours('36 credit hours [1, "99 credit hours"].', "Core: 36 semester credit hours") == []
