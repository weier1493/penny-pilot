"""AI 自然语言记账页面，负责解析预览、用户确认和续存。"""

from decimal import Decimal

from PySide6.QtCore import Qt, Signal

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QTextEdit,
    QPlainTextEdit,
    QMessageBox,
    QProgressBar,
    QScrollArea
)

from ui.ai_worker import AIWorker


class AIBookkeepingPage(QWidget):
    """自然语言记账页面。

    解析和保存均通过 AIWorker 执行；只有用户明确确认后，账目才会写入数据库。
    """

    # 账目保存后通知主窗口
    transaction_saved = Signal()

    def __init__(self, db_path, parent=None):
        super().__init__(parent)

        self.draft = None
        self.busy = False
        self.saved_count = 0

        self.init_ui()

        # 创建后台工作线程
        self.worker = AIWorker(db_path, self)

        self.worker.succeeded.connect(
            self.on_success
        )

        self.worker.failed.connect(
            self.on_failure
        )

        self.worker.start()

        self.update_buttons()

    def init_ui(self):
        """创建输入区、请求状态和账目预览区域。"""

        outer_layout = QVBoxLayout(self)

        outer_layout.setContentsMargins(
            0, 0, 0, 0
        )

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
            0, 10, 0, 10
        )

        layout.setSpacing(18)

        # =========================
        # 自然语言输入区域
        # =========================

        input_card = QFrame()

        input_card.setObjectName(
            "contentCard"
        )

        input_layout = QVBoxLayout(
            input_card
        )

        input_layout.setContentsMargins(
            24, 20, 24, 20
        )

        input_layout.setSpacing(14)

        title = QLabel(
            "一句话，记好每一笔账"
        )

        title.setObjectName(
            "sectionTitle"
        )

        input_layout.addWidget(title)

        subtitle = QLabel(
            "使用日常语言描述收入和支出，"
            "AI 将自动识别金额、日期与分类。"
        )

        subtitle.setWordWrap(True)

        subtitle.setObjectName(
            "pageDescription"
        )

        input_layout.addWidget(subtitle)

        # 自然语言输入框
        self.text_input = QTextEdit()

        self.text_input.setPlaceholderText(
            "例如：今天中午吃饭花了28.5元，"
            "坐地铁花了4元……"
        )

        self.text_input.setMinimumHeight(115)

        self.text_input.setMaximumHeight(180)

        input_layout.addWidget(
            self.text_input
        )

        # 示例按钮
        example_layout = QHBoxLayout()

        example_layout.addWidget(
            QLabel("试试这些：")
        )

        examples = [

            (
                "日常消费",
                "今天中午吃饭花了28.5元"
            ),

            (
                "多笔记账",
                "昨天午饭25.10元，"
                "今天地铁3元"
            ),

            (
                "记录收入",
                "今天收到奖学金1000元"
            )

        ]

        self.example_buttons = []

        for label, text in examples:

            button = QPushButton(label)

            button.setStyleSheet("""
                QPushButton {
                    background-color: #F3F6F6;
                    color: #218C77;
                    border: 1px solid #DCE6E6;
                    border-radius: 7px;
                    padding: 7px 14px;
                }

                QPushButton:hover {
                    background-color: #E5F3EE;
                }

                QPushButton:disabled {
                    color: #AAB8B8;
                }
            """)

            button.clicked.connect(
                lambda checked=False, t=text:
                self.text_input.setPlainText(t)
            )

            self.example_buttons.append(
                button
            )

            example_layout.addWidget(
                button
            )

        example_layout.addStretch()

        input_layout.addLayout(
            example_layout
        )

        # 智能解析按钮
        self.parse_button = QPushButton(
            "智能解析"
        )

        self.parse_button.setObjectName(
            "primaryButton"
        )

        self.parse_button.setMinimumHeight(44)

        self.parse_button.clicked.connect(
            self.parse_text
        )

        input_layout.addWidget(
            self.parse_button
        )

        privacy_tip = QLabel(
            "提示：解析时会将输入内容及必要的"
            "分类信息发送给已配置的 AI 模型服务，"
            "请勿输入密码等敏感信息。"
        )

        privacy_tip.setWordWrap(True)

        privacy_tip.setObjectName(
            "pageDescription"
        )

        input_layout.addWidget(
            privacy_tip
        )

        layout.addWidget(input_card)

        # =========================
        # 请求状态区域
        # =========================

        self.progress = QProgressBar()

        # 不确定进度模式
        self.progress.setRange(0, 0)

        self.progress.setTextVisible(False)

        self.progress.setFixedHeight(7)

        self.progress.setStyleSheet("""
            QProgressBar {
                background-color: #E4ECEC;
                border: none;
                border-radius: 3px;
            }

            QProgressBar::chunk {
                background-color: #218C77;
                border-radius: 3px;
            }
        """)

        self.progress.hide()

        layout.addWidget(self.progress)

        self.status_label = QLabel(
            "请输入账目描述，开始智能记账。"
        )

        self.status_label.setWordWrap(True)

        self.status_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.status_label.setStyleSheet(
            "color: #75898F;"
        )

        layout.addWidget(
            self.status_label
        )

        # =========================
        # AI 解析结果区域
        # =========================

        result_card = QFrame()

        result_card.setObjectName(
            "contentCard"
        )

        result_layout = QVBoxLayout(
            result_card
        )

        result_layout.setContentsMargins(
            24, 20, 24, 20
        )

        result_layout.setSpacing(14)

        self.result_title = QLabel(
            "账目预览"
        )

        self.result_title.setObjectName(
            "sectionTitle"
        )

        result_layout.addWidget(
            self.result_title
        )

        # 只读文本区域，完整展示账目
        self.result_text = QPlainTextEdit()

        self.result_text.setReadOnly(True)

        self.result_text.setPlaceholderText(
            "AI 识别结果将在这里展示。"
        )

        self.result_text.setMinimumHeight(200)

        self.result_text.setStyleSheet("""
            QPlainTextEdit {
                background-color: #F7FAFA;
                border: 1px solid #E4ECEC;
                border-radius: 8px;
                padding: 12px;
                color: #243B45;
                font-size: 15px;
            }
        """)

        result_layout.addWidget(
            self.result_text
        )

        # 确认及取消按钮
        buttons = QHBoxLayout()

        buttons.addStretch()

        self.cancel_button = QPushButton(
            "取消草稿"
        )

        self.cancel_button.setStyleSheet("""
            QPushButton {
                background-color: #FFFFFF;
                color: #526C73;
                border: 1px solid #DCE6E6;
                border-radius: 8px;
                padding: 10px 20px;
            }

            QPushButton:hover {
                background-color: #F3F6F6;
            }

            QPushButton:disabled {
                color: #AAB8B8;
            }
        """)

        self.cancel_button.clicked.connect(
            self.cancel_draft
        )

        self.confirm_button = QPushButton(
            "确认并保存"
        )

        self.confirm_button.setObjectName(
            "primaryButton"
        )

        self.confirm_button.clicked.connect(
            self.confirm_draft
        )

        buttons.addWidget(
            self.cancel_button
        )

        buttons.addWidget(
            self.confirm_button
        )

        result_layout.addLayout(buttons)

        layout.addWidget(result_card, 1)

        warning = QLabel(
            "AI 可能误解账目描述。"
            "请务必核对金额、分类及日期后再保存。"
        )

        warning.setWordWrap(True)

        warning.setStyleSheet(
            "color: #C46D45;"
            "font-size: 12px;"
        )

        layout.addWidget(warning)

    def set_status(self, text, color="#75898F"):
        """更新页面状态文本和颜色。"""

        self.status_label.setText(text)

        self.status_label.setStyleSheet(
            f"color: {color};"
        )

    def set_busy(self, busy):
        """切换请求期间的忙碌状态和按钮可用性。"""

        self.busy = busy

        self.progress.setVisible(busy)

        self.update_buttons()

    def update_buttons(self):
        """根据请求及草稿状态更新按钮。"""

        has_draft = self.draft is not None

        can_confirm = (

            has_draft

            and self.draft["status"]
            == "pending_confirmation"

        )

        self.parse_button.setEnabled(

            not self.busy

            and not has_draft

        )

        self.confirm_button.setEnabled(

            not self.busy

            and can_confirm

        )

        self.cancel_button.setEnabled(

            not self.busy

            and has_draft

            and self.saved_count == 0

        )

        self.text_input.setReadOnly(

            self.busy or has_draft

        )

        for button in self.example_buttons:

            button.setEnabled(

                not self.busy

                and not has_draft

            )

    def parse_text(self):
        """提交自然语言解析任务。"""

        if self.busy or self.draft is not None:

            return

        text = self.text_input.toPlainText().strip()

        if not text:

            QMessageBox.warning(
                self,
                "提示",
                "请先输入账目描述。"
            )

            return

        self.result_text.clear()

        self.set_status(
            "AI 正在理解你的账目，请稍候……",
            "#218C77"
        )

        self.set_busy(True)

        self.worker.submit(
            "parse",
            text
        )

    def display_draft(self):
        """完整展示 AI 返回的候选账目。"""

        bills = self.draft["bills"]

        questions = self.draft["questions"]

        lines = []

        if bills:

            lines.append(
                f"共识别出 {len(bills)} 笔候选账目"
            )

            lines.append("")

            for index, bill in enumerate(
                bills, start=1
            ):

                kind = (

                    "收入"

                    if bill["kind"] == "income"

                    else "支出"

                )

                amount = (

                    Decimal(bill["amount_cents"])

                    / 100

                )

                lines.append(
                    f"第 {index} 笔  |  {kind}"
                )

                lines.append(
                    f"金额：¥ {amount:,.2f}"
                )

                lines.append(
                    f"分类：{bill['category_name']}"
                )

                lines.append(
                    f"日期：{bill['occurred_on']}"
                )

                lines.append(
                    f"备注：{bill['note']}"
                )

                lines.append(
                    "────────────────────"
                )

                lines.append("")

        if questions:

            lines.append("需要补充的信息：")

            for index, question in enumerate(
                questions, start=1
            ):

                lines.append(
                    f"{index}. {question}"
                )

            lines.append("")

            lines.append(
                "请取消当前草稿，补充完整描述，"
                "再重新进行智能解析。"
            )

        self.result_text.setPlainText(
            "\n".join(lines)
        )

    def confirm_draft(self):
        """用户明确确认后才允许保存。"""

        if self.busy or self.draft is None:

            return

        if self.draft["status"] != (
            "pending_confirmation"
        ):

            return

        count = len(self.draft["bills"])

        if self.saved_count > 0:

            message = (

                f"当前草稿已有 {self.saved_count} 笔保存。\n"

                "是否继续保存剩余账目？"

            )

        else:

            message = (

                f"确认将这 {count} 笔账目写入"

                "正式账本吗？\n请确保所有信息已核对。"

            )

        answer = QMessageBox.question(

            self,

            "确认账目",

            message,

            QMessageBox.StandardButton.Yes

            | QMessageBox.StandardButton.No,

            QMessageBox.StandardButton.No

        )

        if answer != (
            QMessageBox.StandardButton.Yes
        ):

            return

        self.set_status(
            "正在保存账目……",
            "#218C77"
        )

        self.set_busy(True)

        self.worker.submit(

            "confirm",

            self.draft["draft_id"]

        )

    def cancel_draft(self):
        """取消尚未保存的草稿。"""

        if self.busy or self.draft is None:

            return

        if self.saved_count > 0:

            QMessageBox.warning(

                self,

                "无法取消",

                "当前草稿已有部分账目保存，"

                "请继续保存或前往账目明细核对。"

            )

            return

        self.set_busy(True)

        self.worker.submit(

            "cancel",

            self.draft["draft_id"]

        )

    def on_success(self, action, result):
        """处理后台线程返回的成功结果。"""

        if action == "parse":

            self.draft = result

            self.saved_count = 0

            self.display_draft()

            if result["status"] == (
                "pending_confirmation"
            ):

                self.result_title.setText(

                    f"待确认账目 · "

                    f"{len(result['bills'])} 笔"

                )

                self.set_status(

                    "解析完成，请核对账目后确认保存。",

                    "#218C77"

                )

            elif result["status"] == (
                "needs_clarification"
            ):

                self.result_title.setText(
                    "需要补充信息"
                )

                self.set_status(

                    "当前描述不够完整，请取消草稿后"

                    "补充完整信息并重新解析。",

                    "#C46D45"

                )

        elif action == "confirm":

            count = len(result)

            self.draft = None

            self.saved_count = 0

            self.text_input.clear()

            self.result_title.setText(
                "记账完成"
            )

            self.result_text.setPlainText(

                f"成功保存 {count} 笔账目！\n\n"

                "你可以前往财务总览、账目明细"

                "或预算管理查看更新后的数据。"

            )

            self.confirm_button.setText(
                "确认并保存"
            )

            self.set_status(

                f"智能记账成功，共保存 {count} 笔。",

                "#218C77"

            )

            self.transaction_saved.emit()

        elif action == "cancel":

            self.draft = None

            self.saved_count = 0

            self.result_text.clear()

            self.result_title.setText(
                "账目预览"
            )

            self.confirm_button.setText(
                "确认并保存"
            )

            self.set_status(

                "草稿已取消，可以修改原描述并重新解析。"

            )

        self.set_busy(False)

    def on_failure(
        self, action, message, saved_count
    ):
        """处理网络错误、草稿错误和保存中断。"""

        if action == "confirm" and saved_count >= 0:

            self.saved_count = max(

                self.saved_count,

                saved_count

            )

            if self.saved_count > 0:

                self.confirm_button.setText(
                    "继续保存剩余账目"
                )

                self.set_status(

                    f"保存中断，已保存 {self.saved_count} 笔。"

                    "请使用当前草稿继续保存，不要重新解析。",

                    "#C55555"

                )

                # 已保存部分也需要刷新其他页面
                self.transaction_saved.emit()

            else:

                self.set_status(
                    message,
                    "#C55555"
                )

        else:

            self.set_status(
                message,
                "#C55555"
            )

        self.set_busy(False)

        QMessageBox.warning(

            self,

            "AI 操作未完成",

            message

        )

    def shutdown(self):
        """应用关闭时安全停止后台线程。"""

        if self.busy:

            QMessageBox.information(

                self,

                "提示",

                "AI 正在处理任务，请在任务结束后关闭软件。"

            )

            return False

        if self.saved_count > 0:

            answer = QMessageBox.question(

                self,

                "存在部分保存的账目",

                f"当前草稿已有 {self.saved_count} 笔保存。\n"

                "退出后草稿会失效，已保存的账目不会撤销。\n"

                "重新记账前请先核对账目明细。\n"

                "确定退出吗？",

                QMessageBox.StandardButton.Yes

                | QMessageBox.StandardButton.No,

                QMessageBox.StandardButton.No

            )

            if answer != (
                QMessageBox.StandardButton.Yes
            ):

                return False

        self.worker.shutdown()

        return True
