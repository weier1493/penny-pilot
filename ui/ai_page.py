"""AI 智能助手汇总页，组合记账、诊断和 Agent 三个标签页。"""

from PySide6.QtCore import Signal

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QLabel,
    QTabWidget,
    QFrame
)

from ui.ai_bookkeeping import AIBookkeepingPage
from ui.ai_diagnosis import AIDiagnosisPage
from ui.ai_agent import FinancialAgentPage


class AIPage(QWidget):
    """承载所有 AI 功能的容器页面。

    对外只暴露账目保存信号和整页关闭入口，具体 AI 业务由三个子页面处理。
    """

    transaction_saved = Signal()

    def __init__(self, db_path, parent=None):
        super().__init__(parent)

        self.db_path = db_path

        self.init_ui()

    def init_ui(self):
        """创建页面标题、选项卡及三个 AI 子页面。"""

        self.setObjectName(
            "contentPage"
        )

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            32, 28, 32, 28
        )

        layout.setSpacing(18)

        # =========================
        # 页面标题
        # =========================

        title = QLabel(
            "AI 智能助手"
        )

        title.setObjectName(
            "pageTitle"
        )

        layout.addWidget(title)

        subtitle = QLabel(
            "用自然语言管理财务，"
            "让每一笔账目更有价值。"
        )

        subtitle.setObjectName(
            "pageDescription"
        )

        layout.addWidget(subtitle)

        # =========================
        # 选项卡
        # =========================

        self.tabs = QTabWidget()

        self.tabs.setDocumentMode(
            True
        )

        self.tabs.setStyleSheet("""
            QTabWidget::pane {
                border: none;
                background-color: #F3F6F6;
            }

            QTabBar::tab {
                background-color: #E4ECEC;
                color: #526C73;
                padding: 12px 24px;
                margin-right: 6px;
                border-radius: 7px;
                font-size: 15px;
            }

            QTabBar::tab:selected {
                background-color: #286557;
                color: #FFFFFF;
                font-weight: bold;
            }

            QTabBar::tab:hover:!selected {
                background-color: #D8E8E3;
            }
        """)

        # =========================
        # 1. 智能记账
        # =========================

        self.bookkeeping_page = AIBookkeepingPage(
            self.db_path
        )

        self.bookkeeping_page.transaction_saved.connect(
            self.transaction_saved.emit
        )

        self.tabs.addTab(
            self.bookkeeping_page,
            "智能记账"
        )

        # =========================
        # 2. AI 月度消费诊断
        # =========================

        self.diagnosis_page = AIDiagnosisPage(
            self.db_path
        )

        self.tabs.addTab(
            self.diagnosis_page,
            "消费诊断"
        )

        # =========================
        # 3. Agent 财务助手
        # =========================

        self.agent_page = FinancialAgentPage(self.db_path)

        self.tabs.addTab(
            self.agent_page,
            "财务 Agent"
        )

        layout.addWidget(
            self.tabs,
            1
        )

    # =====================================
    # 暂未接入的功能页面
    # =====================================

    def create_placeholder(
        self,
        title_text,
        description
    ):
        """创建统一的未接入功能占位页。"""

        page = QWidget()

        page.setObjectName(
            "contentPage"
        )

        layout = QVBoxLayout(page)

        layout.setContentsMargins(
            0, 10, 0, 10
        )

        card = QFrame()

        card.setObjectName(
            "contentCard"
        )

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            30, 25, 30, 25
        )

        title = QLabel(
            title_text
        )

        title.setObjectName(
            "sectionTitle"
        )

        card_layout.addWidget(title)

        subtitle = QLabel(
            description
        )

        subtitle.setWordWrap(
            True
        )

        subtitle.setObjectName(
            "pageDescription"
        )

        card_layout.addWidget(subtitle)

        tip = QLabel(
            "功能接口待接入"
        )

        tip.setObjectName(
            "placeholder"
        )

        card_layout.addWidget(
            tip,
            1
        )

        layout.addWidget(
            card,
            1
        )

        return page

    # =====================================
    # 安全关闭所有 AI 工作线程
    # =====================================

    def shutdown(self):
        """关闭所有 AI 子页面的工作线程。

        只有三个子页面都成功退出时才返回 True；任一页面拒绝退出时保留主窗口。
        """

        bookkeeping_ok = self.bookkeeping_page.shutdown()

        diagnosis_ok = self.diagnosis_page.shutdown()

        agent_ok = self.agent_page.shutdown()

        return (
            bookkeeping_ok is not False
            and diagnosis_ok is not False
            and agent_ok is not False
        )
