from decimal import Decimal
import re
from PyQt6.QtWidgets import (QComboBox, QDialog, QFormLayout, QInputDialog, QLineEdit,
                             QTabWidget, QVBoxLayout, QWidget)

import db
from widgets import button, handler, combo, fill, label, row, selected, table, ask

titles = {
    "categories": "Категории", "manufacturers": "Производители", "suppliers": "Поставщики",
    "clients": "Клиенты", "users": "Пользователи", "products": "Товары"
}
names = {
    "name": "Наименование", "inn": "ИНН", "phone": "Телефон", "email": "Электронная почта",
    "full_name": "ФИО", "login": "Логин", "role_id": "Роль", "password_hash": "Пароль",
    "article": "Артикул", "category_id": "Категория", "manufacturer_id": "Производитель",
    "supplier_id": "Поставщик", "price": "Цена", "stock": "Остаток", "description": "Описание"
}


def choices():
    return {
        "category_id": db.rows("SELECT category_id, name FROM categories ORDER BY name"),
        "manufacturer_id": db.rows("SELECT manufacturer_id, name FROM manufacturers ORDER BY name"),
        "supplier_id": db.rows("SELECT supplier_id, name FROM suppliers ORDER BY name"),
        "role_id": db.rows("SELECT role_id, name FROM roles ORDER BY role_id")
    }


def read_field(field, widget):
    if isinstance(widget, QComboBox):
        if not widget.currentData():
            raise ValueError(f"Выберите значение поля '{names[field]}'.")
        return widget.currentData()
    if field == "password_hash":
        return widget.text()
    value = widget.text().strip()
    if not value:
        if field in ("inn", "phone", "email", "description"):
            return None
        raise ValueError(f"Заполните поле '{names[field]}'.")
    if field == "inn" and not re.fullmatch(r"[0-9]{10}([0-9]{2})?", value):
        raise ValueError("ИНН должен состоять из 10 или 12 цифр.")
    if field == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValueError("Проверьте адрес электронной почты.")
    if field == "stock":
        if not re.fullmatch(r"[0-9]{1,9}", value):
            raise ValueError("Укажите целый остаток от 0 до 999 999 999.")
        return int(value)
    if field == "price":
        if not re.fullmatch(r"[0-9]{1,10}([.,][0-9]{1,2})?", value):
            raise ValueError("Укажите цену в рублях. Например, 1299,90.")
        value = Decimal(value.replace(",", "."))
        if value <= 0:
            raise ValueError("Цена должна быть больше нуля.")
    return value


def catalog(kind):
    page = QWidget()
    page.kind = kind
    page.fields = db.tables[kind][1:]
    page.filters = {}
    page.can_edit = db.user["admin"] or kind == "clients"
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(14)
    heads = [names[field] for field in page.fields if field not in ("password_hash", "description")]
    if kind == "clients":
        heads[0] = "Клиент"
    if kind == "products":
        page.search = QLineEdit()
        page.search.setPlaceholderText("Поиск по названию или артикулу")
        page.search.setClearButtonEnabled(True)
        for field in page.fields[2:5]:
            page.filters[field] = combo([], names[field])
        page.stock = combo([(1, "В наличии"), (2, "Нет в наличии"), (3, "Меньше 5")], "Наличие")
        bar = row(page.search, *page.filters.values(), page.stock)
        bar.setStretch(0, 2)
        for i in range(1, 5):
            bar.setStretch(i, 1)
        layout.addLayout(bar)
        page.search.textChanged.connect(handler(filter_records, page))
        for item in [*page.filters.values(), page.stock]:
            item.currentIndexChanged.connect(handler(filter_records, page))

    page.grid = table(heads, int(kind == "products"))
    page.info = label("", "hint")
    layout.addWidget(page.grid)
    actions = []
    if page.can_edit:
        actions += [button("Добавить", edit, page, False, style="main"),
                    button("Изменить", edit, page, True)]
        page.grid.doubleClicked.connect(handler(edit, page, True))
    if db.user["admin"]:
        if kind == "products":
            actions.append(button("Поступление", receive, page))
        actions.append(button("Удалить", remove, page, style="delete"))
    layout.addLayout(row(*actions, None, page.info))
    reload_records(page)
    return page


