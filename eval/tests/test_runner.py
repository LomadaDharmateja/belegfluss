from datetime import date

from belegfluss_eval import runner


def test_an_open_model_run_is_one_folder_named_by_its_fingerprint() -> None:
    # Regression: the weights ("<repo>@<revision>") went into the run's name, and the "/" in them
    # would have made a nested folder. The fingerprint already covers the weights.
    name = runner.run_name(
        date(2026, 12, 10), "open", "test", {"weights": "user/model@abc123"}, "1234567890ab"
    )
    assert name == "2026-12-10-open-test-p12345678"


def test_an_azure_run_keeps_its_options_in_the_name() -> None:
    options = {"reasoning_effort": "low", "input": "image-only"}
    name = runner.run_name(date(2026, 11, 25), "azure", "test", options, "97843178abcd")
    assert name == "2026-11-25-azure-test-low-image-only-p97843178"


def test_a_run_without_a_fingerprint_has_no_suffix() -> None:
    assert runner.run_name(date(2026, 11, 25), "di", "test", {}, None) == "2026-11-25-di-test"
