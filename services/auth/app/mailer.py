import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.settings import Settings


class Mailer(Protocol):
    def send_verification_code(self, email: str, code: str) -> None:
        ...


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send_verification_code(self, email: str, code: str) -> None:
        message = EmailMessage()
        message["Subject"] = "Drugs.rf email verification code"
        message["From"] = self.settings.smtp_from_email
        message["To"] = email
        message.set_content(f"Your verification code is {code}.")

        smtp_cls = smtplib.SMTP_SSL if self.settings.smtp_use_tls else smtplib.SMTP
        with smtp_cls(self.settings.smtp_host, self.settings.smtp_port, timeout=10) as smtp:
            if self.settings.smtp_username:
                smtp.login(self.settings.smtp_username, self.settings.smtp_password)
            smtp.send_message(message)


class NoopMailer:
    def send_verification_code(self, email: str, code: str) -> None:
        return None
