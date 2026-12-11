from email.message import EmailMessage
import smtplib
import os
import random
import config

def send_email_test(otp_test: int) -> str:
    if not config.BREVO_SMTP_LOGIN or not config.BREVO_SMTP_KEY or not config.SENDER_EMAIL:
        raise RuntimeError("Set BREVO_SMTP_LOGIN, BREVO_SMTP_KEY and SENDER_EMAIL environment variables first.")
    msg = EmailMessage()
    msg["Subject"] = "Test verification code"
    msg["From"] = config.SENDER_EMAIL
    msg["To"] = "2025-2-01603@lpunetwork.edu.ph"
    msg.set_content(f"Your OTP is {otp_test}. Do not share this to others. If you did not request a new password, kindly ignore this email. Remember that this is just a test email.")
    with smtplib.SMTP(config.BREVO_SERVER, config.BREVO_PORT) as smtp:
        smtp.starttls()
        smtp.login(config.BREVO_SMTP_LOGIN, config.BREVO_SMTP_KEY)
        smtp.send_message(msg)
        print("Success")

otp = random.randint(100000, 999999)
send_email_test(otp)