import smtplib
from email.message import EmailMessage

from app import config


def send_otp_email(to_email, otp_code, purpose):
    # Development mode: no SMTP details, so print the OTP in the terminal
    if config.SMTP_USER == "" or config.SMTP_PASSWORD == "":
        print(f"[DEV] OTP for {to_email} ({purpose}): {otp_code}")
        return

    message = EmailMessage()
    message["Subject"] = "Your TutorNest verification code"
    message["From"] = config.SMTP_USER
    message["To"] = to_email
    message.set_content(
        f"Your TutorNest OTP is {otp_code}.\n"
        f"It is valid for {config.OTP_MINUTES} minutes. Do not share it with anyone."
    )
    _send(message)


def send_support_update_email(to_email, full_name, ticket_subject, status_label, reply):
    if config.SMTP_USER == "" or config.SMTP_PASSWORD == "":
        print(f"[DEV] Support update for {to_email}: '{ticket_subject}' is {status_label}. Reply: {reply}")
        return

    body = f"Hi {full_name},\n\nThere is an update on your support ticket \"{ticket_subject}\".\n"
    body += f"Status: {status_label}\n"
    if reply:
        body += f"\nMessage from the TutorNest admin:\n{reply}\n"
    body += f"\nOpen TutorNest to see the full conversation: {config.FRONTEND_URL}/support\n"

    message = EmailMessage()
    message["Subject"] = f"Support ticket update: {ticket_subject}"
    message["From"] = config.SMTP_USER
    message["To"] = to_email
    message.set_content(body)
    _send(message)


def send_progress_report_email(to_email, subject, body, pdf_bytes, pdf_name):
    """Progress report (F17). Returns "sent", "failed" or "not_configured"."""
    if config.SMTP_USER == "" or config.SMTP_PASSWORD == "":
        print(f"[DEV] Progress report for {to_email}: {subject}\n{body}")
        return "not_configured"

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config.SMTP_USER
    message["To"] = to_email
    message.set_content(body)
    message.add_attachment(pdf_bytes, maintype="application", subtype="pdf", filename=pdf_name)
    return "sent" if _send(message) else "failed"


def _send(message):
    try:
        with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as server:
            server.login(config.SMTP_USER, config.SMTP_PASSWORD)
            server.send_message(message)
        return True
    except Exception as error:
        # This runs in the background, so the user can't see this error
        print("Could not send email:", error)
        return False