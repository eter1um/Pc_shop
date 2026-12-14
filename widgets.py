from datetime import date, datetime
from decimal import Decimal
import psycopg2
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDateEdit, QHeaderView, QHBoxLayout,
                             QLabel, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
                             QVBoxLayout, QWidget)


def money(value):
    digits = 0 if value == int(value) else 2
    return f"{value:,.{digits}f}".replace(",", " ").replace(".", ",") + " руб."


def call(action, *args):
    try:
        return action(*args)
    except (ValueError, OSError) as error:
        text = str(error)
    except psycopg2.errors.UniqueViolation:
        text = "Такая запись уже есть. Проверьте артикул, название, ИНН или логин."
    except psycopg2.errors.ForeignKeyViolation:
        text = "Запись связана с другими данными. Проверьте справочники и заказы."
    except psycopg2.DataError:
        text = "Значение слишком велико. Проверьте сумму, количество и длину полей."
    except psycopg2.IntegrityError:
        text = "Проверьте обязательные поля, цену и количество."
    except psycopg2.Error as error:
        print(error)
        text = "Не удалось выполнить запрос. Проверьте подключение к базе данных."
    QMessageBox.warning(None, "Проверьте данные", text)


def ask(parent, text):
    box = QMessageBox(parent)
    box.setWindowTitle("Подтверждение")
    box.setText(text)
    yes = box.addButton("Да", QMessageBox.ButtonRole.YesRole)
    no = box.addButton("Нет", QMessageBox.ButtonRole.NoRole)
    box.setDefaultButton(no)
    box.exec()
    return box.clickedButton() == yes


def label(text, style=""):
    item = QLabel(text)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setObjectName(style)
    return item


# Кнопка или список вызовет эту функцию позже, когда пользователь нажмёт на него.
def handler(action, *args):
    def run():
        call(action, *args)
    return run


def button(text, action, *args, style=""):
    item = QPushButton(text)
    item.setObjectName(style)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    item.setAutoDefault(False)
    item.clicked.connect(handler(action, *args))
    return item


def row(*items):
    layout = QHBoxLayout()
    layout.setSpacing(10)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


def panel(name=""):
    widget = QWidget()
    widget.setObjectName(name)
    widget.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(14)
    return widget, layout


def combo(data, title=""):
    item = QComboBox()
    if title:
        item.addItem(title, None)
    for number, name in data:
        item.addItem(name, number)
    item.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    item.setMinimumContentsLength(8)
    return item


def dates():
    today = QDate.currentDate()
    start = QDateEdit(today.addDays(-29))
    end = QDateEdit(today)
    for item in (start, end):
        item.setDisplayFormat("dd.MM.yyyy")
        item.setCalendarPopup(True)
        item.setFixedWidth(134)
    return start, end


def table(headings, wide=1):
    item = QTableWidget(0, len(headings))
    item.setHorizontalHeaderLabels(headings)
    item.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    item.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    item.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    item.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    item.verticalHeader().hide()
    item.verticalHeader().setDefaultSectionSize(41)
    header = item.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(wide, QHeaderView.ResizeMode.Stretch)
    header.setMinimumSectionSize(56)
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    header.setHighlightSections(False)
    item.setShowGrid(False)
    item.setWordWrap(False)
    return item


def fill(item, rows):
    colors = {"Оформлен": "#215ed2", "Выдан": "#087353", "Отменён": "#b5353d"}
    item.clearContents()
    item.setRowCount(len(rows))
    item.clearSelection()
    item.setCurrentCell(-1, -1)
    for i, record in enumerate(rows):
        for j, value in enumerate(record):
            text = str(value) if value is not None else "-"
            if isinstance(value, Decimal):
                text = money(value)
            if isinstance(value, date):
                pattern = "%d.%m.%Y %H:%M" if isinstance(value, datetime) else "%d.%m.%Y"
                text = value.strftime(pattern)
            cell = QTableWidgetItem(text)
            cell.setToolTip(text)
            title = item.horizontalHeaderItem(j).text()
            if title == "Статус":
                cell.setForeground(QColor(colors.get(text, "#21324c")))
            if title == "Остаток" and value < 5:
                cell.setForeground(QColor("#bb4b11"))
            if isinstance(value, (int, Decimal)):
                cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                item.horizontalHeaderItem(j).setTextAlignment(cell.textAlignment())
            item.setItem(i, j, cell)


def selected(item):
    if not item.selectedItems():
        raise ValueError("Сначала выберите строку в таблице.")
    return item.currentRow()


icons = {
    "Главная": "M3 11L12 3 21 11V21H15V14H9V21H3Z",
    "Товары": "M3 7L12 2 21 7 12 12 3 7V17L12 22 21 17V7 M12 12V22 M7 5L16 10",
    "Справочники": "M5 3H20V21H5Q2 19 5 17H20 M4 4V18 M9 8H15 M9 12H13",
    "Заказы": "M4 3H20V21L16 19 12 21 8 19 4 21Z M8 8H16 M8 12H14",
    "Отчёты": "M3 3V21H22 M8 16V10 M13 16V5 M18 16V8",
    "Выход": "M10 4H4V20H10 M9 12H21 M16 7L21 12 16 17"
}


def icon(title):
    svg = f'''<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
        <path d="{icons[title]}" fill="none" stroke="#f1f5ff" stroke-width="1.7"
        stroke-linecap="round" stroke-linejoin="round"/></svg>'''
    pic = QPixmap(48, 48)
    pic.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pic)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    return QIcon(pic)
