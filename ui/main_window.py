
from pathlib import Path

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QFrame,
    QButtonGroup
)

from dbmanager import DBmanager
from analytics import AnalyticsService

from ui.dashboard import DashboardPage
from ui.transaction_form import TransactionForm
from ui.transactions import TransactionsPage
from ui.budget import BudgetPage


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "PennyPilot · 智能记账助手"
        )

        self.resize(1200, 800)
        self.setMinimumSize(900, 600)

        # 初始化数据库
        db_path = (
            Path(__file__).resolve().parent.parent
            / "pennypilot.db"
        )

        self.db = DBmanager(db_path)

        # 初始化统计服务
        self.analytics = AnalyticsService(
            self.db
        )

        # 初始化默认分类
        self.init_categories()

        # 初始化界面
        self.init_ui()

    def init_categories(self):

        defaults = {

            "expense": [
                "餐饮",
                "交通",
                "购物",
                "学习",
                "娱乐",
                "生活用品",
                "医疗",
                "其他支出"
            ],

            "income": [
                "生活费",
                "工资",
                "奖学金",
                "兼职",
                "其他收入"
            ]
        }

        for kind, names in defaults.items():

            existing = self.db.list_categories(
                kind=kind,
                active_only=False
            )

            if not existing:

                for name in names:

                    self.db.add_category(
                        name=name,
                        kind=kind
                    )

    def init_ui(self):

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)

        main_layout.setContentsMargins(
            0, 0, 0, 0
        )

        main_layout.setSpacing(0)

        # =========================
        # 左侧导航栏
        # =========================

        sidebar = QFrame()

        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)

        sidebar_layout = QVBoxLayout(sidebar)

        sidebar_layout.setContentsMargins(
            16, 28, 16, 20
        )

        sidebar_layout.setSpacing(12)

        logo = QLabel("PennyPilot")

        logo.setObjectName("logo")

        sidebar_layout.addWidget(logo)

        subtitle = QLabel("你的智能财务伙伴")

        subtitle.setObjectName("subtitle")

        sidebar_layout.addWidget(subtitle)

        sidebar_layout.addSpacing(25)

        # =========================
        # 页面容器
        # =========================

        self.pages = QStackedWidget()

        self.nav_group = QButtonGroup(self)

        self.nav_group.setExclusive(True)

        self.nav_buttons = []

        # =========================
        # 创建功能页面
        # =========================

        self.dashboard_page = DashboardPage(
            self.db,
            self.analytics
        )

        self.transaction_form = TransactionForm(
            self.db
        )

        self.transactions_page = TransactionsPage(
            self.db
        )

        self.budget_page = BudgetPage(
            self.db,
            self.analytics
        )

        self.ai_page = self.create_placeholder(
            "AI 智能助手",
            "让人工智能帮助你理解消费。"
        )

        page_list = [

            (
                "财务总览",
                self.dashboard_page
            ),

            (
                "快速记账",
                self.transaction_form
            ),

            (
                "账目明细",
                self.transactions_page
            ),

            (
                "预算管理",
                self.budget_page
            ),

            (
                "AI 智能助手",
                self.ai_page
            )
        ]

        # =========================
        # 创建导航按钮
        # =========================

        for index, (name, page) in enumerate(
            page_list
        ):

            button = QPushButton(name)

            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setFixedHeight(46)

            self.nav_group.addButton(
                button, index
            )

            sidebar_layout.addWidget(button)

            self.nav_buttons.append(button)

            button.clicked.connect(
                lambda checked=False, i=index:
                self.switch_page(i)
            )

            self.pages.addWidget(page)

        sidebar_layout.addStretch()

        footer = QLabel("PennyPilot  ·  V0.5")

        footer.setObjectName("subtitle")

        sidebar_layout.addWidget(footer)

        # =========================
        # 页面数据联动
        # =========================

        # 新增账目
        self.transaction_form.transaction_saved.connect(
            self.refresh_all
        )

        # 修改或删除账目
        self.transactions_page.transactions_changed.connect(
            self.refresh_finance
        )

        # 修改预算
        self.budget_page.budgets_changed.connect(
            self.dashboard_page.refresh
        )

        # =========================
        # 组合界面
        # =========================

        main_layout.addWidget(sidebar)

        main_layout.addWidget(
            self.pages, 1
        )

        self.switch_page(0)

    def switch_page(self, index):

        self.pages.setCurrentIndex(index)

        self.nav_buttons[index].setChecked(
            True
        )

        # 财务总览
        if index == 0:

            self.dashboard_page.refresh()

        # 快速记账
        elif index == 1:

            self.transaction_form.load_categories()

        # 账目明细
        elif index == 2:

            self.transactions_page.load_categories()

            self.transactions_page.refresh()

        # 预算管理
        elif index == 3:

            self.budget_page.refresh()

    def refresh_finance(self):
        """账目发生变化后刷新财务与预算。"""

        self.dashboard_page.refresh()

        self.budget_page.refresh()

    def refresh_all(self):
        """新增账目后刷新全部相关页面。"""

        self.dashboard_page.refresh()

        self.transactions_page.refresh()

        self.budget_page.refresh()

    def create_placeholder(
        self, name, description
    ):

        page = QWidget()

        page.setObjectName("contentPage")

        layout = QVBoxLayout(page)

        layout.setContentsMargins(
            32, 28, 32, 28
        )

        layout.setSpacing(20)

        title = QLabel(name)

        title.setObjectName("pageTitle")

        layout.addWidget(title)

        subtitle = QLabel(description)

        subtitle.setObjectName(
            "pageDescription"
        )

        layout.addWidget(subtitle)

        panel = QFrame()

        panel.setObjectName("contentCard")

        panel_layout = QVBoxLayout(panel)

        tip = QLabel("功能模块待接入")

        tip.setObjectName("placeholder")

        panel_layout.addWidget(tip)

        layout.addWidget(panel, 1)

        return page
