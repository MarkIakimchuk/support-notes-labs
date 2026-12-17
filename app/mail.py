import smtplib
import ssl
from email.message import EmailMessage
from html import escape
from pathlib import Path
from string import Template
from typing import Annotated

from fastapi import Depends

from app.database import Settings, settings
from app.http import logger


class SMTPRepository:
    def __init__(self, config: Settings):
        self.config = config

    def send(self, message: EmailMessage) -> None:
        config = self.config
        if config.smtp_security == "plain" and config.smtp_user:
            raise ValueError("Для SMTP с паролем настройте TLS или STARTTLS")
        context = ssl.create_default_context()
        args = (config.smtp_host, config.smtp_port)
        if config.smtp_security == "tls":
            connection: smtplib.SMTP = smtplib.SMTP_SSL(*args, timeout=8, context=context)
        else:
            connection = smtplib.SMTP(*args, timeout=8)
        with connection:
            if config.smtp_security == "starttls":
                connection.starttls(context=context)
            if config.smtp_user:
                connection.login(config.smtp_user, config.smtp_password.get_secret_value())
            connection.send_message(message)


class MailController:
    def __init__(self, repository: SMTPRepository):
        self.repository = repository

    def notify_login(self, email: str, display_name: str) -> None:
        config = self.repository.config
        if not config.smtp_enabled:
            return

        message = EmailMessage()
        message["Subject"] = "Новый вход в базу решений"
        message["From"] = config.smtp_sender
        message["To"] = email
        message.set_content(f"{display_name}, выполнен вход в вашу учётную запись в базе решений.")
        template_path = Path(__file__).parent / "static" / "login_notice.html"
        try:
            template = Template(template_path.read_text(encoding="utf-8"))
            message.add_alternative(template.substitute(name=escape(display_name)), subtype="html")
            self.repository.send(message)
        except (OSError, smtplib.SMTPException, ValueError) as error:
            logger.warning("SMTP login notification failed: %s", type(error).__name__)
        else:
            logger.info("SMTP login notification delivered to mail server")


def get_mail_controller() -> MailController:
    return MailController(SMTPRepository(settings))


LoginMail = Annotated[MailController, Depends(get_mail_controller)]
