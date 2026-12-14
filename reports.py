from datetime import date
from decimal import Decimal
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from PyQt6.QtCharts import (QBarCategoryAxis, QBarSeries, QBarSet, QChart, QChartView,
                            QHorizontalBarSeries, QValueAxis)
from PyQt6.QtCore import QMargins, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QFileDialog, QHBoxLayout, QMessageBox, QScrollArea, QVBoxLayout, QWidget

import db
from widgets import button, handler, combo, dates, fill, label, money, row, table

titles = ["Продажи за период", "Популярные товары", "Товары с низким остатком"]
columns = [["Дата", "Заказов", "Выручка"], ["Артикул", "Товар", "Продано, шт."],
           ["Артикул", "Товар", "Остаток", "Поставщик"]]


def excel(path, kind, period, data):
    book = Workbook()
    sheet = book.active
    sheet.title = titles[kind]
    sheet.append([titles[kind]])
    sheet.append([period])
    sheet.append(columns[kind])
    for record in data:
        sheet.append(record)
    if kind == 0:
        sheet.append(["Итого", sum(r[1] for r in data), sum(r[2] for r in data)])
    sheet.freeze_panes = "A4"
    sheet.auto_filter.ref = f"A3:{get_column_letter(len(columns[kind]))}{len(data) + 3}"
    for i, column in enumerate(sheet.columns, 1):
        width = 17
        for cell in column:
            if cell.row == 3:
                cell.fill = PatternFill("solid", fgColor="265ACB")
                cell.font = Font(name="Calibri", bold=True, color="FFFFFF")
            if cell.row >= 3:
                width = max(width, len(str(cell.value)) + 4)
            if isinstance(cell.value, date):
                cell.number_format = "DD.MM.YYYY"
            if isinstance(cell.value, Decimal):
                cell.number_format = '#,##0.00 "руб."'
            if isinstance(cell.value, str):
                cell.data_type = "s"
        sheet.column_dimensions[get_column_letter(i)].width = min(width, 70)
    sheet["A1"].font = Font(name="Calibri", size=15, color="173157", bold=True)
    sheet.row_dimensions[1].height = 25
    sheet.row_dimensions[3].height = 21
    book.save(path)


def diagram(kind, data):
    chart = QChart()
    chart.setTitle("Выручка по дням, руб." if kind == 0 else "Продано по артикулам, шт.")
    chart.legend().hide()
    chart.setMargins(QMargins(8, 12, 12, 8))
    chart.setBackgroundRoundness(10)
    chart.setBackgroundBrush(QColor("white"))
    chart.setTitleBrush(QColor("#192d4a"))
    bars = QBarSet("Продажи")
    bars.setColor(QColor("#326ce5"))
    bars.setBorderColor(QColor("#326ce5"))
    series = QBarSeries() if kind == 0 else QHorizontalBarSeries()
    labels = []
    values = []
    for record in data:
        if kind == 0:
            pattern = "%d.%m" if data[0][0].year == data[-1][0].year else "%d.%m.%y"
            labels.append(record[0].strftime(pattern))
        else:
            labels.append(record[0])
        values.append(float(record[2]))
    if kind == 1:
        labels.reverse()
        values.reverse()
    bars.append(values)
    series.append(bars)
    series.setBarWidth(0.65)
    chart.addSeries(series)
    names = QBarCategoryAxis()
    names.append(labels)
    names.setTruncateLabels(False)
    scale = QValueAxis()
    scale.setRange(0, max(values))
    scale.setLabelFormat("%.2f" if kind == 0 and max(values) < 10 else "%.0f")
    if kind == 1:
        scale.setTickCount(min(6, int(max(values)) + 1))
    scale.applyNiceNumbers()
    names.setGridLineVisible(False)
    font = names.labelsFont()
    font.setPixelSize(12)
    names.setLabelsFont(font)
    scale.setLabelsFont(font)
    if kind == 0:
        names.setLabelsAngle(-50)
    chart.addAxis(names, Qt.AlignmentFlag.AlignBottom if kind == 0 else Qt.AlignmentFlag.AlignLeft)
    chart.addAxis(scale, Qt.AlignmentFlag.AlignLeft if kind == 0 else Qt.AlignmentFlag.AlignBottom)
    series.attachAxis(names)
    series.attachAxis(scale)
    view = QChartView(chart)
    # Подложка вокруг графика не должна зависеть от темы рабочего стола.
    view.setObjectName("chart")
    view.setFrameShape(QChartView.Shape.NoFrame)
    view.setBackgroundBrush(QColor("#f3f6fb"))
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
    if kind == 0:
        scroll = QScrollArea()
        scroll.setObjectName("chart")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        view.setMinimumWidth(len(data) * 36 + 90)
        scroll.setWidget(view)
        return scroll
    return view


def reports_page():
    page = QWidget()
    page.kind = combo(enumerate(titles))
    page.start, page.end = dates()
    page.export = button("Экспорт в Excel", save_report, page)
    page.info = label("", "sum")
    page.period = label("", "hint")
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(14)
    bar = row(page.kind, page.start, page.end, button("Сформировать", build_report, page, style="main"), page.export)
    bar.setStretch(0, 1)
    layout.addLayout(bar)
    page.result = QHBoxLayout()
    page.result.setSpacing(14)
    layout.addLayout(page.result, 1)
    layout.addLayout(row(page.info, None, page.period))
    page.kind.currentIndexChanged.connect(handler(clear_report, page))
    page.start.dateChanged.connect(handler(clear_report, page))
    page.end.dateChanged.connect(handler(clear_report, page))
    build_report(page)
    return page


def clear_report(page):
    for item in (page.start, page.end):
        item.setEnabled(page.kind.currentIndex() != 2)
    while page.result.count():
        page.result.takeAt(0).widget().deleteLater()
    page.export.setEnabled(False)
    page.period.clear()
    page.info.setText("Выберите параметры и нажмите 'Сформировать'.")


def build_report(page):
    clear_report(page)
    kind = page.kind.currentIndex()
    first = page.start.date().toPyDate()
    last = page.end.date().toPyDate()
    page.data = db.report(kind, first, last)
    page.grid = table(columns[kind], 2 if kind == 0 else 1)
    fill(page.grid, page.data)
    page.result.addWidget(page.grid, 5)
    page.period.setText(f"{first:%d.%m.%Y} - {last:%d.%m.%Y}" if kind != 2 else "Остатки на текущий момент")
    if not page.data:
        page.info.setText("Низких остатков нет." if kind == 2 else "За этот период выданных заказов нет.")
        return
    if kind == 0:
        count = sum(r[1] for r in page.data)
        sales = sum(r[2] for r in page.data)
        page.info.setText(f"Выдано заказов   {count}      Выручка   {money(sales)}")
    elif kind == 1:
        page.info.setText("До 10 товаров с наибольшим объёмом продаж")
    else:
        page.info.setText(f"Товаров с остатком меньше 5 шт.   {len(page.data)}")
    if kind != 2:
        page.result.addWidget(diagram(kind, page.data), 6)
    page.export.setEnabled(True)


def save_report(page):
    db.check_access(True)
    kind = page.kind.currentIndex()
    path, _ = QFileDialog.getSaveFileName(page, "Сохранить отчёт", titles[kind] + ".xlsx", "Excel (*.xlsx)")
    if path:
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        excel(path, kind, page.period.text(), page.data)
        QMessageBox.information(page, "Экспорт", "Отчёт сохранён в файл\n" + path)
