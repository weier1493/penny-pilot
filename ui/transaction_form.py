"""快速记账页面，提供手动新增收入或支出的表单。"""

from decimal import Decimal

from PySide6.QtCore import QDate, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QComboBox,
    QDoubleSpinBox,
    QDateEdit,
    QTextEdit,
    QPushButton,
    QLabel,
    QFrame,
    QMessageBox
)


class TransactionForm(QWidget):
    """新增单笔账目的表单页面。"""

    # 保存成功后向主窗口发送信号
    transaction_saved = Signal()

    def __init__(self, db):
        super().__init__()

        self.db = db

        self.init_ui()
        self.load_categories()

    def init_ui(self):
        """创建收支类型、金额、分类、日期和备注输入控件。"""

        self.setObjectName("contentPage")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(20)

        # 页面标题
        title = QLabel("快速记账")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        subtitle = QLabel("轻松记录每一笔收入与支出。")
        subtitle.setObjectName("pageDescription")
        layout.addWidget(subtitle)

        # 创建表单卡片
        card = QFrame()
        card.setObjectName("contentCard")

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 25, 30, 30)
        card_layout.setSpacing(20)

        heading = QLabel("新增账目")
        heading.setObjectName("sectionTitle")
        card_layout.addWidget(heading)

        form = QFormLayout()
        form.setSpacing(20)

        # 收支类型
        self.kind_input = QComboBox()
        self.kind_input.addItem("支出", "expense")
        self.kind_input.addItem("收入", "income")
        form.addRow("收支类型", self.kind_input)

        # 金额输入框
        self.amount_input = QDoubleSpinBox()
        self.amount_input.setDecimals(2)
        self.amount_input.setRange(0, 9999999.99)
        self.amount_input.setPrefix("¥ ")
        self.amount_input.setSingleStep(1)
        form.addRow("记账金额", self.amount_input)

        # 账目分类
        self.category_input = QComboBox()
        form.addRow("账目分类", self.category_input)

        # 日期选择
        self.date_input = QDateEdit(QDate.currentDate())
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("yyyy-MM-dd")
        form.addRow("记账日期", self.date_input)

        # 备注输入
        self.note_input = QTextEdit()
        self.note_input.setPlaceholderText(
            "记录这笔账目的相关信息……"
        )
        self.note_input.setFixedHeight(100)
        form.addRow("备注", self.note_input)

        card_layout.addLayout(form)

        # 保存按钮
        self.save_button = QPushButton("保存账目")
        self.save_button.setObjectName("primaryButton")
        self.save_button.setMinimumHeight(46)

        card_layout.addWidget(self.save_button)

        layout.addWidget(card)
        layout.addStretch()

        # 绑定交互事件
        self.kind_input.currentIndexChanged.connect(
            self.load_categories
        )

        self.save_button.clicked.connect(
            self.save_transaction
        )

    def load_categories(self):
        """根据收支类型加载数据库中的分类。"""

        kind = self.kind_input.currentData()

        self.category_input.clear()

        try:
            categories = self.db.list_categories(kind=kind)

            for category in categories:
                self.category_input.addItem(
                    category["name"],
                    category["id"]
                )

        except Exception as e:
            QMessageBox.critical(
                self,
                "分类加载失败",
                str(e)
            )

    def save_transaction(self):
        """校验数据并保存账目。"""

        kind = self.kind_input.currentData()

        # 将金额由元转换为整数分
        amount = Decimal(str(self.amount_input.value()))
        amount_cents = int(amount * 100)

        category_id = self.category_input.currentData()

        occurred_on = self.date_input.date().toString(
            "yyyy-MM-dd"
        )

        note = self.note_input.toPlainText().strip()

        # 检查金额
        if amount_cents <= 0:
            QMessageBox.warning(
                self,
                "输入错误",
                "记账金额必须大于 0 元！"
            )
            return

        # 检查分类
        if category_id is None:
            QMessageBox.warning(
                self,
                "输入错误",
                "请选择一个有效的账目分类！"
            )
            return

        # 调用后端接口写入数据库
        try:
            transaction = self.db.add_transaction(
                kind=kind,
                amount_cents=amount_cents,
                category_id=category_id,
                occurred_on=occurred_on,
                note=note
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "保存失败",
                str(e)
            )
            return

        # 清空金额和备注
        self.amount_input.setValue(0)
        self.note_input.clear()

        # 通知主窗口刷新统计数据
        self.transaction_saved.emit()

        QMessageBox.information(
            self,
            "保存成功",
            f"账目已成功保存！\n"
            f"账目编号：{transaction['id']}"
        )
