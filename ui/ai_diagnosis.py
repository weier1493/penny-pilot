
"""PennyPilot AI 月度消费诊断页面。"""

import json

from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QDateEdit,
    QPlainTextEdit,
)

from ui.ai_worker import AIWorker
from ai.diagnosis import evidence_label


class AIDiagnosisPage(QWidget):
    """AI 月度消费诊断页面。"""

    def __init__(self, db_path, parent=None):
        super().__init__(parent)

        self.db_path = db_path
        self.worker = AIWorker(db_path, self)

        self.worker.succeeded.connect(
            self.on_succeeded
        )

        self.worker.failed.connect(
            self.on_failed
        )

        self.init_ui()

    # ==================================
    # 初始化界面
    # ==================================

    def init_ui(self):
        """创建月份选择、任务状态和诊断报告区域。"""

        self.setObjectName("contentPage")

        layout = QVBoxLayout(self)

        layout.setContentsMargins(
            24, 12, 24, 12
        )

        layout.setSpacing(16)

        # 标题卡片
        card = QFrame()
        card.setObjectName("contentCard")

        card_layout = QVBoxLayout(card)

        card_layout.setContentsMargins(
            28, 24, 28, 24
        )

        card_layout.setSpacing(16)

        title = QLabel("AI 月度消费诊断")
        title.setObjectName("sectionTitle")

        card_layout.addWidget(title)

        description = QLabel(
            "根据真实账目分析收支结构、"
            "消费趋势和预算执行情况。"
        )

        description.setObjectName(
            "pageDescription"
        )

        description.setWordWrap(True)

        card_layout.addWidget(description)

        # ==================================
        # 月份选择区域
        # ==================================

        select_layout = QHBoxLayout()

        month_label = QLabel("选择诊断月份：")

        self.month_edit = QDateEdit()

        self.month_edit.setCalendarPopup(True)

        self.month_edit.setDisplayFormat(
            "yyyy-MM"
        )

        self.month_edit.setDate(
            QDate.currentDate()
        )

        self.month_edit.setMinimumDate(
            QDate(2000, 1, 1)
        )

        self.month_edit.setMaximumDate(
            QDate(2100, 12, 31)
        )

        self.month_edit.setFixedWidth(150)

        select_layout.addWidget(month_label)

        select_layout.addWidget(
            self.month_edit
        )

        select_layout.addStretch()

        self.run_button = QPushButton(
            "生成诊断报告"
        )

        self.run_button.setObjectName(
            "primaryButton"
        )

        self.run_button.setFixedHeight(42)

        self.run_button.clicked.connect(
            self.run_diagnosis
        )

        select_layout.addWidget(
            self.run_button
        )

        card_layout.addLayout(
            select_layout
        )

        layout.addWidget(card)

        # ==================================
        # 状态提示
        # ==================================

        self.status_label = QLabel(
            "请选择月份，然后点击生成诊断报告。"
        )

        self.status_label.setObjectName(
            "pageDescription"
        )

        self.status_label.setWordWrap(True)

        layout.addWidget(
            self.status_label
        )

        # ==================================
        # 诊断报告展示区域
        # ==================================

        report_card = QFrame()

        report_card.setObjectName(
            "contentCard"
        )

        report_layout = QVBoxLayout(
            report_card
        )

        report_layout.setContentsMargins(
            24, 20, 24, 20
        )

        report_layout.setSpacing(12)

        report_title = QLabel("诊断分析报告")

        report_title.setObjectName(
            "sectionTitle"
        )

        report_layout.addWidget(
            report_title
        )

        self.report_output = QPlainTextEdit()
        self.report_output.setObjectName("diagnosisReportOutput")
        # 控件级样式优先于全局样式，确保深色系统主题下报告仍清晰可读。
        self.report_output.setStyleSheet("""
            QPlainTextEdit#diagnosisReportOutput {
                background-color: #FFFFFF;
                color: #243B45;
                placeholder-text-color: #526770;
                border: 1px solid #A8B9BF;
                border-radius: 8px;
                padding: 12px;
                font-family: "Microsoft YaHei UI", "Microsoft YaHei", sans-serif;
                font-size: 14px;
                selection-background-color: #176B5B;
                selection-color: #FFFFFF;
            }
            QPlainTextEdit#diagnosisReportOutput:focus {
                border: 1px solid #176B5B;
            }
        """)

        self.report_output.setReadOnly(True)

        self.report_output.setPlaceholderText(
            "AI 诊断结果将在这里展示。\n\n"
            "诊断内容包括：\n"
            "1. 月度收支概况\n"
            "2. 支出分类结构\n"
            "3. 每日消费趋势\n"
            "4. 预算执行情况\n"
            "5. AI 诊断发现与建议"
        )

        self.report_output.setMinimumHeight(
            350
        )

        report_layout.addWidget(
            self.report_output
        )

        layout.addWidget(
            report_card,
            1
        )

        # 底部提示
        tip = QLabel(
            "提示：诊断仅依据所选月份已记录的真实账目，"
            "不会修改或新增账目。"
        )

        tip.setObjectName(
            "pageDescription"
        )

        tip.setWordWrap(True)

        layout.addWidget(tip)

    # ==================================
    # 提交诊断任务
    # ==================================

    def run_diagnosis(self):
        """校验运行状态并提交所选月份的诊断任务。"""

        if self.worker.isRunning() and not self.worker.tasks.empty():
            self.status_label.setText(
                "当前任务仍在处理中，请稍候。"
            )
            return

        month = self.month_edit.date().toString(
            "yyyy-MM"
        )

        self.report_output.clear()

        self.report_output.setPlainText(
            f"正在分析 {month} 的账目数据...\n\n"
            "请稍候，不要关闭程序。"
        )

        self.status_label.setText(
            f"正在生成 {month} 月度消费诊断..."
        )

        self.run_button.setEnabled(False)

        self.month_edit.setEnabled(False)

        # 启动后台线程
        if not self.worker.isRunning():

            self.worker.start()

        # 提交诊断任务
        self.worker.submit(
            "diagnose",
            month
        )

    # ==================================
    # 任务成功回调
    # ==================================

    def on_succeeded(self, action, result):
        """恢复诊断控件并展示成功生成的报告。"""

        if action != "diagnose":
            return

        self.run_button.setEnabled(True)

        self.month_edit.setEnabled(True)

        self.status_label.setText(
            "诊断完成。"
        )

        self.display_report(result)

    # ==================================
    # 任务失败回调
    # ==================================

    def on_failed(
        self,
        action,
        error_message,
        saved_count
    ):
        """恢复诊断控件并展示可供排查的失败信息。"""

        if action != "diagnose":
            return

        self.run_button.setEnabled(True)

        self.month_edit.setEnabled(True)

        self.status_label.setText(
            "诊断失败，请检查错误信息。"
        )

        self.report_output.setPlainText(
            "AI 月度消费诊断失败。\n\n"
            f"错误信息：{error_message}\n\n"
            "请检查：\n"
            "1. .env 中的 API 配置\n"
            "2. DeepSeek API 余额及服务状态\n"
            "3. 当前网络连接\n"
            "4. 本地数据库及账目数据"
        )

    # ==================================
    # 格式化人民币金额
    # ==================================

    @staticmethod
    def format_money(cents):
        """将整数分格式化为人民币文本。"""

        try:

            return f"¥{int(cents) / 100:,.2f}"

        except (TypeError, ValueError):

            return "—"

    # ==================================
    # 获取分类名称
    # ==================================

    @staticmethod
    def category_name(row):
        """从不同结构的统计行中提取可显示的分类名称。"""

        return (
            row.get("category_name")
            or row.get("name")
            or row.get("category")
            or "未命名分类"
        )

    # ==================================
    # 展示诊断报告
    # ==================================

    def display_report(self, report):
        """将诊断报告字典渲染为可读的纯文本。"""

        if not isinstance(report, dict):

            self.report_output.setPlainText(
                "诊断结果格式错误。"
            )

            return

        lines = []

        month = report.get(
            "month",
            "未知月份"
        )

        status = report.get(
            "status",
            "unknown"
        )

        snapshot = report.get(
            "snapshot",
            {}
        )

        # ==================================
        # 一、报告基本信息
        # ==================================

        lines.append("=" * 48)

        lines.append(
            f"        {month} 月度消费诊断报告"
        )

        lines.append("=" * 48)

        lines.append("")

        lines.append(
            report.get("message", "")
        )

        lines.append("")

        if status == "no_data":

            lines.append(
                "当前月份没有记录账目，暂时无法进行消费分析。"
            )

        # ==================================
        # 二、月度收支概况
        # ==================================

        summary = snapshot.get(
            "summary",
            {}
        )

        lines.append("\n【一、月度收支概况】")

        lines.append(
            f"统计区间："
            f"{summary.get('start_date', '—')} "
            f"至 "
            f"{summary.get('end_date', '—')}"
        )

        lines.append(
            "月度收入："
            + self.format_money(
                summary.get("total_income_cents", 0)
            )
        )

        lines.append(
            "月度支出："
            + self.format_money(
                summary.get("total_expense_cents", 0)
            )
        )

        lines.append(
            "月度结余："
            + self.format_money(
                summary.get("balance_cents", 0)
            )
        )

        lines.append(
            f"记账笔数："
            f"{summary.get('transaction_count', 0)} 笔"
        )

        # ==================================
        # 三、支出分类分析
        # ==================================

        lines.append("\n【二、支出分类分析】")

        categories = snapshot.get(
            "category_breakdown",
            []
        )

        if not categories:

            lines.append("暂无支出分类数据。")

        else:

            for row in categories:

                name = self.category_name(row)

                amount = self.format_money(
                    row.get("total_cents", 0)
                )

                count = row.get(
                    "transaction_count",
                    0
                )

                share = row.get(
                    "share_percent",
                    0
                )

                lines.append(
                    f"- {name}：{amount}，"
                    f"占比 {share}% ，"
                    f"共 {count} 笔"
                )

        # ==================================
        # 四、每日消费趋势
        # ==================================

        lines.append("\n【三、每日消费趋势】")

        daily = snapshot.get(
            "daily_trend",
            []
        )

        if not daily:

            lines.append("暂无每日趋势数据。")

        else:

            for row in daily:

                period = row.get(
                    "period",
                    "未知日期"
                )

                income = self.format_money(
                    row.get("income_cents", 0)
                )

                expense = self.format_money(
                    row.get("expense_cents", 0)
                )

                if (
                    row.get("income_cents", 0)
                    or row.get("expense_cents", 0)
                ):

                    lines.append(
                        f"- {period}："
                        f"收入 {income}，"
                        f"支出 {expense}"
                    )

        # ==================================
        # 五、预算执行情况
        # ==================================

        lines.append("\n【四、预算执行情况】")

        budgets = snapshot.get(
            "budget_status",
            []
        )

        if not budgets:

            lines.append("当前没有设置相关分类预算。")

        else:

            for row in budgets:

                name = self.category_name(row)

                budget = self.format_money(
                    row.get("amount_cents", 0)
                )

                spent = self.format_money(
                    row.get("spent_cents", 0)
                )

                remaining = self.format_money(
                    row.get("remaining_cents", 0)
                )

                ratio = row.get(
                    "usage_ratio"
                )

                if ratio is None:

                    ratio_text = "未计算"

                else:

                    ratio_text = (
                        f"{float(ratio) * 100:.2f}%"
                    )

                over_budget = row.get(
                    "over_budget",
                    False
                )

                status_text = (
                    "已超预算"
                    if over_budget
                    else "未超预算"
                )

                lines.append(
                    f"- {name}："
                    f"预算 {budget}，"
                    f"已支出 {spent}，"
                    f"剩余 {remaining}，"
                    f"使用率 {ratio_text}，"
                    f"{status_text}"
                )

        # ==================================
        # 六、AI 诊断发现
        # ==================================

        lines.append("\n【五、AI 诊断发现】")

        findings = report.get(
            "findings",
            []
        )

        if not findings:

            lines.append("暂无诊断发现。")

        else:

            for index, item in enumerate(
                findings,
                start=1
            ):

                topic = item.get(
                    "topic",
                    "综合分析"
                )

                message = item.get(
                    "message",
                    ""
                )

                topic_label = {
                    "summary": "收支概况", "category": "分类支出",
                    "budget": "预算执行", "potential_anomaly": "支出复核",
                    "habit": "消费观察",
                }.get(topic, topic)
                lines.append(f"{index}. [{topic_label}] {message}")

        # ==================================
        # 七、AI 建议
        # ==================================

        lines.append("\n【六、AI 消费建议】")

        recommendations = report.get(
            "recommendations",
            []
        )

        if not recommendations:

            lines.append("当前没有生成具体建议。")

        else:

            for index, item in enumerate(
                recommendations,
                start=1
            ):

                message = item.get(
                    "message",
                    ""
                )

                evidence_id = item.get(
                    "evidence_id",
                    ""
                )

                lines.append(
                    f"{index}. {message}"
                )

                lines.append(
                    f"   对应证据：{evidence_label(evidence_id, item.get('evidence', {}))}"
                )

        # ==================================
        # 八、分析局限
        # ==================================

        lines.append("\n【七、分析局限】")

        limitations = report.get(
            "limitations",
            []
        )

        for index, item in enumerate(
            limitations,
            start=1
        ):

            lines.append(
                f"{index}. {item}"
            )

        # ==================================
        # 输出报告
        # ==================================

        lines.append("\n" + "=" * 48)

        lines.append(
            "报告生成完毕。请结合实际账目核对分析结果。"
        )

        lines.append("=" * 48)

        self.report_output.setPlainText(
            "\n".join(lines)
        )

        # 自动滚动到报告开头
        self.report_output.verticalScrollBar().setValue(0)

    # ==================================
    # 关闭页面时安全释放线程
    # ==================================

    def shutdown(self):
        """停止诊断页面的后台工作线程。"""

        if not self.worker.isRunning():

            return True

        return self.worker.shutdown(
            timeout_ms=10000
        )
