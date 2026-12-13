from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Where the Backend is. Read from environment variables or the `.env` file."""

    model_config = SettingsConfigDict(env_prefix="BACKEND_", env_file=".env", extra="ignore")

    port: int = 8001
    base_url: str | None = None

    @property
    def api_url(self) -> str:
        """The configured base URL, or the local Backend on the configured port."""
        return self.base_url or f"http://localhost:{self.port}/api"
