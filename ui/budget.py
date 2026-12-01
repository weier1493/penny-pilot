"""预算管理页面，用于设置和跟踪月度分类预算。"""

from decimal import Decimal

from PySide6.QtCore import Qt, QDate, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLabel,
    QPushButton,
    QFrame,
    QComboBox,
    QDoubleSpinBox,
    QProgressBar,
    QScrollArea,
    QDialog,
    QMessageBox
)


def format_money(cents):
    """将整数分转换为金额显示文本。"""

    return f"¥ {Decimal(cents) / 100:,.2f}"


# =====================================
# 预算设置窗口
# =====================================

class BudgetDialog(QDialog):
    """新增或修改单条分类预算的对话框。"""

    def __init__(
        self, db, month, budget=None, parent=None
    ):
        super().__init__(parent)

        self.db = db
        self.month = month
        self.budget = budget

        self.setWindowTitle(
            "修改预算" if budget else "设置预算"
        )

        self.resize(460, 280)

        self.init_ui()

    def init_ui(self):
        """创建预算月份、分类和金额输入区域。"""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        title = QLabel(
            "修改分类预算"
            if self.budget
            else "设置分类预算"
        )

        title.setObjectName("sectionTitle")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(18)

        # 预算月份
        month_label = QLabel(self.month)
        form.addRow("预算月份", month_label)

        # 支出分类
        self.category_input = QComboBox()

        categories = self.db.list_categories(
            kind="expense"
        )

        for category in categories:

            self.category_input.addItem(
                category["name"],
                category["id"]
            )

        form.addRow(
            "支出分类",
            self.category_input
        )

        # 预算金额
        self.amount_input = QDoubleSpinBox()

        self.amount_input.setDecimals(2)

        self.amount_input.setRange(
            0, 9999999.99
        )

        self.amount_input.setPrefix("¥ ")
        self.amount_input.setSingleStep(50)

        form.addRow(
            "预算金额",
            self.amount_input
        )

        # 编辑已有预算
        if self.budget:

            category_id = self.budget[
                "category_id"
            ]

            index = self.category_input.findData(
                category_id
            )

            if index == -1:

                self.category_input.addItem(
                    self.budget["category_name"]
                    + "（已停用）",
                    category_id
                )

                index = self.category_input.findData(
                    category_id
                )

            self.category_input.setCurrentIndex(
                index
            )

            self.category_input.setEnabled(False)

            old_amount = (
                self.budget["amount_cents"] / 100
            )

            self.amount_input.setMaximum(
                max(9999999.99, old_amount)
            )

            self.amount_input.setValue(
                old_amount
            )

        layout.addLayout(form)

        tip = QLabel(
            "同一分类每月只能设置一条预算，"
            "再次设置将更新原预算金额。"
        )

        tip.setWordWrap(True)
        tip.setObjectName("pageDescription")

        layout.addWidget(tip)

        buttons = QHBoxLayout()

        cancel_button = QPushButton("取消")
        cancel_button.clicked.connect(
            self.reject
        )

        save_button = QPushButton("保存预算")
        save_button.setObjectName(
            "primaryButton"
        )

        save_button.clicked.connect(
            self.save_budget
        )

        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)

        layout.addLayout(buttons)

    def save_budget(self):
        """校验分类和金额后保存分类预算。"""

        category_id = (
            self.category_input.currentData()
        )

        amount_cents = int(
            Decimal(
                str(self.amount_input.value())
            ) * 100
        )

        if category_id is None:

            QMessageBox.warning(
                self,
                "输入错误",
                "请选择有效的支出分类。"
            )

            return

        # 新建预算时检查是否会覆盖已有预算
        if self.budget is None:

            try:

                existing = self.db.get_budget(
                    category_id,
                    self.month
                )

            except LookupError:

                existing = None

            except Exception as e:

                QMessageBox.critical(
                    self,
                    "查询失败",
                    str(e)
                )

                return

            if existing:

                answer = QMessageBox.question(
                    self,
                    "更新预算",
                    "该分类本月已有预算，"
                    "是否更新原来的金额？",
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )

                if answer != (
                    QMessageBox.StandardButton.Yes
                ):
                    return

        try:

            self.db.set_budget(
                category_id=category_id,
                month=self.month,
                amount_cents=amount_cents
            )

        except Exception as e:

            QMessageBox.critical(
                self,
                "预算保存失败",
                str(e)
            )

            return

        self.accept()


