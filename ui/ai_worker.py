"""统一承载 AI 网络与数据库任务的 Qt 后台工作线程。"""

from datetime import date
from queue import Queue

from PySide6.QtCore import QThread, Signal

from ai.config import AIConfig
from ai.llm_client import LLMClient, LLMError

from ai.bookkeeping import (
    BookkeepingService,
    DraftError,
    SaveError
)

from ai.diagnosis import (
    DiagnosisService,
    DiagnosisError
)

from ai.agent import FinancialAgent
from back.analytics import AnalyticsService
from back.dbmanager import DBmanager


class AIWorker(QThread):
    """AI 服务后台工作线程。

    支持任务：
    1. 自然语言记账解析
    2. 确认保存账目
    3. 取消记账草稿
    4. AI 月度消费诊断
    5. 财务 Agent 问答与上下文重置
    """

    succeeded = Signal(str, object)
    failed = Signal(str, str, int)

    def __init__(self, db_path, parent=None):
        super().__init__(parent)

        self.db_path = db_path

        # 任务队列
        self.tasks = Queue()

        # 公共服务
        self.db = None
        self.client = None

        # 各业务服务采用延迟初始化
        self.bookkeeping = None
        self.analytics = None
        self.diagnosis = None
        self.agent = None

    def submit(self, action, payload=None):
        """提交后台任务。"""

        self.tasks.put((action, payload))

    def initialize_services(self):
        """初始化数据库和模型客户端。"""

        if self.db is None:
            self.db = DBmanager(self.db_path)

        if self.client is None:
            config = AIConfig.from_env()
            self.client = LLMClient(config)

    def get_bookkeeping_service(self):
        """获取自然语言记账服务。"""

        self.initialize_services()

        if self.bookkeeping is None:
            self.bookkeeping = BookkeepingService(
                self.db,
                self.client
            )

        return self.bookkeeping

    def get_diagnosis_service(self):
        """获取月度消费诊断服务。"""

        self.initialize_services()

        if self.analytics is None:
            self.analytics = AnalyticsService(
                self.db
            )

        if self.diagnosis is None:
            self.diagnosis = DiagnosisService(
                self.analytics,
                self.client
            )

        return self.diagnosis

    def get_agent_service(self):
        """获取延迟初始化的财务 Agent 服务。"""

        self.initialize_services()

        if self.analytics is None:
            self.analytics = AnalyticsService(self.db)

        if self.agent is None:
            self.agent = FinancialAgent(
                self.db,
                self.analytics,
                self.client
            )

        return self.agent

    def run(self):
        """后台任务循环。"""

        try:

            while True:

                action, payload = self.tasks.get()

                if action == "shutdown":
                    break

                try:

                    # =========================
                    # 1. 自然语言记账解析
                    # =========================

                    if action == "parse":

                        service = self.get_bookkeeping_service()

                        draft = service.parse(
                            payload,
                            today=date.today()
                        )

                        result = draft.model_dump(
                            mode="json"
                        )

                    # =========================
                    # 2. 确认保存账目
                    # =========================

                    elif action == "confirm":

                        service = self.get_bookkeeping_service()

                        result = service.confirm(
                            payload,
                            confirmed=True
                        )

                    # =========================
                    # 3. 取消记账草稿
                    # =========================

                    elif action == "cancel":

                        service = self.get_bookkeeping_service()

                        service.cancel(payload)

                        result = None

                    # =========================
                    # 4. AI 月度消费诊断
                    # =========================

                    elif action == "diagnose":

                        service = self.get_diagnosis_service()

                        month = str(payload).strip()

                        report = service.diagnose(month)

                        result = report.model_dump(
                            mode="json"
                        )

                    elif action == "agent_ask":
                        reply = self.get_agent_service().ask(payload)

                        result = reply.model_dump(
                            mode="json"
                        )

                    elif action == "agent_reset":
                        # 未创建 Agent 时无需读取 API 配置。
                        if self.agent is not None:
                            self.agent.reset()

                        result = None

                    else:

                        raise ValueError(
                            f"不支持的 AI 操作：{action}"
                        )

                    # 返回成功结果
                    self.succeeded.emit(
                        action,
                        result
                    )

                except SaveError as e:

                    self.failed.emit(
                        action,
                        str(e),
                        e.saved_count
                    )

                except (
                    LLMError,
                    DraftError,
                    DiagnosisError,
                    ValueError
                ) as e:

                    self.failed.emit(
                        action,
                        str(e),
                        -1
                    )

                except Exception as e:

                    self.failed.emit(
                        action,
                        (
                            f"操作失败（{type(e).__name__}）。"
                            "请检查配置、依赖和网络。"
                        ),
                        -1
                    )

        finally:

            # 统一释放模型客户端
            if self.client is not None:

                try:
                    self.client.close()

                except Exception:
                    pass

                self.client = None
    def shutdown(self, timeout_ms=10000):
        """安全结束后台线程，并返回是否成功退出。"""

        if not self.isRunning():
            return True

        self.tasks.put(("shutdown", None))

        return self.wait(timeout_ms)
