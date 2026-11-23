from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import matplotlib


def _configure_default_backend() -> None:
    """在缺少可用 Tk 环境时退回到无界面渲染。"""
    if os.environ.get("MPLBACKEND"):
        return

    try:
        import tkinter

        interpreter = tkinter.Tcl()
        interpreter.eval("info patchlevel")
    except Exception:
        matplotlib.use("Agg", force=True)


_configure_default_backend()

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.font_manager import fontManager
from matplotlib.ticker import FuncFormatter

from analytics import AnalyticsService
from date_utils import normalize_date, normalize_granularity, normalize_month

_KIND_LABELS = {
    "expense": "支出",
    "income": "收入",
}
_COLORS = (
    "#2563EB",
    "#14B8A6",
    "#F59E0B",
    "#8B5CF6",
    "#EF4444",
    "#06B6D4",
    "#84CC16",
    "#F97316",
    "#64748B",
)
_TEXT_COLOR = "#0F172A"
_MUTED_COLOR = "#64748B"
_GRID_COLOR = "#E2E8F0"
_BACKGROUND_COLOR = "#FFFFFF"
_INCOME_COLOR = "#0F9F7A"
_EXPENSE_COLOR = "#E85D3F"
_BUDGET_COLOR = "#CBD5E1"
_OVER_BUDGET_COLOR = "#DC2626"
_FONT_CANDIDATES = (
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "WenQuanYi Micro Hei",
    "Arial Unicode MS",
    "DejaVu Sans",
)
_SUPPORTED_IMAGE_SUFFIXES = {".png", ".pdf", ".svg", ".jpg", ".jpeg"}


