"""财务 Agent 对话页面，所有模型与数据库调用均交给 AIWorker 执行。"""

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
)

from ui.ai_worker import AIWorker


class FinancialAgentPage(QWidget):
    """支持连续追问和上下文清空的只读财务 Agent 页面。"""

    def __init__(self, db_path, parent=None):
        super().__init__(parent)
        self.worker = AIWorker(db_path, self)
        self.worker.succeeded.connect(self.on_succeeded)
        self.worker.failed.connect(self.on_failed)
        self.busy = False
        self.setObjectName("contentPage")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 12, 24, 12)
        layout.setSpacing(12)
        title = QLabel("财务 Agent")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        description = QLabel(
            "可查询账目、分析收支、对比月份、查看预算和生成消费诊断。\n"
            "例如：对比2026年11月和12月的消费，再看看12月预算。\n"
            "助手不会自动保存或修改账目；记账草稿请到「智能记账」核对并确认保存。"
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        self.conversation = QPlainTextEdit()
        self.conversation.setReadOnly(True)
        self.conversation.setPlaceholderText("输入问题开始对话，可继续追问。")
        layout.addWidget(self.conversation, 1)
        self.question = QPlainTextEdit()
        self.question.setPlaceholderText("请输入问题，并注明月份或日期范围……")
        self.question.setMaximumHeight(100)
        layout.addWidget(self.question)
        self.setStyleSheet('''
            QPlainTextEdit {
                background-color: #FFFFFF; color: #243B45;
                placeholder-text-color: #526770;
                border: 1px solid #A8B9BF; border-radius: 8px; padding: 12px;
                font-family: "Microsoft YaHei UI"; font-size: 14px;
                selection-background-color: #176B5B; selection-color: #FFFFFF;
            }
            QPlainTextEdit:focus { border-color: #176B5B; }
        ''')
        row = QHBoxLayout()
        self.status = QLabel("就绪")
        self.status.setWordWrap(True)
        row.addWidget(self.status, 1)
        self.reset_button = QPushButton("清空对话")
        self.reset_button.clicked.connect(self.reset_conversation)
        row.addWidget(self.reset_button)
        self.send_button = QPushButton("发送")
        self.send_button.setObjectName("primaryButton")
        self.send_button.clicked.connect(self.send)
        row.addWidget(self.send_button)
        layout.addLayout(row)

    def set_busy(self, busy):
        """切换请求期间各交互控件的可用状态。"""

        self.busy = busy
        self.send_button.setEnabled(not busy)
        self.reset_button.setEnabled(not busy)
        self.question.setEnabled(not busy)

    def submit(self, action, payload=None):
        """启动工作线程并提交 Agent 任务。"""

        self.set_busy(True)
        if not self.worker.isRunning():
            self.worker.start()
        self.worker.submit(action, payload)

    def send(self):
        """校验用户问题并提交一次 Agent 问答。"""

        if self.busy:
            return
        text = self.question.toPlainText().strip()
        if not text or len(text) > 12000:
            self.status.setText("请输入问题，最多12000字。")
            return
        self.conversation.appendPlainText("你：\n" + text + "\n")
        self.question.clear()
        self.status.setText("正在查询与分析，请稍候……")
        self.submit("agent_ask", text)

    def reset_conversation(self):
        """清空 Agent 的上下文，不修改账目和记账草稿。"""

        if not self.busy:
            self.status.setText("正在清空对话……")
            self.submit("agent_reset")

    def on_succeeded(self, action, result):
        """将 Agent 的回答或清空结果写入对话区域。"""

        if action not in ("agent_ask", "agent_reset"):
            return
        self.set_busy(False)
        if action == "agent_reset":
            self.conversation.clear()
            self.question.clear()
            self.status.setText("对话已清空；账目和记账草稿不变。")
        else:
            self.conversation.appendPlainText(
                "财务助手：\n" + result["answer"] + "\n"
            )
            if result.get("limited"):
                self.status.setText(
                    "已达到本轮调用上限，可缩小问题范围后继续提问。"
                )
            else:
                self.status.setText("已完成，可继续追问。")
        self.question.setFocus()

    def on_failed(self, action, message, saved_count):
        """恢复交互控件并展示 Agent 失败信息。"""

        if action not in ("agent_ask", "agent_reset"):
            return
        self.set_busy(False)
        self.status.setText("处理失败，可检查配置后重试。")
        self.conversation.appendPlainText("财务助手：\n" + message + "\n")

    def shutdown(self):
        """停止当前页面的后台工作线程。"""

        return self.worker.shutdown(timeout_ms=10000)
