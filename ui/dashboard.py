"""财务总览页面，展示月度统计、收支图表和最近账目。"""

from decimal import Decimal

from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFrame,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
    QScrollArea
)

from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg

from back.date_utils import month_bounds


class DashboardPage(QWidget):
    """按月汇总账目并绘制统计图表的首页。"""

    def __init__(self, db, analytics):
        super().__init__()

        self.db = db
        self.analytics = analytics

        # 当前查看的月份
        today = QDate.currentDate()

        self.current_month = QDate(
            today.year(), today.month(), 1
        )

        # 保存统计卡片的引用
        self.stat_labels = {}

        # Matplotlib 中文字体
        self.chart_font = FontProperties(
            family=[
                "Microsoft YaHei",
                "SimHei",
                "Noto Sans CJK SC",
                "DejaVu Sans"
            ],
            size=10
        )

        self.init_ui()

    def init_ui(self):
        """创建月份选择、统计卡片、图表和最近账目区域。"""

        self.setObjectName("contentPage")

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        # 使用滚动区域，适应不同大小的窗口
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        outer_layout.addWidget(scroll)

        content = QWidget()
        content.setObjectName("contentPage")
        scroll.setWidget(content)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(18)

        # =========================
        # 顶部标题和月份选择
        # =========================

        header = QHBoxLayout()

        title = QLabel("财务总览")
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
            "让每一笔消费，都有迹可循。"
        )
        subtitle.setObjectName("pageDescription")
        layout.addWidget(subtitle)

        # =========================
        # 收支统计卡片
        # =========================

        cards = QHBoxLayout()
        cards.setSpacing(12)

        card_info = [
            ("income", "月度收入", "#218C77"),
            ("expense", "月度支出", "#C46D45"),
            ("balance", "月度结余", "#30475C"),
            ("count", "记账笔数", "#30475C")
        ]

        for key, name, color in card_info:

            card = self.create_stat_card(
                key, name, color
            )

            cards.addWidget(card, 1)

        layout.addLayout(cards)

        # =========================
        # 图表展示区域
        # =========================

        charts_layout = QHBoxLayout()
        charts_layout.setSpacing(15)

        # 收支趋势图
        trend_card = QFrame()
        trend_card.setObjectName("contentCard")

        trend_layout = QVBoxLayout(trend_card)
        trend_layout.setContentsMargins(16, 16, 16, 12)

        trend_title = QLabel("收支趋势")
        trend_title.setObjectName("sectionTitle")
        trend_layout.addWidget(trend_title)

        self.trend_figure = Figure(
            figsize=(5, 3),
            facecolor="#FFFFFF",
            constrained_layout=True
        )

        self.trend_canvas = FigureCanvasQTAgg(
            self.trend_figure
        )

        self.trend_canvas.setMinimumHeight(240)

        trend_layout.addWidget(self.trend_canvas, 1)

        charts_layout.addWidget(trend_card, 3)

        # 支出分类环形图
        category_card = QFrame()
        category_card.setObjectName("contentCard")

        category_layout = QVBoxLayout(category_card)
        category_layout.setContentsMargins(
            16, 16, 16, 12
        )

        category_title = QLabel("支出分类")
        category_title.setObjectName("sectionTitle")
        category_layout.addWidget(category_title)

        self.category_figure = Figure(
            figsize=(4, 3),
            facecolor="#FFFFFF",
            constrained_layout=True
        )

        self.category_canvas = FigureCanvasQTAgg(
            self.category_figure
        )

        self.category_canvas.setMinimumHeight(240)

        category_layout.addWidget(
            self.category_canvas, 1
        )

        charts_layout.addWidget(category_card, 2)

        layout.addLayout(charts_layout, 1)

        # =========================
        # 最近账目区域
        # =========================

        recent_card = QFrame()
        recent_card.setObjectName("contentCard")

        recent_layout = QVBoxLayout(recent_card)
        recent_layout.setContentsMargins(
            18, 16, 18, 16
        )

        recent_title = QLabel("最近账目")
        recent_title.setObjectName("sectionTitle")

        recent_layout.addWidget(recent_title)

        self.recent_table = QTableWidget()
        self.recent_table.setColumnCount(5)

        self.recent_table.setHorizontalHeaderLabels([
            "日期",
            "类型",
            "分类",
            "备注",
            "金额（元）"
        ])

        self.recent_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )

        self.recent_table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection
        )

        self.recent_table.setShowGrid(False)
        self.recent_table.setAlternatingRowColors(True)

        self.recent_table.verticalHeader().hide()

        self.recent_table.verticalHeader() \
            .setDefaultSectionSize(34)

        header = self.recent_table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            3, QHeaderView.ResizeMode.Stretch
        )

        self.recent_table.setStyleSheet("""
            QTableWidget {
                background-color: #FFFFFF;
                alternate-background-color: #F7FAFA;
                border: none;
                color: #243B45;
            }

            QHeaderView::section {
                background-color: #EDF3F2;
                color: #526C73;
                border: none;
                padding: 8px;
                font-weight: bold;
            }
        """)

        self.recent_table.setMinimumHeight(150)
        self.recent_table.setMaximumHeight(220)

        recent_layout.addWidget(self.recent_table)

        self.recent_tip = QLabel("")
        self.recent_tip.setObjectName("pageDescription")

        recent_layout.addWidget(self.recent_tip)

        layout.addWidget(recent_card)

        # 底部状态信息
        self.status_label = QLabel("")
        self.status_label.setObjectName("pageDescription")

        layout.addWidget(self.status_label)

    def create_stat_card(self, key, title, color):
        """创建一张统计卡片。"""

        card = QFrame()
        card.setObjectName("contentCard")
        card.setMinimumHeight(105)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 15, 18, 15)

        title_label = QLabel(title)
        title_label.setObjectName("statTitle")

        value_label = QLabel(
            "0 笔" if key == "count" else "¥ 0.00"
        )

        value_label.setStyleSheet(
            f"color: {color};"
            "font-size: 24px;"
            "font-weight: bold;"
        )

        self.stat_labels[key] = value_label

        layout.addWidget(title_label)
        layout.addWidget(value_label)

        return card

    def change_month(self, offset):
        """切换到上个月或下个月。"""

        self.current_month = (
            self.current_month.addMonths(offset)
        )

        self.refresh()

    def reset_month(self):
        """返回当前月份。"""

        today = QDate.currentDate()

        self.current_month = QDate(
            today.year(), today.month(), 1
        )

        self.refresh()

    def refresh(self):
        """重新读取真实统计数据并刷新全部内容。"""

        month = self.current_month.toString("yyyy-MM")

        self.month_label.setText(
            self.current_month.toString(
                "yyyy年MM月"
            )
        )

        try:

            # 使用后端提供的一致性统计快照
            snapshot = (
                self.analytics.get_diagnosis_snapshot(month)
            )

            summary = snapshot["summary"]

            trend = snapshot["daily_trend"]

            categories = snapshot["category_breakdown"]

            # 获取月份的起止日期
            start_date, end_date = month_bounds(month)

            # 获取该月最近五笔账目
            result = self.db.list_transactions(
                start_date=start_date,
                end_date=end_date,
                limit=5,
                offset=0
            )

            # 更新统计卡片
            self.stat_labels["income"].setText(
                self.format_money(
                    summary["total_income_cents"]
                )
            )

            self.stat_labels["expense"].setText(
                self.format_money(
                    summary["total_expense_cents"]
                )
            )

            self.stat_labels["balance"].setText(
                self.format_money(
                    summary["balance_cents"]
                )
            )

            self.stat_labels["count"].setText(
                f'{summary["transaction_count"]} 笔'
            )

            # 刷新趋势图
            self.draw_trend(trend)

            # 刷新支出分类图
            self.draw_categories(categories)

            # 刷新最近账目
            self.update_recent(
                result["items"]
            )

            self.status_label.setText(
                f"统计区间：{start_date} 至 {end_date}"
            )

        except Exception as e:

            # 避免月份切换失败时展示旧数据
            for label in self.stat_labels.values():
                label.setText("--")

            self.recent_table.setRowCount(0)

            self.recent_tip.setText("账目加载失败")

            self.show_empty_chart(
                self.trend_figure,
                self.trend_canvas,
                "统计加载失败"
            )

            self.show_empty_chart(
                self.category_figure,
                self.category_canvas,
                "统计加载失败"
            )

            self.status_label.setText(
                f"数据加载失败：{e}"
            )

    @staticmethod
    def format_money(cents):
        """将整数分转换为金额显示文本。"""

        amount = Decimal(cents) / 100

        return f"¥ {amount:,.2f}"

    def show_empty_chart(
        self, figure, canvas, message
    ):
        """图表没有数据时显示提示。"""

        figure.clear()

        ax = figure.add_subplot(111)
        ax.axis("off")

        ax.text(
            0.5,
            0.5,
            message,
            ha="center",
            va="center",
            color="#90A3AA",
            fontproperties=self.chart_font
        )

        canvas.draw_idle()

    def draw_trend(self, trend):
        """绘制每日收入和支出的折线图。"""

        if not trend or not any(
            item["income_cents"]
            or item["expense_cents"]
            for item in trend
        ):
            self.show_empty_chart(
                self.trend_figure,
                self.trend_canvas,
                "该月暂无收支记录"
            )
            return

        self.trend_figure.clear()

        ax = self.trend_figure.add_subplot(111)

        # 取日期中的“日”
        days = [
            int(item["period"][-2:])
            for item in trend
        ]

        income = [
            item["income_cents"] / 100
            for item in trend
        ]

        expense = [
            item["expense_cents"] / 100
            for item in trend
        ]

        # 收入折线
        ax.plot(
            days,
            income,
            label="收入",
            color="#218C77",
            linewidth=2.2,
            marker="o",
            markersize=3
        )

        ax.fill_between(
            days,
            income,
            color="#218C77",
            alpha=0.08
        )

        # 支出折线
        ax.plot(
            days,
            expense,
            label="支出",
            color="#D28A60",
            linewidth=2,
            marker="o",
            markersize=3
        )

        ax.set_xlabel(
            "日期（日）",
            fontproperties=self.chart_font,
            color="#75898F"
        )

        ax.set_ylabel(
            "金额（元）",
            fontproperties=self.chart_font,
            color="#75898F"
        )

        # 设置横坐标刻度
        ticks = sorted(set(
            [days[0]]
            + days[6::7]
            + [days[-1]]
        ))

        ax.set_xticks(ticks)

        ax.set_xlim(days[0], days[-1])

        ax.set_ylim(bottom=0)

        ax.grid(
            axis="y",
            linestyle="--",
            alpha=0.2
        )

        ax.set_axisbelow(True)

        ax.legend(
            loc="upper left",
            frameon=False,
            prop=self.chart_font
        )

        # 美化坐标轴
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        ax.spines["left"].set_color("#DCE6E6")
        ax.spines["bottom"].set_color("#DCE6E6")

        ax.tick_params(
            colors="#75898F",
            labelsize=9
        )

        self.trend_canvas.draw_idle()

    def draw_categories(self, categories):
        """绘制支出分类环形图。"""

        if not categories:

            self.show_empty_chart(
                self.category_figure,
                self.category_canvas,
                "该月暂无支出记录"
            )
            return

        self.category_figure.clear()

        ax = self.category_figure.add_subplot(111)

        labels = [
            item["category_name"]
            for item in categories
        ]

        values = [
            item["total_cents"]
            for item in categories
        ]

        total = sum(values)

        if total <= 0:
            self.show_empty_chart(
                self.category_figure,
                self.category_canvas,
                "该月暂无支出记录"
            )
            return

        # 分类太多时合并较小分类，仅用于图表显示
        if len(values) > 6:

            labels = labels[:5] + ["其他分类"]

            values = values[:5] + [
                sum(values[5:])
            ]

        colors = [
            "#218C77",
            "#789CC0",
            "#E4B875",
            "#8FAEA4",
            "#C58CA0",
            "#B4C2CC"
        ]

        # 绘制环形图
        wedges, _ = ax.pie(
            values,
            colors=colors[:len(values)],
            startangle=90,
            counterclock=False,
            wedgeprops={
                "width": 0.30,
                "edgecolor": "white",
                "linewidth": 2
            }
        )

        # 环形图中心文字
        ax.text(
            0,
            0.13,
            "总支出",
            ha="center",
            va="center",
            color="#75898F",
            fontproperties=self.chart_font
        )

        ax.text(
            0,
            -0.12,
            self.format_money(total),
            ha="center",
            va="center",
            fontsize=13,
            fontweight="bold",
            color="#18343D"
        )

        legend_labels = [

            f"{name}  {value / total * 100:.1f}%"

            for name, value
            in zip(labels, values)
        ]

        ax.legend(
            wedges,
            legend_labels,
            loc="upper center",
            bbox_to_anchor=(0.5, -0.02),
            frameon=False,
            ncol=2,
            prop=self.chart_font
        )

        ax.set_aspect("equal")

        self.category_canvas.draw_idle()

    def update_recent(self, records):
        """更新最近账目表格。"""

        self.recent_table.setRowCount(
            len(records)
        )

        for row, record in enumerate(records):

            is_income = (
                record["kind"] == "income"
            )

            kind_text = (
                "收入" if is_income else "支出"
            )

            amount = Decimal(
                record["amount_cents"]
            ) / 100

            sign = "+" if is_income else "-"

            values = [
                record["occurred_on"],
                kind_text,
                record["category_name"],
                record["note"],
                f"{sign}{amount:,.2f}"
            ]

            for column, value in enumerate(values):

                item = QTableWidgetItem(
                    str(value)
                )

                if column != 3:

                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                if column == 4:

                    color = (
                        "#218C77"
                        if is_income
                        else "#C46D45"
                    )

                    item.setForeground(
                        QColor(color)
                    )

                self.recent_table.setItem(
                    row, column, item
                )

        if records:

            self.recent_tip.setText(
                f"显示该月最近 {len(records)} 笔账目"
            )

        else:

            self.recent_tip.setText(
                "该月暂无账目，快去记录第一笔消费吧！"
            )
