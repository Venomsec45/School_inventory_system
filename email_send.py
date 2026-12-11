from email.message import EmailMessage
import smtplib
import os
import random

BREVO_SMTP_LOGIN = os.getenv("BREVO_SMTP_LOGIN")
BREVO_SMTP_KEY = os.getenv("BREVO_SMTP_KEY")
SENDER_EMAIL = os.getenv("BREVO_SENDER_EMAIL")

def send_email_test(otp_test: int) -> str:
    if not BREVO_SMTP_LOGIN or not BREVO_SMTP_KEY or not SENDER_EMAIL:
        raise RuntimeError("Set BREVO_SMTP_LOGIN, BREVO_SMTP_KEY and BREVO_SENDER_EMAIL environment variables first.")
    msg = EmailMessage()
    msg["Subject"] = "Test verification code"
    msg["From"] = SENDER_EMAIL
    msg["To"] = "2025-2-01603@lpunetwork.edu.ph"
    msg.set_content(f"Your OTP is {otp_test}. Do not share this to others. If you did not request a new password, kindly ignore this email. Remember that this is just a test email.")
    with smtplib.SMTP("smtp-relay.brevo.com", 587) as smtp:
        smtp.starttls()
        smtp.login(BREVO_SMTP_LOGIN, BREVO_SMTP_KEY)
        smtp.send_message(msg)
        print("Success")

otp = random.randint(100000, 999999)
send_email_test(otp)