import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import urlencode
from app.core.config import settings

logger = logging.getLogger(__name__)

def send_reset_email(email, token):
    s = settings()
    link = s.app_url.rstrip("/") + "/reset-password?" + urlencode({"token":token})
    message = EmailMessage()
    message["From"] = s.mail_from
    message["To"] = email
    message["Subject"] = "Reset your SmartSpend password"
    message.set_content(f"To reset your SmartSpend password, open this link within 30 minutes:\n\n{link}\n\nIf you did not request this, ignore this message.")
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_tls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user,s.smtp_password)
            smtp.send_message(message)
    except Exception:
        logger.exception("Password reset email delivery failed")
