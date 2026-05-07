import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    redis_url: str = "redis://localhost:6379/0"
    output_dir: str = os.path.join(os.getcwd(), "output")
    model_size: str = "large-v3"
    device: str = "cpu"
    compute_type: str = "int8"
    cpu_threads: int = 8
    pause_threshold: float = 2.5
    en_word_threshold: int = 4
    cookies_file: str = ""

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
