from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt

from analytics import AnalyticsService
from charts import ChartService
from dbmanager import DBmanager


class ChartServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp_dir = TemporaryDirectory()
        self.db = DBmanager(Path(self._temp_dir.name) / "test.db")
        self.analytics = AnalyticsService(self.db)
        self.charts = ChartService(self.analytics, dpi=100)

        self.food = self.db.add_category("Food", "expense")
        self.travel = self.db.add_category("Travel", "expense")
        self.salary = self.db.add_category("Salary", "income")

        self.db.add_transaction(
            "expense",
            5000,
            self.food["id"],
            "2026-01-02",
        )
        self.db.add_transaction(
            "expense",
            25000,
            self.travel["id"],
            "2026-01-03",
        )
        self.db.add_transaction(
            "income",
            100000,
            self.salary["id"],
            "2026-01-01",
        )
        self.db.set_budget(self.food["id"], "2026-01", 6000)
        self.db.set_budget(self.travel["id"], "2026-01", 20000)

    def tearDown(self) -> None:
        plt.close("all")
        self._temp_dir.cleanup()

    def test_category_chart_uses_analytics_breakdown(self) -> None:
        figure = self.charts.create_category_chart(
            "2026-01-01",
            "2026-01-31",
        )
        axis = figure.axes[0]

        self.assertEqual(len(axis.patches), 2)
        self.assertEqual(len(axis.legend_.texts), 2)
        legend_labels = [text.get_text() for text in axis.legend_.texts]
        self.assertIn("Food  ¥50.00", legend_labels)
        self.assertIn("Travel  ¥250.00", legend_labels)

    def test_trend_chart_plots_income_and_expense(self) -> None:
        figure = self.charts.create_trend_chart(
            "2026-01-01",
            "2026-01-03",
        )
        axis = figure.axes[0]

        self.assertEqual(len(axis.lines), 2)
        self.assertEqual(list(axis.lines[0].get_xdata()), [0, 1, 2])
        self.assertEqual(list(axis.lines[0].get_ydata()), [1000.0, 0.0, 0.0])
        self.assertEqual(list(axis.lines[1].get_ydata()), [0.0, 50.0, 250.0])

    def test_budget_chart_marks_over_budget(self) -> None:
        figure = self.charts.create_budget_chart("2026-01")
        axis = figure.axes[0]
        text_values = [text.get_text() for text in axis.texts]

        self.assertEqual(len(axis.patches), 4)
        self.assertIn("83.3%", text_values)
        self.assertIn("125.0%", text_values)

    def test_empty_data_renders_without_errors(self) -> None:
        category_figure = self.charts.create_category_chart(
            "2026-02-01",
            "2026-02-28",
        )
        self.assertEqual(len(category_figure.axes[0].patches), 0)
        self.assertIn(
            "本期暂无支出数据",
            [text.get_text() for text in category_figure.axes[0].texts],
        )

        budget_figure = self.charts.create_budget_chart("2026-02")
        self.assertEqual(len(budget_figure.axes[0].patches), 0)
        self.assertIn(
            "该月份尚未设置分类预算",
            [text.get_text() for text in budget_figure.axes[0].texts],
        )

        trend_figure = self.charts.create_trend_chart(
            "2026-02-01",
            "2026-02-02",
        )
        self.assertEqual(len(trend_figure.axes[0].lines), 2)
        self.assertEqual(
            list(trend_figure.axes[0].lines[0].get_ydata()),
            [0.0, 0.0],
        )

    def test_dashboard_save_and_show(self) -> None:
        figure = self.charts.create_dashboard(
            "2026-01-01",
            "2026-01-31",
            granularity="week",
        )
        self.assertEqual(len(figure.axes), 4)

        path = self.charts.save_figure(
            figure,
            Path(self._temp_dir.name) / "reports" / "dashboard.png",
        )
        self.assertTrue(path.exists())
        self.assertGreater(path.stat().st_size, 1000)

        with patch("charts._open_rendered_preview") as preview:
            returned = self.charts.show_figure(
                figure,
                title="Chart test",
                block=False,
            )

        self.assertIs(returned, figure)
        preview.assert_called_once_with(figure)
        self.charts.close_figure(figure)

    def test_invalid_arguments_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            ChartService(self.analytics, dpi=0)

        figure = self.charts.create_trend_chart(
            "2026-01-01",
            "2026-01-02",
        )
        with self.assertRaises(ValueError):
            self.charts.save_figure(
                figure,
                Path(self._temp_dir.name) / "chart.txt",
            )

        with self.assertRaises(ValueError):
            self.charts.show_figure("not a figure")


if __name__ == "__main__":
    unittest.main()
