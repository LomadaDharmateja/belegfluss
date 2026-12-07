"""Sending email, and the text of every email Belegfluss sends (M6b, ADR-0032).

Three kinds: the confirmation of an address (double opt-in), a member's daily note, and the
accountant's monthly download link. Plain text plus simple HTML, in German or English. Every link
that carries a token puts it after '#': browsers don't send that part to a server, so tokens never
appear in request logs. Nothing here logs an address, a token or a business name.
"""

import html
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Literal, Protocol

from azure.communication.email import EmailClient
from azure.core.exceptions import AzureError

from belegfluss.identity import azure_credential
from belegfluss.settings import Settings

Language = Literal["de", "en"]
Kind = Literal["notes", "accountant"]
SEND_TIMEOUT_SECONDS = 60

MONTHS = {
    "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September",
           "Oktober", "November", "Dezember"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December"],
}  # fmt: skip


class SendError(Exception):
    """The email was not sent. The message names the error type only, never an address."""


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    text: str
    html: str


class EmailSender(Protocol):
    def send(self, email: Email) -> None: ...


class AcsSender:
    """Azure Communication Services, signed in as the app's Managed Identity: no key exists."""

    def __init__(self, endpoint: str, sender_address: str) -> None:
        self._client = EmailClient(endpoint, azure_credential())
        self._sender = sender_address

    def send(self, email: Email) -> None:
        message = {
            "senderAddress": self._sender,
            "recipients": {"to": [{"address": email.to}]},
            "content": {"subject": email.subject, "plainText": email.text, "html": email.html},
        }
        try:
            result = self._client.begin_send(message).result(timeout=SEND_TIMEOUT_SECONDS)
        except AzureError as error:
            raise SendError(type(error).__name__) from None
        status = (result or {}).get("status")
        if status != "Succeeded":
            raise SendError(f"status {status}")


class FolderSender:
    """Local development: each email becomes an .eml file that any mail program can open."""

    def __init__(self, folder: str, sender_address: str) -> None:
        self._folder = Path(folder)
        self._sender = sender_address or "belegfluss@localhost"

    def send(self, email: Email) -> None:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = email.to
        message["Subject"] = email.subject
        message.set_content(email.text)
        message.add_alternative(email.html, subtype="html")
        self._folder.mkdir(parents=True, exist_ok=True)
        name = f"{datetime.now(UTC):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}.eml"
        (self._folder / name).write_bytes(bytes(message))


def sender_from_settings(settings: Settings) -> EmailSender | None:
    if settings.email_sender_kind == "acs":
        return AcsSender(settings.email_endpoint, settings.email_sender_address)
    if settings.email_sender_kind == "folder":
        return FolderSender(settings.email_folder, settings.email_sender_address)
    if settings.email_sender_kind:
        raise ValueError(f"unknown email sender kind: {settings.email_sender_kind}")
    return None


# --- The texts ------------------------------------------------------------------------------------


def _one_line(text: str) -> str:
    """User-typed text (a business name) in a subject or header: no line breaks."""
    return " ".join(text.split())


def _month(language: Language, day: date) -> str:
    return f"{MONTHS[language][day.month - 1]} {day.year}"


def _day(language: Language, day: date) -> str:
    return day.strftime("%d.%m.%Y") if language == "de" else day.strftime("%d %B %Y")


def _email(
    to: str, subject: str, paragraphs: list[str], link: tuple[str, str], footer: str
) -> Email:
    """Text and HTML from the same parts. `link` is (label, url); the footer may be empty."""
    label, url = link
    text = "\n\n".join([*paragraphs, f"{label}: {url}"])
    body = "".join(f"<p>{html.escape(p)}</p>" for p in paragraphs)
    body += f'<p><a href="{html.escape(url)}">{html.escape(label)}</a></p>'
    if footer:
        text += f"\n\n--\n{footer}"
        body += f'<hr><p style="color:#666;font-size:12px">{html.escape(footer)}</p>'
    return Email(
        to=to, subject=_one_line(subject), text=text, html=f"<html><body>{body}</body></html>"
    )


