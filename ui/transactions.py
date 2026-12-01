"""账目明细页面，提供筛选、分页、编辑和删除账目的功能。"""

from decimal import Decimal

from PySide6.QtCore import Qt, QDate, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QPushButton,
    QComboBox,
    QLineEdit,
    QDateEdit,
    QDoubleSpinBox,
    QTextEdit,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QFrame,
    QDialog,
    QCheckBox,
    QMessageBox
)


# =====================================
# 账目编辑窗口
# =====================================

class TransactionEditDialog(QDialog):
    """编辑单笔现有账目的模态对话框。"""

    def __init__(self, db, transaction, parent=None):
        super().__init__(parent)

        self.db = db
        self.transaction = transaction

        self.setWindowTitle("编辑账目")
        self.resize(500, 480)

        self.init_ui()

    def init_ui(self):
        """创建账目编辑表单并载入原有字段。"""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(18)

        title = QLabel("编辑账目")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(15)

        # 收支类型
        self.kind_input = QComboBox()
        self.kind_input.addItem("支出", "expense")
        self.kind_input.addItem("收入", "income")

        index = self.kind_input.findData(
            self.transaction["kind"]
        )
        self.kind_input.setCurrentIndex(index)

        form.addRow("收支类型", self.kind_input)

        # 金额
        self.amount_input = QDoubleSpinBox()
        self.amount_input.setDecimals(2)
        self.amount_input.setRange(
            0.01,
            max(
                9999999.99,
                self.transaction["amount_cents"] / 100
            )
        )
        self.amount_input.setPrefix("¥ ")
        self.amount_input.setValue(
            self.transaction["amount_cents"] / 100
        )

        form.addRow("金额", self.amount_input)

        # 分类
        self.category_input = QComboBox()
        form.addRow("账目分类", self.category_input)

        self.load_categories()

        # 选择原来的分类
        index = self.category_input.findData(
            self.transaction["category_id"]
        )
        if index >= 0:
            self.category_input.setCurrentIndex(index)

        # 日期
        self.date_input = QDateEdit()
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("yyyy-MM-dd")

        self.date_input.setDate(
            QDate.fromString(
                self.transaction["occurred_on"],
                "yyyy-MM-dd"
            )
        )

        form.addRow("日期", self.date_input)

        # 备注
        self.note_input = QTextEdit()
        self.note_input.setPlainText(
            self.transaction["note"]
        )
        self.note_input.setFixedHeight(90)

        form.addRow("备注", self.note_input)

        layout.addLayout(form)

        # 操作按钮
        buttons = QHBoxLayout()

        cancel_button = QPushButton("取消")
        cancel_button.setMinimumHeight(40)
        cancel_button.clicked.connect(self.reject)

        save_button = QPushButton("保存修改")
        save_button.setObjectName("primaryButton")
        save_button.clicked.connect(self.save_changes)

        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)

        layout.addLayout(buttons)

        self.kind_input.currentIndexChanged.connect(
            self.load_categories
        )

    def load_categories(self):
        """按收支类型加载分类，并保留历史账目的停用分类。"""

        kind = self.kind_input.currentData()

        self.category_input.clear()

        categories = self.db.list_categories(kind=kind)

        for category in categories:
            self.category_input.addItem(
                category["name"],
                category["id"]
            )

        # 保留历史账目原有的停用分类
        original_id = self.transaction["category_id"]

        if (
            kind == self.transaction["kind"]
            and self.category_input.findData(original_id) == -1
        ):
            self.category_input.addItem(
                self.transaction["category_name"] + "（已停用）",
                original_id
            )

    def save_changes(self):
        """校验输入并仅提交发生变化的账目字段。"""

        kind = self.kind_input.currentData()

        amount_cents = int(
            Decimal(str(self.amount_input.value())) * 100
        )

        category_id = self.category_input.currentData()

        occurred_on = self.date_input.date().toString(
            "yyyy-MM-dd"
        )

        note = self.note_input.toPlainText().strip()

        if amount_cents <= 0:
            QMessageBox.warning(
                self, "输入错误", "金额必须大于0元。"
            )
            return

        if category_id is None:
            QMessageBox.warning(
                self, "输入错误", "请选择有效分类。"
            )
            return

        new_values = {
            "kind": kind,
            "amount_cents": amount_cents,
            "category_id": category_id,
            "occurred_on": occurred_on,
            "note": note
        }

        # 只更新发生变化的字段
        changes = {
            key: value
            for key, value in new_values.items()
            if value != self.transaction[key]
        }

        try:
            if changes:
                self.db.update_transaction(
                    self.transaction["id"],
                    **changes
                )

        except Exception as e:
            QMessageBox.critical(
                self, "修改失败", str(e)
            )
            return

        self.accept()


