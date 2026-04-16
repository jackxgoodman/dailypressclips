"""SMTP email delivery for Daily Press Clips."""

import logging
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

logger = logging.getLogger(__name__)


def send_email(cfg: dict, subject: str, html_body: str, text_body: str) -> None:
    """
    Send the composed digest via SMTP.

    Raises
    ------
    ValueError
        When required configuration fields are absent.
    RuntimeError
        On authentication failure or other SMTP errors.
    """
    email_cfg = cfg.get("email", {})

    smtp_host = email_cfg.get("smtp_host", "smtp.gmail.com")
    smtp_port = int(email_cfg.get("smtp_port", 587))
    smtp_user = email_cfg.get("smtp_user", "")
    smtp_password = email_cfg.get("smtp_password", "")
    from_address = email_cfg.get("from_address") or smtp_user
    to_addresses = email_cfg.get("to_addresses", [])

    if not smtp_user or not smtp_password:
        raise ValueError("SMTP credentials are not configured. Run 'python main.py setup'.")
    if not to_addresses:
        raise ValueError("No recipient addresses configured. Run 'python main.py setup'.")

    # Build MIME message
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = from_address
    msg["To"] = ", ".join(to_addresses)

    # Plain text first; HTML last (email clients prefer the last part)
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    ctx = ssl.create_default_context()

    try:
        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.ehlo()
            server.starttls(context=ctx)
            server.ehlo()
            server.login(smtp_user, smtp_password)
            server.sendmail(from_address, to_addresses, msg.as_string())
        logger.info("Email sent to %s", ", ".join(to_addresses))

    except smtplib.SMTPAuthenticationError:
        raise RuntimeError(
            "SMTP authentication failed.\n"
            "For Gmail, generate an App Password at:\n"
            "  https://support.google.com/accounts/answer/185833"
        )
    except smtplib.SMTPConnectError as exc:
        raise RuntimeError(f"Could not connect to {smtp_host}:{smtp_port} — {exc}")
    except smtplib.SMTPException as exc:
        raise RuntimeError(f"SMTP error: {exc}")
