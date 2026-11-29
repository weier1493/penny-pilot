from pathlib import Path
from dotenv import dotenv_values
from pydantic import BaseModel, SecretStr, ConfigDict

class ConfigurationError(ValueError):
    pass

class AIConfig(BaseModel):
    model_config = ConfigDict(frozen=True)
    api_key: SecretStr
    base_url: str
    model: str

    @classmethod
    def from_env(cls, path: str | Path | None = None):
        path = Path(path) if path is not None else Path(__file__).resolve().parents[1] / ".env"
        values = dotenv_values(path, interpolate=False)
        key = (values.get("DEEPSEEK_API_KEY") or "").strip()
        url = (values.get("DEEPSEEK_BASE_URL") or "").strip()
        model = (values.get("DEEPSEEK_MODEL") or "").strip()
        if not key or key == "your_api_key_here":
            raise ConfigurationError("请在本地 .env 中填写 DEEPSEEK_API_KEY。")
        if not url or not model:
            raise ConfigurationError("请在 .env 中设置 DEEPSEEK_BASE_URL 和 DEEPSEEK_MODEL。")
        from urllib.parse import urlsplit
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ConfigurationError("DEEPSEEK_BASE_URL 必须是无凭据和查询参数的 HTTPS URL。")
        return cls(api_key=SecretStr(key), base_url=url, model=model)
