import os
from dotenv import load_dotenv

load_dotenv()

class Config:
  SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
  DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
  DB_PORT = int(os.getenv("DB_PORT", "3308"))
  DB_USER = os.getenv("DB_USER", "root")
  DB_PASSWORD = os.getenv("DB_PASSWORD", "")
  DB_NAME = os.getenv("DB_NAME", "comic_story_hub_aaron")

  ADMIN_USER = os.getenv("ADMIN_USER", "aaron")
  ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "")


