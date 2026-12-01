"""对 OpenAI 兼容聊天接口的安全封装。"""

import json

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    OpenAI,
)

from .config import AIConfig


class LLMError(RuntimeError):
    """可安全展示给用户的模型错误，不包含 SDK 响应正文。"""


class LLMClient:
    """提供文本、JSON 和 Function Calling 三类请求入口。"""

    def __init__(self, config: AIConfig):
        self._model = config.model
        self._client = OpenAI(
            api_key=config.api_key.get_secret_value(),
            base_url=config.base_url,
            timeout=30.0,
            max_retries=0,
        )

    def close(self) -> None:
        """关闭底层 HTTP 客户端。"""
        self._client.close()

    # =========================
    # 通用文本请求
    # =========================

    def _generate(
        self,
        prompt: str,
        system: str,
        json_mode: bool,
    ) -> str:
        """执行一次非流式请求，并统一处理空响应和脱敏错误。"""
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt 必须是非空字符串。")
        if not isinstance(system, str):
            raise ValueError("system 必须是字符串。")

        options = {}
        if json_mode:
            options["response_format"] = {"type": "json_object"}
            system += (
                "\nReturn only a valid JSON object. "
                'Example: {"result": "text"}.'
            )

        error = None
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=2048,
                **options,
            )
        except APITimeoutError:
            error = "模型请求超时，请稍后重试。"
        except APIConnectionError:
            error = "无法连接模型服务，请检查网络。"
        except APIError:
            error = "模型 API 请求失败，请检查本地配置、额度和服务状态。"

        if error:
            raise LLMError(error)
        if not response.choices:
            raise LLMError("模型返回空响应。")

        choice = response.choices[0]
        if choice.finish_reason != "stop":
            raise LLMError("模型未正常完成响应，内容可能被截断或拒绝。")

        content = choice.message.content
        if not isinstance(content, str) or not content.strip():
            raise LLMError("模型返回空内容。")

        return content.strip()

    def generate_text(
        self,
        prompt: str,
        *,
        system: str = "You are a helpful assistant.",
    ) -> str:
        """生成普通文本响应。"""
        return self._generate(prompt, system, False)

    def generate_json(
        self,
        prompt: str,
        *,
        system: str = "You are a helpful assistant.",
    ) -> dict:
        """生成并解析单个 JSON 对象。"""
        content = self._generate(prompt, system, True)
        try:
            result = json.loads(
                content,
                parse_constant=lambda _: (
                    (_ for _ in ()).throw(ValueError())
                ),
            )
        except ValueError:
            raise LLMError("模型返回无效 JSON。") from None

        if not isinstance(result, dict):
            raise LLMError("模型 JSON 输出必须是对象。")
        return result

    # =========================
    # Function Calling
    # =========================

    def chat_tools(
        self,
        messages: list[dict],
        tools: list[dict],
    ) -> dict:
        """执行一次有界、非流式的工具调用步骤，不自动重试。"""
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=messages,
                tools=tools,
                max_tokens=2048,
                extra_body={"thinking": {"type": "disabled"}},
            )
        except APIError:
            raise LLMError(
                "财务助手请求失败，请检查网络、配置和服务状态。"
            ) from None

        if (
            not response.choices
            or response.choices[0].finish_reason
            not in ("stop", "tool_calls")
        ):
            raise LLMError("财务助手返回空响应或未完整响应。")

        return response.choices[0].message.model_dump(exclude_none=True)
