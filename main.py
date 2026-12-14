from pathlib import Path
import sys
import psycopg2
from PyQt6.QtCore import QDir, QLibraryInfo, QLocale, QSize, QTranslator
from PyQt6.QtGui import QFont, QShortcut
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLineEdit, QMainWindow, QMessageBox, QWidget

import db
from catalog import catalog, references, reload_records
from orders import dashboard, orders_page, refresh
from reports import reports_page, build_report
from widgets import button, handler, icon, label, panel, row


def create_window():
    window = QMainWindow()
    window.setWindowTitle("Комплектующие для ПК  |  Учёт продаж")
    window.setWindowIcon(icon("Товары"))
    login_page(window)
    return window


def center(window):
    area = window.screen().availableGeometry()
    # Оставляем место для рамки окна и заголовка.
    window.resize(min(window.width(), area.width() - 20), min(window.height(), area.height() - 48))
    frame = window.frameGeometry()
    frame.moveCenter(area.center())
    window.move(frame.topLeft())


def login_page(window):
    db.user.clear()
    page, layout = panel("background")
    card, form = panel("card")
    card.setFixedWidth(408)
    form.setContentsMargins(34, 30, 34, 32)
    form.setSpacing(9)
    # Поля сохраняем в окне, чтобы при входе прочитать из них текст.
    window.name = QLineEdit()
    window.password = QLineEdit()
    window.password.setEchoMode(QLineEdit.EchoMode.Password)
    window.name.setPlaceholderText("Введите логин")
    window.password.setPlaceholderText("Введите пароль")
    window.error = label("", "error")
    window.error.setWordWrap(True)
    window.error.setMinimumHeight(22)
    enter_button = button("Войти", enter, window, style="main")
    window.name.returnPressed.connect(window.password.setFocus)
    window.password.returnPressed.connect(enter_button.click)
    form.addWidget(label("КОМПЛЕКТУЮЩИЕ ДЛЯ ПК", "brand"))
    form.addWidget(label("Вход в систему", "title"))
    form.addSpacing(10)
    form.addWidget(label("Логин"))
    form.addWidget(window.name)
    form.addWidget(label("Пароль"))
    form.addWidget(window.password)
    form.addWidget(window.error)
    form.addWidget(enter_button)
    form.addWidget(button("Выход", window.close))
    layout.addStretch()
    layout.addLayout(row(None, card, None))
    layout.addStretch()
    window.setCentralWidget(page)
    window.setMinimumSize(480, 514)
    window.resize(790, 558)
    center(window)
    window.name.setFocus()


def enter(window):
    if not db.login(window.name.text(), window.password.text()):
        window.password.clear()
        window.password.setFocus()
        window.error.setText("Неверный логин или пароль.")
        return
    window.password.clear()
    page = QWidget()
    layout = QHBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)
    side, menu = panel("side")
    side.setFixedWidth(222)
    menu.setContentsMargins(14, 24, 14, 18)
    menu.setSpacing(6)
    menu.addWidget(label("  Комплектующие", "logo"))
    menu.addWidget(label("   УЧЁТ ПРОДАЖ", "small"))
    menu.addSpacing(20)
    profile, info = panel("profile")
    info.setContentsMargins(13, 14, 9, 14)
    info.setSpacing(5)
    name = label(db.user["name"], "person")
    name.setWordWrap(True)
    info.addWidget(name)
    info.addWidget(label(db.user["role"], "role"))
    menu.addWidget(profile)
    menu.addSpacing(14)
    window.pages = ["Главная", "Товары", "Справочники", "Заказы"]
    if db.user["admin"]:
        window.pages.append("Отчёты")
    window.buttons = {}
    for title in window.pages:
        item = button("  " + title, open_page, window, title, style="nav")
        item.setCheckable(True)
        item.setIcon(icon(title))
        item.setIconSize(QSize(20, 20))
        window.buttons[title] = item
        menu.addWidget(item)
    menu.addStretch()
    exit_button = button("  Выход", login_page, window, style="nav")
    exit_button.setIcon(icon("Выход"))
    exit_button.setIconSize(QSize(20, 20))
    menu.addWidget(exit_button)
    layout.addWidget(side)
    right, window.body = panel("background")
    window.body.setContentsMargins(26, 22, 26, 22)
    window.body.setSpacing(18)
    window.title = label("", "title")
    window.title.setToolTip("Обновить данные с сервера - F5")
    window.body.addWidget(window.title)
    layout.addWidget(right, 1)
    window.setCentralWidget(page)
    window.setMinimumSize(1140, 642)
    window.resize(1280, 704)
    center(window)
    open_page(window, "Главная")


def open_page(window, title):
    db.check_access(title == "Отчёты")
    if title == "Главная":
        page = dashboard()
    elif title == "Товары":
        page = catalog("products")
    elif title == "Справочники":
        page = references()
    elif title == "Заказы":
        page = orders_page()
    elif title == "Отчёты":
        page = reports_page()
    else:
        raise ValueError("Раздел не найден.")
    if window.body.count() == 2:
        window.body.takeAt(1).widget().deleteLater()
    window.body.addWidget(page, 1)
    window.title.setText(title)
    shortcut = QShortcut("F5", page)
    shortcut.activated.connect(handler(refresh_page, window, page))
    for name in window.buttons:
        window.buttons[name].setChecked(name == title)


# F5 нужен, если данные изменил другой сотрудник.
def refresh_page(window, page):
    title = window.title.text()
    db.check_access(title == "Отчёты")
    if title == "Товары":
        reload_records(page)
    elif title == "Справочники":
        reload_records(page.currentWidget())
    elif title == "Заказы":
        refresh(page)
    elif title == "Отчёты":
        build_report(page)
    else:
        open_page(window, "Главная")


def run():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    QDir.addSearchPath("shop", str(Path(__file__).resolve().parent))
    app.setFont(QFont("Segoe UI" if sys.platform == "win32" else "DejaVu Sans"))
    app.setStyleSheet(Path(__file__).with_name("style.qss").read_text(encoding="utf-8"))
    QLocale.setDefault(QLocale("ru_RU"))
    translator = QTranslator()
    translator.load("qtbase_ru", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    app.installTranslator(translator)
    try:
        db.connect()
    except psycopg2.Error as error:
        print(error)
        QMessageBox.critical(None, "Нет подключения", "Запустите PostgreSQL через Запуск.bat или Запуск.sh и проверьте параметры базы.")
        return
    window = create_window()
    window.show()
    app.exec()
    db.close()


if __name__ == "__main__":
    run()
