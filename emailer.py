"""
Sends the temperature-vs-elevation chart as an email attachment via SMTP.

Configure via environment variables (no credentials are stored in code):
    SMTP_HOST      required, e.g. smtp.gmail.com
    SMTP_PORT      optional, defaults to 587 (STARTTLS)
    SMTP_USER      required, the account to authenticate as
    SMTP_PASSWORD  required, an app password for that account
    EMAIL_FROM     optional, defaults to SMTP_USER

For Gmail specifically, SMTP_PASSWORD must be a 16-character app password
(https://myaccount.google.com/apppasswords) -- your normal account password
will not work.
"""
import os
import smtplib
from email.message import EmailMessage


class EmailNotConfiguredError(Exception):
    """Raised when a required SMTP environment variable is missing."""


def send_plot(to_address: str, subject: str, body: str, png_bytes: bytes, filename: str = "plot.png") -> None:
    """Emails png_bytes as an attachment. Raises EmailNotConfiguredError or
    smtplib.SMTPException on failure."""
    host = os.environ.get("SMTP_HOST")
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    from_address = os.environ.get("EMAIL_FROM") or user

    missing = [
        name for name, value in [("SMTP_HOST", host), ("SMTP_USER", user), ("SMTP_PASSWORD", password)]
        if not value
    ]
    if missing:
        raise EmailNotConfiguredError(
            "Missing environment variable(s): " + ", ".join(missing) + ". See emailer.py for setup."
        )
    port = int(os.environ.get("SMTP_PORT", "587"))

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = from_address
    msg["To"] = to_address
    msg.set_content(body)
    msg.add_attachment(png_bytes, maintype="image", subtype="png", filename=filename)

    with smtplib.SMTP(host, port) as server:
        server.starttls()
        server.login(user, password)
        server.send_message(msg)
