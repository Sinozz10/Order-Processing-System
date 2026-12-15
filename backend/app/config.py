import os
from dotenv import load_dotenv

load_dotenv()  # loads backend/.env if present; Docker env vars override it automatically

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "bookstore_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "bookstore_dev_password")
DB_NAME = os.getenv("DB_NAME", "order_processing")

JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me-at-least-32-bytes-long")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "120"))

