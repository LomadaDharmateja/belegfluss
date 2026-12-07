"""Send a simulated email to the n8n workflow, posted and signed exactly like a Mailgun route does.

Used to test email ingestion without a mail domain (M6a, ADR-0031): locally (compose.automation.yaml)
and on dev. Standard library only.

    python scripts/automation/send-test-email.py --address <token>@<domain> [--url ...] [--file ...]

The signing key is read from BELEGFLUSS_MAILGUN_SIGNING_KEY, or asked for without echo. For dev it is
the generated test key in dev's Key Vault (scripts/azure/automation-secrets.ps1 can print nothing
else, so read it with `az keyvault secret show` into the variable; never paste it into chat or git).
Prints only the HTTP status: 200 stored or duplicate, 406 refused (no retry), 500 retry later,
or "no answer" after --timeout seconds (what a mail service that gives up sees).
"""

import argparse
import getpass
import hashlib
import hmac
import json
import mimetypes
import os
import secrets
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_FILE = REPO / "apps/web/public/samples/xrechnung.xml"


def multipart(fields: dict[str, str], files: list[tuple[str, Path]]) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        )
    for name, path in files:
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        head = (
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; '
            f'filename="{path.name}"\r\nContent-Type: {media_type}\r\n\r\n'
        )
        parts.append(head.encode() + path.read_bytes() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--address", required=True, help="the organisation's inbox address")
    parser.add_argument("--url", default="http://localhost:5678/webhook/inbound-email")
    parser.add_argument("--file", type=Path, action="append", help="attachment (repeatable)")
    parser.add_argument("--message-id", default=f"<test-{uuid.uuid4().hex[:12]}@belegfluss.test>")
    parser.add_argument(
        "--timeout", type=float, default=180, help="seconds to wait, like the mail service would"
    )
    args = parser.parse_args()

    key = os.environ.get("BELEGFLUSS_MAILGUN_SIGNING_KEY") or getpass.getpass("Signing key: ")
    timestamp, token = str(int(time.time())), secrets.token_hex(25)
    signature = hmac.new(key.encode(), (timestamp + token).encode(), hashlib.sha256).hexdigest()
    attachments = args.file or [DEFAULT_FILE]
    fields = {
        "recipient": args.address,
        "sender": "test@belegfluss.test",
        "subject": "Test invoice",
        "message-headers": json.dumps([["Message-Id", args.message_id]]),
        "timestamp": timestamp,
        "token": token,
        "signature": signature,
        "attachment-count": str(len(attachments)),
    }
    files = [(f"attachment-{n}", path) for n, path in enumerate(attachments, start=1)]
    body, content_type = multipart(fields, files)
    request = urllib.request.Request(  # noqa: S310 (URL given by the operator)
        args.url, data=body, headers={"Content-Type": content_type}, method="POST"
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:  # noqa: S310
            result = f"HTTP {response.status}"
    except urllib.error.HTTPError as error:
        result = f"HTTP {error.code}"
    except (TimeoutError, urllib.error.URLError) as error:
        # What the mail service sees when it gives up: it retries later (ADR-0030).
        result = f"no answer ({type(getattr(error, 'reason', error)).__name__})"
    print(f"{result} after {time.monotonic() - started:.1f} s (message id {args.message_id})")


if __name__ == "__main__":
    main()
