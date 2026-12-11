import os
from dotenv import load_dotenv

load_dotenv()

def require(name: str) -> str:
    """Stop the app early if a needed setting is missing."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing setting: {name} (check your .env)")
    return value


DB_HOST: str = os.getenv("DB_HOST", "127.0.0.1")       # default if missing
DB_PORT: int = int(os.getenv("DB_PORT", "3306"))
DB_NAME: str = require("DB_NAME")
DB_USER: str = require("DB_USER")
DB_PASSWORD: str = require("DB_PASSWORD")

BREVO_PORT: int = require("BREVO_PORT")
BREVO_SERVER: str = require("BREVO_SERVER")
BREVO_SMTP_LOGIN: str = require("BREVO_SMTP_LOGIN")
BREVO_SMTP_KEY: str = require("BREVO_SMTP_KEY")
SENDER_EMAIL: str = require("SENDER_EMAIL")

REDIS_HOST: str = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT: int = int(os.getenv("REDIS_PORT", "6379"))