class ChartService:
    """把统计结果绘制成可显示、可保存的 Matplotlib 图表。"""

    def __init__(self, analytics: AnalyticsService, *, dpi: int = 120):
        if isinstance(dpi, bool) or not isinstance(dpi, int) or dpi <= 0:
            raise ValueError("dpi must be a positive integer")

        self._analytics = analytics
        self._dpi = dpi

    def create_category_chart(
        self,
        start_date: str | date,
        end_date: str | date,
        kind: str = "expense",
    ) -> Figure:
        """绘制指定时间段内收入或支出的分类金额占比。"""
        start_date = normalize_date(start_date)
        end_date = normalize_date(end_date)
        breakdown = self._analytics.get_category_breakdown(
            start_date,
            end_date,
            kind,
        )

        with plt.rc_context(_font_settings()):
            figure, axis = plt.subplots(
                figsize=(8.2, 5.4),
                dpi=self._dpi,
                constrained_layout=True,
            )
            _style_figure(figure)
            _draw_category_chart(axis, breakdown, kind)
            figure.suptitle(
                f"{start_date} 至 {end_date} {_KIND_LABELS[kind]}分类占比",
                color=_TEXT_COLOR,
                fontsize=16,
                fontweight="bold",
            )

        return figure

    def create_trend_chart(
        self,
        start_date: str | date,
        end_date: str | date,
        granularity: str = "day",
    ) -> Figure:
        """绘制指定时间段内的收入与支出趋势。"""
        start_date = normalize_date(start_date)
        end_date = normalize_date(end_date)
        granularity = normalize_granularity(granularity)
        trend = self._analytics.get_trend(
            start_date,
            end_date,
            granularity,
        )

        with plt.rc_context(_font_settings()):
            figure, axis = plt.subplots(
                figsize=(10, 5.4),
                dpi=self._dpi,
                constrained_layout=True,
            )
            _style_figure(figure)
            _draw_trend_chart(axis, trend, granularity)
            figure.suptitle(
                f"{start_date} 至 {end_date} 收支趋势",
                color=_TEXT_COLOR,
                fontsize=16,
                fontweight="bold",
            )

        return figure

    def create_budget_chart(self, month: str) -> Figure:
        """绘制月度各分类的预算额、实际支出和执行状态。"""
        month = normalize_month(month)
        budget_status = self._analytics.get_budget_status(month)

        with plt.rc_context(_font_settings()):
            figure, axis = plt.subplots(
                figsize=(10, 5.8),
                dpi=self._dpi,
                constrained_layout=True,
            )
            _style_figure(figure)
            _draw_budget_chart(axis, budget_status)
            figure.suptitle(
                f"{month} 预算执行",
                color=_TEXT_COLOR,
                fontsize=16,
                fontweight="bold",
            )

        return figure

    def create_dashboard(
        self,
        start_date: str | date,
        end_date: str | date,
        granularity: str = "day",
        budget_month: str | None = None,
    ) -> Figure:
        """绘制汇总、分类占比、收支趋势和预算执行的组合面板。"""
        start_date = normalize_date(start_date)
        end_date = normalize_date(end_date)
        granularity = normalize_granularity(granularity)
        budget_month = normalize_month(budget_month or end_date[:7])
        summary = self._analytics.get_summary(start_date, end_date)
        breakdown = self._analytics.get_category_breakdown(
            start_date,
            end_date,
        )
        trend = self._analytics.get_trend(
            start_date,
            end_date,
            granularity,
        )
        budget_status = self._analytics.get_budget_status(budget_month)

        with plt.rc_context(_font_settings()):
            figure = plt.figure(
                figsize=(15, 9.5),
                dpi=self._dpi,
                constrained_layout=True,
            )
            _style_figure(figure)
            grid = figure.add_gridspec(2, 2)
            summary_axis = figure.add_subplot(grid[0, 0])
            category_axis = figure.add_subplot(grid[0, 1])
            trend_axis = figure.add_subplot(grid[1, 0])
            budget_axis = figure.add_subplot(grid[1, 1])

            _draw_summary(summary_axis, summary)
            _draw_category_chart(category_axis, breakdown, "expense")
            _draw_trend_chart(trend_axis, trend, granularity)
            _draw_budget_chart(
                budget_axis,
                budget_status,
                title=f"{budget_month} 预算执行",
            )
            figure.suptitle(
                f"{start_date} 至 {end_date} 财务总览",
                color=_TEXT_COLOR,
                fontsize=19,
                fontweight="bold",
            )

        return figure

    @staticmethod
    def save_figure(
        figure: Figure,
        path: str | Path,
        *,
        dpi: int | None = None,
    ) -> Path:
        """把图表保存为 PNG、PDF、SVG 或 JPEG 文件。"""
        if not isinstance(figure, Figure):
            raise ValueError("figure must be a matplotlib Figure")

        target = Path(path).expanduser()
        suffix = target.suffix.lower()

        if suffix not in _SUPPORTED_IMAGE_SUFFIXES:
            raise ValueError(
                "path must end with .png, .pdf, .svg, .jpg, or .jpeg"
            )

        if dpi is not None and (
            isinstance(dpi, bool)
            or not isinstance(dpi, int)
            or dpi <= 0
        ):
            raise ValueError("dpi must be a positive integer")

        target.parent.mkdir(parents=True, exist_ok=True)
        with plt.rc_context(_font_settings()):
            figure.savefig(
                target,
                dpi=dpi or figure.dpi,
                bbox_inches="tight",
                facecolor=figure.get_facecolor(),
            )
        return target

    @staticmethod
    def show_figure(
        figure: Figure,
        *,
        title: str | None = None,
        block: bool = True,
    ) -> Figure:
        """打开 Matplotlib 窗口显示图表；调用方负责按需关闭图表。"""
        if not isinstance(figure, Figure):
            raise ValueError("figure must be a matplotlib Figure")

        manager = getattr(figure.canvas, "manager", None)
        if title and manager is not None:
            manager.set_window_title(title)

        if _is_interactive_backend():
            plt.show(block=block)
        else:
            _open_rendered_preview(figure)

        return figure

    @staticmethod
    def close_figure(figure: Figure) -> None:
        """关闭图表并释放其占用的窗口资源。"""
        if not isinstance(figure, Figure):
            raise ValueError("figure must be a matplotlib Figure")

        plt.close(figure)


