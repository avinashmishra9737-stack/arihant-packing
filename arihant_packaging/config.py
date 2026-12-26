import os

# Copy .env.example to .env if desired, or set these variables in Windows.
# Never put a real production password into source control.
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "arihant_packaging_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "Mohit2005")

SECRET_KEY = os.getenv("SECRET_KEY", "change-this-development-secret")