# =====================================
# 预算管理页面
# =====================================

class BudgetPage(QWidget):
    """展示月度预算总额、使用率和分类执行情况。"""

    budgets_changed = Signal()

    def __init__(self, db, analytics):
        super().__init__()

        self.db = db
        self.analytics = analytics

        today = QDate.currentDate()

        self.current_month = QDate(
            today.year(),
            today.month(),
            1
        )

        self.stat_labels = {}

        self.init_ui()

    def init_ui(self):
        """创建月份选择、预算统计、整体进度和分类预算列表。"""

        self.setObjectName("contentPage")

        outer_layout = QVBoxLayout(self)

        outer_layout.setContentsMargins(
            0, 0, 0, 0
        )

        # 滚动区域
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        scroll.setFrameShape(
            QFrame.Shape.NoFrame
        )

        outer_layout.addWidget(scroll)

        content = QWidget()
        content.setObjectName("contentPage")

        scroll.setWidget(content)

        layout = QVBoxLayout(content)

        layout.setContentsMargins(
            32, 28, 32, 28
        )

        layout.setSpacing(18)

        # =========================
        # 页面标题和月份选择
        # =========================

        header = QHBoxLayout()

        title = QLabel("预算管理")
        title.setObjectName("pageTitle")

        header.addWidget(title)
        header.addStretch()

        previous_button = QPushButton("‹")
        previous_button.setFixedSize(36, 36)

        previous_button.clicked.connect(
            lambda: self.change_month(-1)
        )

        self.month_label = QLabel()

        self.month_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.month_label.setMinimumWidth(120)

        next_button = QPushButton("›")
        next_button.setFixedSize(36, 36)

        next_button.clicked.connect(
            lambda: self.change_month(1)
        )

        today_button = QPushButton("本月")

        today_button.clicked.connect(
            self.reset_month
        )

        button_style = """
            QPushButton {
                background-color: #FFFFFF;
                border: 1px solid #DCE6E6;
                border-radius: 7px;
                color: #218C77;
                padding: 6px 12px;
                font-weight: bold;
            }

            QPushButton:hover {
                background-color: #E5F3EE;
            }
        """

        for button in [
            previous_button,
            next_button,
            today_button
        ]:

            button.setStyleSheet(button_style)

        header.addWidget(previous_button)
        header.addWidget(self.month_label)
        header.addWidget(next_button)
        header.addWidget(today_button)

        layout.addLayout(header)

        subtitle = QLabel(
            "合理规划预算，让消费更有掌控感。"
        )

        subtitle.setObjectName(
            "pageDescription"
        )

        layout.addWidget(subtitle)

        # =========================
        # 预算统计卡片
        # =========================

        cards = QHBoxLayout()
        cards.setSpacing(12)

        card_info = [
            (
                "budget",
                "月度总预算",
                "#18343D"
            ),
            (
                "spent",
                "已纳入预算的支出",
                "#C46D45"
            ),
            (
                "remaining",
                "剩余预算",
                "#218C77"
            )
        ]

        for key, name, color in card_info:

            card = self.create_stat_card(
                key, name, color
            )

            cards.addWidget(card, 1)

        layout.addLayout(cards)

        # =========================
        # 总体预算使用情况
        # =========================

        overview = QFrame()

        overview.setObjectName(
            "contentCard"
        )

        overview_layout = QVBoxLayout(
            overview
        )

        overview_layout.setContentsMargins(
            20, 18, 20, 18
        )

        overview_layout.setSpacing(12)

        overview_header = QHBoxLayout()

        overview_title = QLabel(
            "总体预算使用率"
        )

        overview_title.setObjectName(
            "sectionTitle"
        )

        self.overview_percent = QLabel("0%")

        self.overview_percent.setStyleSheet(
            "font-size: 18px;"
            "font-weight: bold;"
            "color: #218C77;"
        )

        overview_header.addWidget(
            overview_title
        )

        overview_header.addStretch()

        overview_header.addWidget(
            self.overview_percent
        )

        overview_layout.addLayout(
            overview_header
        )

        self.overview_progress = QProgressBar()

        self.overview_progress.setRange(
            0, 100
        )

        self.overview_progress.setTextVisible(
            False
        )

        self.overview_progress.setFixedHeight(
            14
        )

        overview_layout.addWidget(
            self.overview_progress
        )

        self.overview_tip = QLabel(
            "尚未设置预算"
        )

        self.overview_tip.setObjectName(
            "pageDescription"
        )

        self.overview_tip.setWordWrap(True)

        overview_layout.addWidget(
            self.overview_tip
        )

        layout.addWidget(overview)

        # =========================
        # 分类预算区域
        # =========================

        budget_card = QFrame()

        budget_card.setObjectName(
            "contentCard"
        )

        budget_layout = QVBoxLayout(
            budget_card
        )

        budget_layout.setContentsMargins(
            20, 18, 20, 18
        )

        budget_layout.setSpacing(16)

        budget_header = QHBoxLayout()

        budget_title = QLabel(
            "分类预算执行情况"
        )

        budget_title.setObjectName(
            "sectionTitle"
        )

        add_button = QPushButton(
            "＋ 设置预算"
        )

        add_button.setObjectName(
            "primaryButton"
        )

        add_button.clicked.connect(
            self.add_budget
        )

        budget_header.addWidget(
            budget_title
        )

        budget_header.addStretch()
        budget_header.addWidget(add_button)

        budget_layout.addLayout(
            budget_header
        )

        self.budget_list = QVBoxLayout()

        self.budget_list.setSpacing(12)

        budget_layout.addLayout(
            self.budget_list
        )

        layout.addWidget(budget_card)

        # =========================
        # 底部提示信息
        # =========================

        self.status_label = QLabel("")

        self.status_label.setWordWrap(True)

        self.status_label.setObjectName(
            "pageDescription"
        )

        layout.addWidget(self.status_label)

        layout.addStretch()

    def create_stat_card(
        self, key, title, color
    ):
        """创建一张预算统计卡片。"""

        card = QFrame()

        card.setObjectName("contentCard")
        card.setMinimumHeight(105)

        layout = QVBoxLayout(card)

        layout.setContentsMargins(
            18, 15, 18, 15
        )

        title_label = QLabel(title)

        title_label.setObjectName(
            "statTitle"
        )

        value_label = QLabel("¥ 0.00")

        value_label.setStyleSheet(
            f"color: {color};"
            "font-size: 26px;"
            "font-weight: bold;"
        )

        self.stat_labels[key] = value_label

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        return card

    def month_text(self):
        """返回当前查看月份的 yyyy-MM 文本。"""

        return self.current_month.toString(
            "yyyy-MM"
        )

    def change_month(self, offset):
        """切换到前后月份并刷新预算数据。"""

        self.current_month = (
            self.current_month.addMonths(offset)
        )

        self.refresh()

    def reset_month(self):
        """返回当前自然月并刷新预算数据。"""

        today = QDate.currentDate()

        self.current_month = QDate(
            today.year(),
            today.month(),
            1
        )

        self.refresh()

    @staticmethod
    def set_progress_style(
        progress, color
    ):
        """为预算进度条设置统一外观和状态颜色。"""

        progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: #EAF0EF;
                border: none;
                border-radius: 6px;
            }}

            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 6px;
            }}
        """)

    def clear_budget_list(self):
        """移除旧的分类预算卡片，准备重新渲染。"""

        while self.budget_list.count():

            item = self.budget_list.takeAt(0)

            widget = item.widget()

            if widget is not None:

                widget.deleteLater()

    def refresh(self):
        """刷新当前月份的预算执行情况。"""

        month = self.month_text()

        self.month_label.setText(
            self.current_month.toString(
                "yyyy年MM月"
            )
        )

        self.clear_budget_list()

        try:

            snapshot = (
                self.analytics
                .get_diagnosis_snapshot(month)
            )

            budgets = snapshot["budget_status"]

            total_expense = snapshot[
                "summary"
            ]["total_expense_cents"]

        except Exception as e:

            for label in self.stat_labels.values():

                label.setText("--")

            self.overview_progress.setValue(0)

            self.overview_percent.setText("--")

            self.overview_tip.setText(
                "预算统计加载失败"
            )

            self.status_label.setText(
                f"数据加载失败：{e}"
            )

            return

        total_budget = sum(
            item["amount_cents"]
            for item in budgets
        )

        total_spent = sum(
            item["spent_cents"]
            for item in budgets
        )

        remaining = (
            total_budget - total_spent
        )

        unbudgeted_expense = (
            total_expense - total_spent
        )

        # 更新统计卡片
        self.stat_labels[
            "budget"
        ].setText(
            format_money(total_budget)
        )

        self.stat_labels[
            "spent"
        ].setText(
            format_money(total_spent)
        )

        self.stat_labels[
            "remaining"
        ].setText(
            format_money(remaining)
        )

        remaining_color = (
            "#C55555"
            if remaining < 0
            else "#218C77"
        )

        self.stat_labels[
            "remaining"
        ].setStyleSheet(
            f"color: {remaining_color};"
            "font-size: 26px;"
            "font-weight: bold;"
        )

        # 超支分类数量
        over_count = sum(
            1 for item in budgets
            if item["over_budget"]
        )

        # 总体预算使用率
        if total_budget > 0:

            ratio = (
                total_spent / total_budget * 100
            )

            self.overview_percent.setText(
                f"{ratio:.1f}%"
            )

            self.overview_progress.setValue(
                min(100, int(ratio))
            )

        elif total_spent > 0:

            self.overview_percent.setText(
                "零预算超支"
            )

            self.overview_progress.setValue(
                100
            )

        else:

            self.overview_percent.setText(
                "0%"
            )

            self.overview_progress.setValue(0)

        color = (
            "#C55555"
            if total_spent > total_budget
            else "#D49A49"
            if (
                total_budget > 0
                and total_spent / total_budget >= 0.8
            )
            else "#218C77"
        )

        self.set_progress_style(
            self.overview_progress,
            color
        )

        self.overview_percent.setStyleSheet(
            f"color: {color};"
            "font-size: 18px;"
            "font-weight: bold;"
        )

        # 总体预算提醒
        if not budgets:

            message = (
                "本月还没有设置分类预算。"
            )

        elif remaining < 0:

            message = (
                f"本月已超出总预算 "
                f"{format_money(-remaining)}，"
                f"共有 {over_count} 个分类超支。"
            )

        elif over_count > 0:

            message = (
                f"总预算尚余 "
                f"{format_money(remaining)}，"
                f"但有 {over_count} 个分类超支。"
            )

        else:

            message = (
                f"当前预算尚余 "
                f"{format_money(remaining)}，"
                "消费处于预算范围内。"
            )

        self.overview_tip.setText(message)

        # 展示所有分类预算
        if not budgets:

            empty = QLabel(
                "暂无分类预算\n"
                "点击右上角「设置预算」开始规划消费"
            )

            empty.setObjectName(
                "placeholder"
            )

            empty.setMinimumHeight(140)

            empty.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            self.budget_list.addWidget(
                empty
            )

        else:

            for budget in budgets:

                item = self.create_budget_item(
                    budget
                )

                self.budget_list.addWidget(
                    item
                )

        self.status_label.setText(
            f"当前月份：{month}  |  "
            f"已设置 {len(budgets)} 项预算  |  "
            f"未纳入预算的支出："
            f"{format_money(unbudgeted_expense)}"
        )

    def create_budget_item(self, budget):
        """创建单个分类预算卡片。"""

        frame = QFrame()

        frame.setStyleSheet("""
            QFrame#budgetItem {
                background-color: #F7FAFA;
                border: 1px solid #E4ECEC;
                border-radius: 9px;
            }
        """)

        frame.setObjectName("budgetItem")

        layout = QVBoxLayout(frame)

        layout.setContentsMargins(
            16, 14, 16, 14
        )

        layout.setSpacing(10)

        amount = budget["amount_cents"]
        spent = budget["spent_cents"]
        remaining = budget["remaining_cents"]
        over_budget = budget["over_budget"]

        ratio = budget["usage_ratio"]

        # 第一行：分类名称和金额
        top = QHBoxLayout()

        name = budget["category_name"]

        if not budget.get(
            "category_active", True
        ):

            name += "（已停用）"

        name_label = QLabel(name)

        name_label.setStyleSheet(
            "font-size: 17px;"
            "font-weight: bold;"
        )

        amount_label = QLabel(
            f"{format_money(spent)} / "
            f"{format_money(amount)}"
        )

        amount_label.setStyleSheet(
            "font-weight: bold;"
        )

        top.addWidget(name_label)
        top.addStretch()
        top.addWidget(amount_label)

        layout.addLayout(top)

        # 第二行：预算使用进度条
        progress = QProgressBar()

        progress.setRange(0, 100)
        progress.setTextVisible(False)
        progress.setFixedHeight(12)

        if ratio is None:

            progress.setValue(
                100 if spent > 0 else 0
            )

            ratio_text = "零预算"

        else:

            progress.setValue(
                min(100, int(ratio * 100))
            )

            ratio_text = (
                f"已使用 {ratio * 100:.1f}%"
            )

        if over_budget:

            color = "#C55555"

        elif ratio is not None and ratio >= 0.8:

            color = "#D49A49"

        else:

            color = "#218C77"

        self.set_progress_style(
            progress, color
        )

        layout.addWidget(progress)

        # 第三行：剩余金额与操作按钮
        bottom = QHBoxLayout()

        usage_label = QLabel(ratio_text)

        usage_label.setObjectName(
            "pageDescription"
        )

        if over_budget:

            text = (
                f"已超支 "
                f"{format_money(-remaining)}"
            )

        else:

            text = (
                f"剩余 "
                f"{format_money(remaining)}"
            )

        remaining_label = QLabel(text)

        remaining_label.setStyleSheet(
            f"color: {color};"
            "font-weight: bold;"
        )

        edit_button = QPushButton("修改")

        edit_button.setStyleSheet("""
            QPushButton {
                background-color: #FFFFFF;
                color: #218C77;
                border: 1px solid #DCE6E6;
                border-radius: 6px;
                padding: 6px 14px;
            }

            QPushButton:hover {
                background-color: #E5F3EE;
            }

            QPushButton:disabled {
                color: #AAB8B8;
            }
        """)

        edit_button.setEnabled(
            budget.get(
                "category_active", True
            )
        )

        edit_button.clicked.connect(
            lambda checked=False, b=budget:
            self.edit_budget(b)
        )

        delete_button = QPushButton("删除")

        delete_button.setStyleSheet("""
            QPushButton {
                background-color: #FFF1F1;
                color: #C55555;
                border: 1px solid #F0D5D5;
                border-radius: 6px;
                padding: 6px 14px;
            }

            QPushButton:hover {
                background-color: #FBE0E0;
            }
        """)

        delete_button.clicked.connect(
            lambda checked=False, b=budget:
            self.delete_budget(b)
        )

        bottom.addWidget(usage_label)
        bottom.addWidget(remaining_label)
        bottom.addStretch()
        bottom.addWidget(edit_button)
        bottom.addWidget(delete_button)

        layout.addLayout(bottom)

        return frame

    def add_budget(self):
        """打开对话框并为当前月份新增预算。"""

        try:

            dialog = BudgetDialog(
                self.db,
                self.month_text(),
                parent=self
            )

            if dialog.exec() == (
                QDialog.DialogCode.Accepted
            ):

                self.refresh()

                self.budgets_changed.emit()

                QMessageBox.information(
                    self,
                    "设置成功",
                    "预算已成功保存。"
                )

        except Exception as e:

            QMessageBox.critical(
                self,
                "操作失败",
                str(e)
            )

    def edit_budget(self, budget):
        """打开对话框修改指定分类预算。"""

        try:

            dialog = BudgetDialog(
                self.db,
                self.month_text(),
                budget=budget,
                parent=self
            )

            if dialog.exec() == (
                QDialog.DialogCode.Accepted
            ):

                self.refresh()

                self.budgets_changed.emit()

        except Exception as e:

            QMessageBox.critical(
                self,
                "修改失败",
                str(e)
            )

    def delete_budget(self, budget):
        """确认后删除指定分类的本月预算。"""

        category = budget["category_name"]

        answer = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除「{category}」的"
            "本月预算吗？\n"
            "删除预算不会删除已有账目。",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if answer != (
            QMessageBox.StandardButton.Yes
        ):

            return

        try:

            self.db.delete_budget(
                category_id=budget["category_id"],
                month=self.month_text()
            )

            self.refresh()

            self.budgets_changed.emit()

        except Exception as e:

            QMessageBox.critical(
                self,
                "删除失败",
                str(e)
            )
