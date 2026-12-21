from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration loaded from environment variables.

    A `.env` file is loaded automatically by python-dotenv when present.
    Never store real credentials in version control; see `.env.example`.
    """

    DATABASE_URL: str = "postgresql+psycopg2://ticketadmin@127.0.0.1:5432/ticket_sales"
    APP_ENV: str = "development"
    PORT: int = 8000

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