def _font_settings() -> dict[str, Any]:
    installed = {font.name for font in fontManager.ttflist}
    primary = next(
        (
            family
            for family in _FONT_CANDIDATES
            if family in installed
        ),
        "DejaVu Sans",
    )
    families = [primary]
    if primary != "DejaVu Sans":
        families.append("DejaVu Sans")

    return {
        "font.family": families,
        "font.sans-serif": families,
        "axes.unicode_minus": False,
    }


def _is_interactive_backend() -> bool:
    backend = plt.get_backend().lower()
    return backend != "agg" and "inline" not in backend


def _open_rendered_preview(figure: Figure) -> Path:
    path = (
        Path(tempfile.gettempdir())
        / f"pennypilot-chart-{uuid.uuid4().hex}.png"
    )
    with plt.rc_context(_font_settings()):
        figure.savefig(
            path,
            dpi=figure.dpi,
            bbox_inches="tight",
            facecolor=figure.get_facecolor(),
        )
    _open_image_file(path)
    return path


def _open_image_file(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(path)
        return

    command = ["open", str(path)] if sys.platform == "darwin" else [
        "xdg-open",
        str(path),
    ]
    subprocess.Popen(
        command,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _style_figure(figure: Figure) -> None:
    figure.set_facecolor(_BACKGROUND_COLOR)


def _style_axis(axis: Axes, *, grid_axis: str = "y") -> None:
    axis.set_facecolor(_BACKGROUND_COLOR)
    axis.grid(
        axis=grid_axis,
        color=_GRID_COLOR,
        linewidth=0.8,
        alpha=0.9,
    )
    axis.set_axisbelow(True)

    for side in ("top", "right"):
        axis.spines[side].set_visible(False)

    for side in ("left", "bottom"):
        axis.spines[side].set_color(_GRID_COLOR)

    axis.tick_params(colors=_MUTED_COLOR, labelsize=9)


def _draw_empty(axis: Axes, message: str) -> None:
    axis.text(
        0.5,
        0.5,
        message,
        transform=axis.transAxes,
        ha="center",
        va="center",
        color=_MUTED_COLOR,
        fontsize=12,
    )


def _draw_category_chart(
    axis: Axes,
    rows: list[dict[str, Any]],
    kind: str,
) -> None:
    axis.set_title(
        f"{_KIND_LABELS[kind]}分类占比",
        color=_TEXT_COLOR,
        fontsize=13,
        fontweight="bold",
        loc="left",
    )

    if not rows:
        axis.set_axis_off()
        _draw_empty(axis, f"本期暂无{_KIND_LABELS[kind]}数据")
        return

    visible_rows = _merge_small_categories(rows)
    labels = [str(row["category_name"]) for row in visible_rows]
    values = [_to_yuan(row["total_cents"]) for row in visible_rows]
    total = sum(values)
    colors = [
        _COLORS[index % len(_COLORS)]
        for index in range(len(values))
    ]

    wedges, _, _ = axis.pie(
        values,
        colors=colors,
        startangle=90,
        counterclock=False,
        autopct=lambda percent: (
            f"{percent:.1f}%"
            if percent >= 5
            else ""
        ),
        pctdistance=0.78,
        textprops={"color": "white", "fontsize": 9},
        wedgeprops={
            "width": 0.44,
            "edgecolor": _BACKGROUND_COLOR,
            "linewidth": 2,
        },
    )
    axis.text(
        0,
        0.08,
        "合计",
        ha="center",
        va="center",
        color=_MUTED_COLOR,
        fontsize=9,
    )
    axis.text(
        0,
        -0.07,
        _format_cny_from_yuan(total),
        ha="center",
        va="center",
        color=_TEXT_COLOR,
        fontsize=14,
        fontweight="bold",
    )
    axis.legend(
        wedges,
        [
            f"{label}  {_format_cny_from_yuan(value)}"
            for label, value in zip(labels, values)
        ],
        loc="center left",
        bbox_to_anchor=(0.98, 0.5),
        frameon=False,
        fontsize=9,
        labelcolor=_TEXT_COLOR,
    )
    axis.set_aspect("equal")


def _draw_trend_chart(
    axis: Axes,
    trend: list[dict[str, Any]],
    granularity: str,
) -> None:
    title = {
        "day": "每日收支趋势",
        "week": "每周收支趋势",
        "month": "每月收支趋势",
    }[granularity]
    axis.set_title(
        title,
        color=_TEXT_COLOR,
        fontsize=13,
        fontweight="bold",
        loc="left",
    )
    _style_axis(axis)

    if not trend:
        _draw_empty(axis, "所选时间段暂无趋势数据")
        return

    periods = [str(item["period"]) for item in trend]
    positions = list(range(len(periods)))
    income = [
        _to_yuan(item["income_cents"])
        for item in trend
    ]
    expense = [
        _to_yuan(item["expense_cents"])
        for item in trend
    ]

    income_line, = axis.plot(
        positions,
        income,
        color=_INCOME_COLOR,
        linewidth=2.2,
        marker="o",
        markersize=4,
        label="收入",
    )
    expense_line, = axis.plot(
        positions,
        expense,
        color=_EXPENSE_COLOR,
        linewidth=2.2,
        marker="o",
        markersize=4,
        label="支出",
    )
    axis.fill_between(
        positions,
        expense,
        color=_EXPENSE_COLOR,
        alpha=0.08,
    )

    tick_positions = _tick_positions(len(periods))
    axis.set_xticks(
        tick_positions,
        [periods[index] for index in tick_positions],
        rotation=35 if len(tick_positions) > 7 else 0,
        ha="right" if len(tick_positions) > 7 else "center",
    )
    axis.yaxis.set_major_formatter(
        FuncFormatter(lambda value, _: f"¥{value:,.0f}")
    )
    axis.margins(x=0.02, y=0.15)
    axis.legend(
        handles=[income_line, expense_line],
        loc="upper left",
        frameon=False,
        ncol=2,
        labelcolor=_TEXT_COLOR,
    )


def _draw_budget_chart(
    axis: Axes,
    rows: list[dict[str, Any]],
    *,
    title: str = "预算与支出",
) -> None:
    axis.set_title(
        title,
        color=_TEXT_COLOR,
        fontsize=13,
        fontweight="bold",
        loc="left",
    )
    _style_axis(axis, grid_axis="x")

    if not rows:
        _draw_empty(axis, "该月份尚未设置分类预算")
        return

    labels = [str(row["category_name"]) for row in rows]
    budgets = [_to_yuan(row["amount_cents"]) for row in rows]
    spent = [_to_yuan(row["spent_cents"]) for row in rows]
    positions = list(range(len(rows)))
    height = 0.36
    spent_colors = [
        _OVER_BUDGET_COLOR if row["over_budget"] else _COLORS[0]
        for row in rows
    ]

    budget_bars = axis.barh(
        [position + height / 2 for position in positions],
        budgets,
        height=height,
        color=_BUDGET_COLOR,
        label="预算",
    )
    spent_bars = axis.barh(
        [position - height / 2 for position in positions],
        spent,
        height=height,
        color=spent_colors,
        label="实际支出",
    )
    axis.set_yticks(positions, labels)
    axis.invert_yaxis()
    axis.xaxis.set_major_formatter(
        FuncFormatter(lambda value, _: f"¥{value:,.0f}")
    )
    axis.margins(x=0.18)

    max_value = max([*budgets, *spent, 0])
    label_offset = max_value * 0.02 if max_value else 1

    for position, row, budget, spent_value in zip(
        positions,
        rows,
        budgets,
        spent,
    ):
        ratio = row.get("usage_ratio")
        ratio_text = (
            f"{float(ratio) * 100:.1f}%"
            if ratio is not None
            else "预算为 0"
        )
        axis.text(
            max(budget, spent_value) + label_offset,
            position,
            ratio_text,
            ha="left",
            va="center",
            color=(
                _OVER_BUDGET_COLOR
                if row["over_budget"]
                else _MUTED_COLOR
            ),
            fontsize=8.5,
        )

    axis.legend(
        handles=[budget_bars, spent_bars],
        loc="lower right",
        frameon=False,
        ncol=2,
        labelcolor=_TEXT_COLOR,
    )


def _draw_summary(
    axis: Axes,
    summary: dict[str, Any],
) -> None:
    axis.set_axis_off()
    income = _format_cny(summary["total_income_cents"])
    expense = _format_cny(summary["total_expense_cents"])
    balance = _format_cny(summary["balance_cents"])
    transaction_count = int(summary["transaction_count"])

    axis.text(
        0.0,
        0.96,
        "收支概览",
        transform=axis.transAxes,
        ha="left",
        va="top",
        color=_TEXT_COLOR,
        fontsize=13,
        fontweight="bold",
    )
    axis.text(
        0.0,
        0.78,
        "收入",
        transform=axis.transAxes,
        ha="left",
        va="top",
        color=_MUTED_COLOR,
        fontsize=10,
    )
    axis.text(
        1.0,
        0.78,
        income,
        transform=axis.transAxes,
        ha="right",
        va="top",
        color=_INCOME_COLOR,
        fontsize=18,
        fontweight="bold",
    )
    axis.text(
        0.0,
        0.57,
        "支出",
        transform=axis.transAxes,
        ha="left",
        va="top",
        color=_MUTED_COLOR,
        fontsize=10,
    )
    axis.text(
        1.0,
        0.57,
        expense,
        transform=axis.transAxes,
        ha="right",
        va="top",
        color=_EXPENSE_COLOR,
        fontsize=18,
        fontweight="bold",
    )
    axis.text(
        0.0,
        0.36,
        "结余",
        transform=axis.transAxes,
        ha="left",
        va="top",
        color=_MUTED_COLOR,
        fontsize=10,
    )
    axis.text(
        1.0,
        0.36,
        balance,
        transform=axis.transAxes,
        ha="right",
        va="top",
        color=_TEXT_COLOR,
        fontsize=18,
        fontweight="bold",
    )
    axis.text(
        0.0,
        0.08,
        f"共 {transaction_count} 笔账目",
        transform=axis.transAxes,
        ha="left",
        va="bottom",
        color=_MUTED_COLOR,
        fontsize=9.5,
    )


def _merge_small_categories(
    rows: list[dict[str, Any]],
    max_slices: int = 8,
) -> list[dict[str, Any]]:
    ordered = sorted(
        rows,
        key=lambda row: int(row["total_cents"]),
        reverse=True,
    )

    if len(ordered) <= max_slices:
        return ordered

    visible = ordered[: max_slices - 1]
    rest = ordered[max_slices - 1 :]
    visible.append(
        {
            "category_name": "其他",
            "total_cents": sum(int(row["total_cents"]) for row in rest),
            "transaction_count": sum(
                int(row["transaction_count"])
                for row in rest
            ),
        }
    )
    return visible


def _tick_positions(length: int, maximum: int = 10) -> list[int]:
    if length <= maximum:
        return list(range(length))

    step = math.ceil(length / maximum)
    positions = list(range(0, length, step))
    if positions[-1] != length - 1:
        positions.append(length - 1)
    return positions


def _to_yuan(cents: int | str) -> float:
    return int(cents) / 100


def _format_cny(cents: int | str) -> str:
    return _format_cny_from_yuan(_to_yuan(cents))


def _format_cny_from_yuan(value: float) -> str:
    return f"¥{value:,.2f}"
