from belegfluss_eval.report import wrong_fields_heading


def test_wrong_fields_heading_says_first_25_only_when_there_are_more() -> None:
    assert wrong_fields_heading(69) == "## Wrong fields (main run, first 25 of 69)"


def test_wrong_fields_heading_with_few_differences_gives_the_count() -> None:
    assert wrong_fields_heading(5) == "## Wrong fields (main run, 5)"
    assert wrong_fields_heading(25) == "## Wrong fields (main run, 25)"
