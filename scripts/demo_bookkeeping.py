"""使用临时数据库交互演示自然语言记账；调用真实 API 可能产生费用。"""

from pathlib import Path as _Path
import sys as _sys

_sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from pathlib import Path
from tempfile import TemporaryDirectory

from ai.config import AIConfig, ConfigurationError
from ai.llm_client import LLMClient, LLMError
from ai.bookkeeping import BookkeepingService, DraftError, SaveError
from back.dbmanager import DBmanager


def main() -> int:
    """运行临时数据库记账演示并返回进程退出码。"""

    client = None
    try:
        client = LLMClient(AIConfig.from_env())
        with TemporaryDirectory(prefix="pennypilot-demo-") as folder:
            db = DBmanager(Path(folder) / "demo.db")
            categories = [
                ("餐饮", "expense"),
                ("交通", "expense"),
                ("购物", "expense"),
                ("工资", "income"),
            ]

            for name, kind in categories:
                db.add_category(name, kind)

            service = BookkeepingService(db, client)
            print("临时数据库演示；退出后删除演示数据。每次解析会调用真实 API。")
            print("可用分类：餐饮、交通、购物（支出），工资（收入）。")
            text = input("账目描述：").strip()

            while text:
                draft = service.parse(text)
                print(draft.model_dump_json(indent=2))

                if draft.status == "needs_clarification":
                    text = input(
                        "请结合问题重新输入完整账目（留空退出）："
                    ).strip()
                    service.cancel(draft.draft_id)
                    continue

                if input("确认以上全部账目？输入 YES 保存：").strip() == "YES":
                    rows = service.confirm(
                        draft.draft_id,
                        confirmed=True,
                    )
                    print(f"已保存 {len(rows)} 笔。")
                    print(db.list_transactions())
                else:
                    service.cancel(draft.draft_id)
                    print("已取消，未保存。")
                break

        return 0
    except (ConfigurationError, LLMError, DraftError, SaveError) as exc:
        print(str(exc))
        return 1
    except (KeyboardInterrupt, EOFError):
        print("已退出。")
        return 1
    except Exception:
        print("演示失败，请检查本地环境或数据库。")
        return 1
    finally:
        if client is not None:
            client.close()


if __name__ == "__main__":
    raise SystemExit(main())
