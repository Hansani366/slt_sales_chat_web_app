"""Send emails. EMAIL_PROVIDER=console only logs the reset link. Use it on a local machine only."""

import logging
import smtplib
from email.message import EmailMessage

from . import config

log = logging.getLogger("slt_chat_api.email")


def send(to: str, subject: str, body: str) -> None:
    if config.EMAIL_PROVIDER == "console":
        log.warning("EMAIL_PROVIDER=console. Email to %s not sent.\n%s\n%s", to, subject, body)
        return
    msg = EmailMessage()
    msg["From"] = config.EMAIL_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=20) as smtp:
        smtp.starttls()
        if config.SMTP_USER:
            smtp.login(config.SMTP_USER, config.SMTP_PASSWORD)
        smtp.send_message(msg)
