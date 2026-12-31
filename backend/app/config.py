import os
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "tutornest")
SESSION_MINUTES = int(os.getenv("SESSION_MINUTES", "60"))
OTP_MINUTES = int(os.getenv("OTP_MINUTES", "5"))
OTP_MAX_ATTEMPTS = 5
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

REFERRAL_CREDIT_AMOUNT = int(os.getenv("REFERRAL_CREDIT_AMOUNT", "200"))
DEMO_TOOLS_ENABLED = os.getenv("DEMO_TOOLS_ENABLED", "false").lower() == "true"

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")

# Uploaded verification documents are saved here (this folder is not committed to git)
UPLOAD_DIR = os.getenv(
    "UPLOAD_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "uploads")
)
MAX_FILE_MB = 5
MAX_FILES_PER_REQUEST = 5
ALLOWED_FILE_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg"]

# AI chatbot (F12). AI_PROVIDER is "gemini" or "groq"; put the matching API key in .env.
# Without a key the chatbot still works: it answers from the FAQ list only.
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
AI_TIMEOUT_SECONDS = 15

# Class scheduling (F18). Class times are typed and shown in Bangladesh time (UTC+6, no
# daylight saving), and saved in the database in UTC like every other date.
CLASS_UTC_OFFSET_HOURS = 6
CLASS_TIMEZONE_NAME = "Asia/Dhaka"

# Public holidays come from NagerAPI (free, no API key): https://date.nager.at
NAGER_API_URL = "https://date.nager.at/api/v3/PublicHolidays/{year}/{country}"
HOLIDAY_COUNTRY = os.getenv("HOLIDAY_COUNTRY", "BD")   # ISO country code
HOLIDAY_CACHE_DAYS = 7               # ask NagerAPI again after this many days
NAGER_TIMEOUT_SECONDS = 10

# Parent progress reports (F17). Sent automatically after the 15th and the last day of each
# month, while the backend is running. Set REPORT_AUTO_ENABLED=false to turn that off.
REPORT_AUTO_ENABLED = os.getenv("REPORT_AUTO_ENABLED", "true").lower() == "true"
REPORT_CHECK_MINUTES = 60

# Video rooms (R9) and attendance (R20)
JITSI_DOMAIN = os.getenv("JITSI_DOMAIN", "meet.jit.si")   # server that hosts the video calls
CLASS_JOIN_EARLY_MINUTES = 10    # room and check-in open this long before a class
CLASS_JOIN_LATE_MINUTES = 15     # room stays open this long after a class
CHECKOUT_EARLY_MINUTES = 10      # check-out opens this long before the end
CHECKOUT_LATE_HOURS = 2          # and closes this long after it
