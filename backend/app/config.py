from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://autocaptions:autocaptions@postgres:5432/autocaptions"
    redis_url: str = "redis://redis:6379/0"
    backend_port: int = 8000
    backend_cors_origins: str = "http://localhost:5173"

    whisper_model: str = "large-v3"
    whisper_device: str = "cuda"
    whisper_compute_type: str = "float16"

    data_dir: str = "/data"
    project_ttl_hours: int = 48


settings = Settings()
