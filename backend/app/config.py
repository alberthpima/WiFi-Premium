from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_secret_key: str
    access_token_expire_minutes: int = 480
    cookie_secure: bool = True

    database_url: str
    redis_url: str

    nce_host: str
    nce_port: int = 26335
    nce_username: str
    nce_password: str
    nce_verify_ssl: bool = True

    @property
    def nce_base_url(self) -> str:
        return f"https://{self.nce_host}:{self.nce_port}"


settings = Settings()