# =====================================
# 账目明细页面
# =====================================

class TransactionsPage(QWidget):
    """可筛选和分页管理历史账目的页面。"""

    # 账目发生变化时通知主窗口
    transactions_changed = Signal()

    def __init__(self, db):
        super().__init__()

        self.db = db
        self.page_size = 20
        self.current_page = 1
        self.total = 0

        self.init_ui()
        self.load_categories()
        self.refresh()

    def init_ui(self):
        """创建筛选区、账目表格、分页和操作按钮。"""

        self.setObjectName("contentPage")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)

        # 页面标题
        title = QLabel("账目明细")
        title.setObjectName("pageTitle")
        layout.addWidget(title)

        subtitle = QLabel(
            "查询、筛选、编辑和管理每一笔历史账目。"
        )
        subtitle.setObjectName("pageDescription")
        layout.addWidget(subtitle)

        # =========================
        # 筛选区域
        # =========================

        filter_card = QFrame()
        filter_card.setObjectName("contentCard")

        filter_layout = QVBoxLayout(filter_card)
        filter_layout.setContentsMargins(20, 18, 20, 18)
        filter_layout.setSpacing(12)

        # 第一行：类型、分类和关键词
        row1 = QHBoxLayout()
        row1.setSpacing(12)

        self.kind_filter = QComboBox()
        self.kind_filter.addItem("全部类型", None)
        self.kind_filter.addItem("收入", "income")
        self.kind_filter.addItem("支出", "expense")

        self.category_filter = QComboBox()

        self.keyword_input = QLineEdit()
        self.keyword_input.setPlaceholderText(
            "搜索备注或分类名称"
        )

        row1.addWidget(self.kind_filter)
        row1.addWidget(self.category_filter)
        row1.addWidget(self.keyword_input, 1)

        filter_layout.addLayout(row1)

        # 第二行：日期筛选
        row2 = QHBoxLayout()
        row2.setSpacing(10)

        self.date_enabled = QCheckBox("限定日期")

        today = QDate.currentDate()

        self.start_date = QDateEdit(
            QDate(today.year(), today.month(), 1)
        )
        self.start_date.setCalendarPopup(True)
        self.start_date.setDisplayFormat("yyyy-MM-dd")
        self.start_date.setEnabled(False)

        self.end_date = QDateEdit(today)
        self.end_date.setCalendarPopup(True)
        self.end_date.setDisplayFormat("yyyy-MM-dd")
        self.end_date.setEnabled(False)

        self.date_enabled.toggled.connect(
            self.start_date.setEnabled
        )
        self.date_enabled.toggled.connect(
            self.end_date.setEnabled
        )

        search_button = QPushButton("查询")
        search_button.setObjectName("primaryButton")
        search_button.clicked.connect(self.search)

        reset_button = QPushButton("重置")
        reset_button.clicked.connect(self.reset_filters)

        row2.addWidget(self.date_enabled)
        row2.addWidget(self.start_date)
        row2.addWidget(QLabel("至"))
        row2.addWidget(self.end_date)
        row2.addStretch()
        row2.addWidget(reset_button)
        row2.addWidget(search_button)

        filter_layout.addLayout(row2)

        layout.addWidget(filter_card)

        # =========================
        # 账目表格
        # =========================

        table_card = QFrame()
        table_card.setObjectName("contentCard")

        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(18, 18, 18, 18)
        table_layout.setSpacing(15)

        table_title = QLabel("交易记录")
        table_title.setObjectName("sectionTitle")
        table_layout.addWidget(table_title)

        self.table = QTableWidget()
        self.table.setColumnCount(6)

        self.table.setHorizontalHeaderLabels([
            "编号",
            "日期",
            "收支类型",
            "分类",
            "金额（元）",
            "备注"
        ])

        # 禁止直接修改表格内容
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        # 点击任意单元格时选中整行
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )

        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(44)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            5, QHeaderView.ResizeMode.Stretch
        )

        # 表格独立样式
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #FFFFFF;
                alternate-background-color: #F7FAFA;
                border: 1px solid #E4ECEC;
                border-radius: 6px;
                selection-background-color: #DCEFE8;
                selection-color: #18343D;
            }

            QHeaderView::section {
                background-color: #EDF3F2;
                color: #526C73;
                border: none;
                padding: 12px;
                font-weight: bold;
            }

            QTableWidget::item {
                padding: 6px;
            }
        """)

        table_layout.addWidget(self.table, 1)

        # =========================
        # 底部操作区
        # =========================

        bottom = QHBoxLayout()

        self.page_label = QLabel("共 0 条账目")

        self.previous_button = QPushButton("上一页")
        self.previous_button.clicked.connect(
            self.previous_page
        )

        self.next_button = QPushButton("下一页")
        self.next_button.clicked.connect(
            self.next_page
        )

        self.edit_button = QPushButton("编辑账目")
        self.edit_button.setObjectName("primaryButton")
        self.edit_button.clicked.connect(self.edit_selected)

        self.delete_button = QPushButton("删除账目")
        self.delete_button.clicked.connect(
            self.delete_selected
        )

        self.delete_button.setStyleSheet("""
            QPushButton {
                color: #C55555;
                background-color: #FFF1F1;
                border: 1px solid #F0D5D5;
                border-radius: 8px;
                padding: 10px 16px;
            }

            QPushButton:hover {
                background-color: #FBE0E0;
            }
        """)

        bottom.addWidget(self.page_label)
        bottom.addStretch()
        bottom.addWidget(self.previous_button)
        bottom.addWidget(self.next_button)
        bottom.addWidget(self.edit_button)
        bottom.addWidget(self.delete_button)

        table_layout.addLayout(bottom)

        layout.addWidget(table_card, 1)

        # 绑定事件
        self.kind_filter.currentIndexChanged.connect(
            self.on_kind_changed
        )

        self.category_filter.currentIndexChanged.connect(
            self.search
        )

        self.keyword_input.returnPressed.connect(
            self.search
        )

        # 双击表格也可以编辑账目
        self.table.cellDoubleClicked.connect(
            lambda row, column: self.edit_selected()
        )

    def load_categories(self):
        """加载筛选区域中的分类。"""

        kind = self.kind_filter.currentData()

        previous_category = self.category_filter.currentData()

        self.category_filter.blockSignals(True)
        self.category_filter.clear()

        self.category_filter.addItem("全部分类", None)

        try:
            categories = self.db.list_categories(
                kind=kind,
                active_only=False
            )

            for category in categories:
                self.category_filter.addItem(
                    category["name"],
                    category["id"]
                )

            index = self.category_filter.findData(
                previous_category
            )

            if index >= 0:
                self.category_filter.setCurrentIndex(index)

        finally:
            self.category_filter.blockSignals(False)

    def on_kind_changed(self):
        """收支类型变化后刷新分类选项并重新查询。"""

        self.load_categories()
        self.search()

    def search(self):
        """重新查询并返回第一页。"""

        self.current_page = 1
        self.refresh()

    def reset_filters(self):
        """恢复默认筛选条件。"""

        self.kind_filter.blockSignals(True)
        self.kind_filter.setCurrentIndex(0)
        self.kind_filter.blockSignals(False)

        self.load_categories()

        self.category_filter.blockSignals(True)
        self.category_filter.setCurrentIndex(0)
        self.category_filter.blockSignals(False)

        self.keyword_input.clear()
        self.date_enabled.setChecked(False)

        today = QDate.currentDate()

        self.start_date.setDate(
            QDate(today.year(), today.month(), 1)
        )
        self.end_date.setDate(today)

        self.search()

    def refresh(self):
        """从数据库读取账目并刷新表格。"""

        try:
            kind = self.kind_filter.currentData()
            category_id = self.category_filter.currentData()
            keyword = self.keyword_input.text().strip()

            start_date = None
            end_date = None

            if self.date_enabled.isChecked():
                start_date = self.start_date.date().toString(
                    "yyyy-MM-dd"
                )

                end_date = self.end_date.date().toString(
                    "yyyy-MM-dd"
                )

                if start_date > end_date:
                    QMessageBox.warning(
                        self,
                        "日期错误",
                        "开始日期不能晚于结束日期。"
                    )
                    return

            while True:
                offset = (
                    (self.current_page - 1)
                    * self.page_size
                )

                result = self.db.list_transactions(
                    start_date=start_date,
                    end_date=end_date,
                    kind=kind,
                    category_id=category_id,
                    keyword=keyword or None,
                    limit=self.page_size,
                    offset=offset
                )

                self.total = result["total"]

                total_pages = max(
                    1,
                    (self.total + self.page_size - 1)
                    // self.page_size
                )

                # 删除最后一页记录后自动返回有效页面
                if self.current_page > total_pages:
                    self.current_page = total_pages
                    continue

                break

            records = result["items"]

            self.table.clearSelection()
            self.table.setRowCount(len(records))

            for row, record in enumerate(records):

                is_income = record["kind"] == "income"

                kind_text = "收入" if is_income else "支出"

                amount = Decimal(
                    record["amount_cents"]
                ) / 100

                sign = "+" if is_income else "-"

                values = [
                    str(record["id"]),
                    record["occurred_on"],
                    kind_text,
                    record["category_name"],
                    f"{sign}{amount:,.2f}",
                    record["note"]
                ]

                for column, value in enumerate(values):

                    item = QTableWidgetItem(str(value))

                    if column == 0:
                        item.setData(
                            Qt.ItemDataRole.UserRole,
                            record["id"]
                        )

                    if column < 5:
                        item.setTextAlignment(
                            Qt.AlignmentFlag.AlignCenter
                        )

                    if column == 4:
                        color = (
                            "#218C77"
                            if is_income
                            else "#C46D45"
                        )

                        item.setForeground(QColor(color))

                    self.table.setItem(row, column, item)

            self.page_label.setText(
                f"共 {self.total} 条账目 · "
                f"第 {self.current_page}/{total_pages} 页"
            )

            self.previous_button.setEnabled(
                self.current_page > 1
            )

            self.next_button.setEnabled(
                self.current_page < total_pages
            )

            self.edit_button.setEnabled(bool(records))
            self.delete_button.setEnabled(bool(records))

        except Exception as e:
            QMessageBox.critical(
                self,
                "账目加载失败",
                str(e)
            )

    def previous_page(self):
        """切换到上一页账目。"""

        if self.current_page > 1:
            self.current_page -= 1
            self.refresh()

    def next_page(self):
        """切换到下一页账目。"""

        if self.current_page * self.page_size < self.total:
            self.current_page += 1
            self.refresh()

    def selected_id(self):
        """获取当前选中的账目编号。"""

        row = self.table.currentRow()

        if row < 0 or not self.table.selectedItems():
            QMessageBox.warning(
                self,
                "提示",
                "请先选择一条账目。"
            )
            return None

        item = self.table.item(row, 0)

        return item.data(Qt.ItemDataRole.UserRole)

    def edit_selected(self):
        """编辑当前选中的账目。"""

        transaction_id = self.selected_id()

        if transaction_id is None:
            return

        try:
            transaction = self.db.get_transaction(
                transaction_id
            )

            dialog = TransactionEditDialog(
                self.db,
                transaction,
                self
            )

            if dialog.exec() == QDialog.DialogCode.Accepted:

                self.refresh()

                self.transactions_changed.emit()

                QMessageBox.information(
                    self,
                    "操作成功",
                    "账目信息已更新！"
                )

        except Exception as e:
            QMessageBox.critical(
                self,
                "编辑失败",
                str(e)
            )

    def delete_selected(self):
        """删除选中的账目。"""

        transaction_id = self.selected_id()

        if transaction_id is None:
            return

        answer = QMessageBox.question(
            self,
            "确认删除",
            "确定删除这笔账目吗？\n删除后将无法恢复。",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            self.db.delete_transaction(transaction_id)

            self.refresh()

            self.transactions_changed.emit()

            QMessageBox.information(
                self,
                "删除成功",
                "账目已删除。"
            )

        except Exception as e:
            QMessageBox.critical(
                self,
                "删除失败",
                str(e)
            )
