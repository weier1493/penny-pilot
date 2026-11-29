from pathlib import Path as _Path
import sys as _sys
_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
"""手动运行会发送一次真实 API 请求，可能产生费用。"""
from ai.config import AIConfig, ConfigurationError
from ai.llm_client import LLMClient, LLMError

def main():
    client = None
    try:
        client = LLMClient(AIConfig.from_env())
        client.generate_text("Reply with OK.")
        print("DeepSeek 连接成功，已收到非空响应。")
        return 0
    except (ConfigurationError, LLMError) as exc:
        print(str(exc))
        return 1
    except Exception:
        print("连通性检查失败，请检查依赖与本地配置。")
        return 1
    finally:
        if client is not None:
            client.close()

if __name__ == "__main__":
    raise SystemExit(main())
