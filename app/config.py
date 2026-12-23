from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    bot_token: str
    database_url: str
    admin_ids: str = ""
    web_app_url: str = ""
    archive_chat_id: str = ""
    # «🛠 Yordamchi» bo'limi (faqat bosh admin): Instagram, YouTube va 20 MB dan katta videolar
    instagram_app_id: str = ""
    instagram_app_secret: str = ""
    instagram_config_id: str = ""
    google_client_id: str = ""
    google_client_secret: str = ""
    tg_api_id: str = ""
    tg_api_hash: str = ""
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
    @property
    def admins(self) -> set[int]:
        return {int(x.strip()) for x in self.admin_ids.split(",") if x.strip()}

settings = Settings()