def confirmation(kind: Kind, language: Language, to: str, link: str, organization: str) -> Email:
    organization = _one_line(organization)
    if language == "de":
        purpose = (
            "Sie möchten Hinweise von Belegfluss an diese Adresse erhalten: höchstens einmal am"
            " Tag, wenn neue Belege Ihre Prüfung brauchen."
            if kind == "notes"
            else f"„{organization}“ möchte Ihnen über Belegfluss jeden Monat einen Link zu den"
            " freigegebenen Belegen des Vormonats an diese Adresse schicken."
        )
        return _email(
            to,
            "Belegfluss: E-Mail-Adresse bestätigen",
            [
                purpose,
                "Bitte bestätigen Sie die Adresse. Der Link gilt 7 Tage.",
                "Wenn Sie das nicht angefordert haben, ignorieren Sie diese E-Mail: Dann senden wir"
                " nichts weiter.",
            ],
            ("Adresse bestätigen", link),
            "",
        )
    purpose = (
        "You'd like notes from Belegfluss at this address: at most once a day, when new documents"
        " need your check."
        if kind == "notes"
        else f'"{organization}" would like to send you, through Belegfluss, a monthly link to the'
        " approved documents of the previous month at this address."
    )
    return _email(
        to,
        "Belegfluss: confirm your email address",
        [
            purpose,
            "Please confirm the address. The link is valid for 7 days.",
            "If you didn't ask for this, ignore this email: we won't send anything else.",
        ],
        ("Confirm the address", link),
        "",
    )


def note(language: Language, to: str, new: int, total: int, app_link: str, stop_link: str) -> Email:
    if language == "de":
        headline = (
            "1 neuer Beleg braucht Ihre Prüfung"
            if new == 1
            else f"{new} neue Belege brauchen Ihre Prüfung"
        )
        waiting = (
            "Insgesamt wartet 1 Beleg auf Ihre Prüfung."
            if total == 1
            else f"Insgesamt warten {total} Belege auf Ihre Prüfung."
        )
        return _email(
            to,
            f"Belegfluss: {headline}",
            [f"{headline}.", waiting],
            ("Zu Belegfluss", app_link),
            f"Sie erhalten diesen Hinweis höchstens einmal am Tag. Abbestellen: {stop_link}",
        )
    headline = (
        "1 new document needs your check" if new == 1 else f"{new} new documents need your check"
    )
    waiting = (
        "In total, 1 document is waiting for your check."
        if total == 1
        else f"In total, {total} documents are waiting for your check."
    )
    return _email(
        to,
        f"Belegfluss: {headline}",
        [f"{headline}.", waiting],
        ("Open Belegfluss", app_link),
        f"You get this note at most once a day. Unsubscribe: {stop_link}",
    )


def export_link(
    language: Language,
    to: str,
    organization: str,
    period_start: date,
    documents: int,
    link: str,
    expires: date,
    stop_link: str,
) -> Email:
    organization = _one_line(organization)
    month = _month(language, period_start)
    if language == "de":
        count = "1 Beleg" if documents == 1 else f"{documents} Belege"
        return _email(
            to,
            f"Belegfluss: Belege {month} von {organization}",
            [
                f"„{organization}“ stellt Ihnen die freigegebenen Belege für {month} bereit:"
                f" {count}, als Originale mit einer Übersicht (summary.csv).",
                f"Der Link gilt bis zum {_day(language, expires)}. Die Datei zeigt den Stand beim"
                " Herunterladen.",
            ],
            ("Belege herunterladen", link),
            f"Keine weiteren Links an diese Adresse: {stop_link}",
        )
    count = "1 document" if documents == 1 else f"{documents} documents"
    return _email(
        to,
        f"Belegfluss: {organization}'s documents for {month}",
        [
            f'"{organization}" shares its approved documents for {month} with you: {count}, as'
            " originals with a summary (summary.csv).",
            f"The link is valid until {_day(language, expires)}. The file shows the documents as"
            " they are when you download it.",
        ],
        ("Download the documents", link),
        f"No more links to this address: {stop_link}",
    )