def reload_records(page):
    page.data = db.records(page.kind)
    page.options = choices()
    for field, item in page.filters.items():
        current = item.currentData()
        item.blockSignals(True)
        while item.count() > 1:
            item.removeItem(1)
        for number, name in page.options[field]:
            item.addItem(name, number)
        item.setCurrentIndex(max(0, item.findData(current)))
        item.blockSignals(False)
    filter_records(page)


def filter_records(page):
    page.shown = []
    result = []
    for record in page.data:
        values = dict(zip(page.fields, record[1:]))
        if page.kind == "products":
            text = page.search.text().strip().casefold()
            if text not in (values["article"] + " " + values["name"]).casefold():
                continue
            match = True
            for field, item in page.filters.items():
                if item.currentData() and item.currentData() != values[field]:
                    match = False
            stock = values["stock"]
            mode = page.stock.currentData()
            if not match or (mode == 1 and not stock) or (mode == 2 and stock) or (mode == 3 and stock >= 5):
                continue
            values.pop("description")
        for field in values:
            if field in page.options:
                values[field] = dict(page.options[field]).get(values[field], "-")
        page.shown.append(record)
        result.append(list(values.values()))
    fill(page.grid, result)
    page.info.setText(f"Записей в таблице  |  {len(result)}" if result else "Записей нет")


def edit(page, change):
    old = page.shown[selected(page.grid)] if change else [None]
    dialog = QDialog(page)
    dialog.setMinimumWidth(530)
    dialog.setWindowTitle(titles[page.kind])
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(24, 22, 24, 24)
    layout.setSpacing(18)
    layout.addWidget(label("Изменить запись" if change else "Новая запись", "title"))
    form = QFormLayout()
    form.setSpacing(12)
    inputs = {}
    for i, field in enumerate(page.fields, 1):
        value = old[i] if i < len(old) else None
        if field in page.options:
            item = combo(page.options[field], "Выберите из списка")
            if value:
                item.setCurrentIndex(item.findData(value))
        else:
            item = QLineEdit("" if value is None else str(value))
            if field == "password_hash":
                item.setEchoMode(QLineEdit.EchoMode.Password)
                if change:
                    item.setPlaceholderText("Оставьте пустым, чтобы не менять")
            if field in ("inn", "phone", "email", "description"):
                item.setPlaceholderText("Необязательно")
        inputs[field] = item
        title = "ФИО или организация" if page.kind == "clients" and field == "name" else names[field]
        form.addRow(title, item)
    layout.addLayout(form)

    def save():
        values = []
        for field, item in inputs.items():
            values.append(read_field(field, item))
        stock = old[7] if change and page.kind == "products" else None
        db.save(page.kind, old[0], values, stock)
        dialog.accept()

    layout.addLayout(row(None, button("Отмена", dialog.reject), button("Сохранить", save, style="main")))
    dialog.exec()
    reload_records(page)


def remove(page):
    record = page.shown[selected(page.grid)]
    if ask(page, f"Удалить запись '{record[1]}'?"):
        db.delete(page.kind, record[0])
        reload_records(page)


def receive(page):
    record = page.shown[selected(page.grid)]
    count, ok = QInputDialog.getInt(page, "Поступление", f"{record[2]}\nСколько единиц поступило?", 1, 1)
    if ok:
        db.receive(record[0], count)
        reload_records(page)


def references():
    tabs = QTabWidget()
    for kind in titles:
        if kind == "products" or (kind == "users" and not db.user["admin"]):
            continue
        tabs.addTab(catalog(kind), titles[kind])
    def update_tab():
        reload_records(tabs.currentWidget())

    tabs.currentChanged.connect(handler(update_tab))
    return tabs
