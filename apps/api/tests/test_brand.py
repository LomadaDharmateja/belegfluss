"""The product is called Invoklar (ADR-0040): every text a user receives says so.

"belegfluss" stays the internal codename (this package, settings, Azure names), so only texts that
leave the system are checked: the emails and the README in the data export.
"""

from datetime import date

import pytest

from belegfluss import account, mail

LANGUAGES: tuple[mail.Language, ...] = ("de", "en")


def every_email(language: mail.Language) -> list[mail.Email]:
    link = "https://app.example.org/x"
    return [
        mail.confirmation("notes", language, "me@example.org", link, "Muster GmbH"),
        mail.confirmation("accountant", language, "tax@example.org", link, "Muster GmbH"),
        mail.note(language, "me@example.org", 2, 3, link, link),
        mail.export_link(
            language,
            "tax@example.org",
            "Muster GmbH",
            date(2026, 11, 1),
            4,
            link,
            date(2026, 12, 15),
            link,
        ),
    ]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_email_names_invoklar_and_never_the_old_name(language: mail.Language) -> None:
    for email in every_email(language):
        assert email.subject.startswith("Invoklar: "), email.subject
        for text in (email.subject, email.text, email.html):
            assert "Belegfluss" not in text


@pytest.mark.parametrize("readme", [account.README_DE, account.README_EN])
def test_the_export_readme_names_invoklar(readme: str) -> None:
    assert "Invoklar" in readme
    assert "Belegfluss" not in readme
