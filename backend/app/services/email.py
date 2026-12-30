import logging
import json
import smtplib
from email.message import EmailMessage
from email.utils import parseaddr
from urllib.parse import urlencode
from urllib.request import Request, urlopen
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
        if s.brevo_api_key:
            name, sender = parseaddr(s.mail_from)
            payload = {
                "sender": {"name": name or "SmartSpend", "email": sender},
                "to": [{"email": email}],
                "subject": str(message["Subject"]),
                "textContent": message.get_content(),
            }
            request = Request(
                "https://api.brevo.com/v3/smtp/email",
                data=json.dumps(payload).encode(),
                headers={
                    "api-key": s.brevo_api_key.get_secret_value(),
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                method="POST",
            )
            with urlopen(request, timeout=10) as response:
                if response.status not in (200, 201, 202):
                    raise RuntimeError("Email provider rejected request")
            return
        if s.vercel:
            logger.warning("Password reset mail is not configured (BREVO_API_KEY missing)")
            return
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=10) as smtp:
            if s.smtp_tls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user,s.smtp_password)
            smtp.send_message(message)
    except Exception as exc:
        # Never log the reset URL, recipient, or provider credentials.
        logger.warning("Password reset email delivery failed: %s", type(exc).__name__)
