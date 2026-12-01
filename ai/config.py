"""AI 服务配置加载与校验。"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, SecretStr


class ConfigurationError(ValueError):
    """表示本地 AI 配置缺失或格式不安全。"""


class AIConfig(BaseModel):
    """不可变的 DeepSeek/OpenAI 兼容接口配置。"""

    model_config = ConfigDict(frozen=True)

    api_key: SecretStr
    base_url: str
    model: str

    @classmethod
    def from_env(cls, path: str | Path | None = None) -> "AIConfig":
        """从项目根目录的 `.env` 加载并校验配置。"""
        env_path = (
            Path(path)
            if path is not None
            else Path(__file__).resolve().parents[1] / ".env"
        )
        values = dotenv_values(env_path, interpolate=False)

        key = (values.get("DEEPSEEK_API_KEY") or "").strip()
        url = (values.get("DEEPSEEK_BASE_URL") or "").strip()
        model = (values.get("DEEPSEEK_MODEL") or "").strip()

        if not key or key == "your_api_key_here":
            raise ConfigurationError(
                "请在本地 .env 中填写 DEEPSEEK_API_KEY。"
            )
        if not url or not model:
            raise ConfigurationError(
                "请在 .env 中设置 DEEPSEEK_BASE_URL "
                "和 DEEPSEEK_MODEL。"
            )

        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ConfigurationError(
                "DEEPSEEK_BASE_URL 必须是无凭据和查询参数的 HTTPS URL。"
            )

        return cls(
            api_key=SecretStr(key),
            base_url=url,
            model=model,
        )
