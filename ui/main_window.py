"""PennyPilot 主窗口，负责页面导航、服务初始化和页面间刷新联动。"""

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

from back.dbmanager import DBmanager
from back.analytics import AnalyticsService

from ui.dashboard import DashboardPage
from ui.transaction_form import TransactionForm
from ui.transactions import TransactionsPage
from ui.budget import BudgetPage
from ui.ai_page import AIPage


class MainWindow(QMainWindow):
    """应用主窗口。

    持有数据库和统计服务，创建五个业务页面，并在数据变化后统一刷新。
    """

    def __init__(self):
        super().__init__()

        self.setWindowTitle(

            "PennyPilot · 智能记账助手"

        )

        self.resize(1200, 800)

        self.setMinimumSize(900, 600)

        # =========================
        # 初始化后端服务
        # =========================

        self.db_path = (

            Path(__file__).resolve().parent.parent

            / "pennypilot.db"

        )

        self.db = DBmanager(

            self.db_path

        )

        self.analytics = AnalyticsService(

            self.db

        )

        self.init_categories()

        self.init_ui()

    def init_categories(self):
        """初始化默认账目分类。"""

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
        """创建侧边导航、业务页面和页面间的数据联动。"""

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
        # 初始化各个业务页面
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

        # 接入 AI 智能助手
        self.ai_page = AIPage(

            self.db_path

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

        footer = QLabel(

            "PennyPilot  ·  V0.6"

        )

        footer.setObjectName("subtitle")

        sidebar_layout.addWidget(footer)

        # =========================
        # 页面之间的数据联动
        # =========================

        # 手动新增账目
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

        # AI 智能记账
        self.ai_page.transaction_saved.connect(

            self.refresh_all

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
        """切换功能页面。"""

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
        """账目修改或删除后刷新统计。"""

        self.dashboard_page.refresh()

        self.budget_page.refresh()

    def refresh_all(self):
        """新增账目后刷新所有相关页面。"""

        self.dashboard_page.refresh()

        self.transactions_page.refresh()

        self.budget_page.refresh()

    def closeEvent(self, event):
        """关闭窗口前安全释放 AI 线程；任一线程未退出时取消关闭。"""

        if self.ai_page.shutdown():

            event.accept()

        else:

            event.ignore()
