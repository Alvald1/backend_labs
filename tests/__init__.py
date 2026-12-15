import os
import secrets

# Импорт приложения создаёт Settings. Ключ и отправка событий изолированы от .env.
os.environ["JWT_SECRET"] = secrets.token_hex(32)
os.environ["SENTRY_DSN"] = ""
os.environ["STORAGE_BACKEND"] = "database"

os.environ["REDIS__REGISTER_LIMIT"] = "10"
os.environ["REDIS__LOGIN_LIMIT"] = "3"
os.environ["MAX_PRODUCT_STOCK"] = "1000"

BASE = "/api/v1"
PASSWORD = "student-test-password"
