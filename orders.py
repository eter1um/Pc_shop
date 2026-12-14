from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import (QDialog, QHBoxLayout, QSpinBox,
                             QVBoxLayout, QWidget)

import db
from widgets import ask, button, handler, combo, dates, fill, label, money, panel, row, selected, table

columns = ["Номер", "Дата", "Клиент", "Сумма", "Статус"]
items = ["Товар", "Цена", "Кол-во", "Сумма"]
tip = "Состав заказа - двойной щелчок или Enter"


def clients():
    return db.rows("SELECT client_id, name FROM clients ORDER BY name")


def details(parent, grid):
    number = int(grid.item(selected(grid), 0).text())
    result = db.rows("""SELECT p.name, i.sale_price, i.quantity, i.sale_price * i.quantity
                        FROM order_items i JOIN products p USING (product_id)
                        WHERE i.order_id = %s ORDER BY p.name""", (number,))
    info = db.rows("""SELECT c.name, u.full_name, o.total, s.name FROM orders o
                      JOIN clients c USING (client_id) JOIN users u USING (user_id)
                      JOIN order_statuses s USING (status_id) WHERE order_id = %s""", (number,))[0]
    dialog = QDialog(parent)
    dialog.setWindowTitle("Состав заказа")
    dialog.resize(705, 440)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(22, 22, 22, 22)
    layout.addWidget(label(f"Заказ {number}  |  {info[3]}", "title"))
    layout.addWidget(label(f"Клиент - {info[0]}\nОформил - {info[1]}", "hint"))
    lines = table(items, 0)
    fill(lines, result)
    layout.addWidget(lines)
    layout.addLayout(row(label("Итого   " + money(info[2]), "sub"), None, button("Закрыть", dialog.accept)))
    dialog.exec()


def dashboard():
    page, layout = panel()
    data = db.rows("""SELECT count(*) FILTER (WHERE order_date::date = current_date),
                      coalesce(sum(total) FILTER (WHERE status_id = 2 AND
                      date_trunc('month', order_date) = date_trunc('month', localtimestamp)), 0),
                      (SELECT count(*) FROM products), (SELECT count(*) FROM products WHERE stock < 5)
                      FROM orders""")[0]
    titles = ["Заказов сегодня", "Выручка за месяц", "Товаров в каталоге", "Остаток меньше 5"]
    cards = QHBoxLayout()
    cards.setSpacing(12)
    for i, value in enumerate(data):
        box, content = panel("card")
        content.setContentsMargins(18, 15, 18, 16)
        content.setSpacing(6)
        content.addWidget(label(titles[i], "hint"))
        content.addWidget(label(money(value) if i == 1 else str(value), "metric" if i != 3 else "warn"))
        cards.addWidget(box, 5 if i == 1 else 4)
    layout.addLayout(cards)
    grid = table(columns, 2)
    result = db.rows("""SELECT order_id, order_date, c.name, total, s.name
                        FROM orders JOIN clients c USING (client_id)
                        JOIN order_statuses s USING (status_id)
                        ORDER BY order_date DESC, order_id DESC LIMIT 10""")
    fill(grid, result)
    grid.activated.connect(handler(details, page, grid))
    layout.addSpacing(6)
    layout.addLayout(row(label("Последние заказы", "sub"), None, label(tip, "hint")))
    layout.addWidget(grid)
    return page


def order_form(parent):
    dialog = QDialog(parent)
    dialog.setWindowTitle("Новый заказ")
    dialog.resize(790, 558)
    # Для каждого товара запоминаем количество и цену до оформления.
    dialog.cart = {}
    dialog.names = {}
    dialog.client = combo(clients(), "Выберите клиента")
    dialog.product = combo([], "Выберите товар")
    dialog.count = QSpinBox()
    dialog.count.setRange(1, 999999)
    dialog.count.setFixedWidth(110)
    load_products(dialog)
    dialog.grid = table(items, 0)
    dialog.total = label("Итого   0 руб.", "sub")
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(26, 22, 26, 24)
    layout.setSpacing(10)
    layout.addWidget(label("Оформление заказа", "title"))
    layout.addWidget(label("Клиент"))
    layout.addWidget(dialog.client)
    layout.addWidget(label("Товар и количество"))
    bar = row(dialog.product, dialog.count, button("Добавить", add_item, dialog))
    bar.setStretch(0, 1)
    layout.addLayout(bar)
    layout.addWidget(dialog.grid)
    layout.addLayout(row(button("Убрать позицию", remove_item, dialog, style="delete"), None, dialog.total))
    layout.addSpacing(4)
    layout.addLayout(row(None, button("Отмена", dialog.reject), button("Оформить", save_order, dialog, style="main")))
    return dialog


def load_products(dialog):
    dialog.product.clear()
    dialog.product.addItem("Выберите товар", None)
    dialog.products = {}
    for number, article, name, price, stock in db.rows(
            "SELECT product_id, article, name, price, stock FROM products ORDER BY article"):
        dialog.products[number] = (name, price, stock)
        dialog.product.addItem(f"{article}  |  {name}  |  {money(price)}  |  {stock} шт.", number)


def add_item(dialog):
    product = dialog.product.currentData()
    if not product:
        raise ValueError("Выберите товар.")
    name, price, stock = dialog.products[product]
    count = dialog.count.value()
    if product in dialog.cart:
        if price != dialog.cart[product][1]:
            raise ValueError("Уберите позицию со старой ценой и добавьте заново.")
        count += dialog.cart[product][0]
    if count > stock:
        raise ValueError(f"{name} - в наличии {stock} шт. В заказе получится {count}.")
    dialog.cart[product] = (count, price)
    dialog.names[product] = name
    dialog.count.setValue(1)
    show_items(dialog)


def remove_item(dialog):
    product = list(dialog.cart)[selected(dialog.grid)]
    del dialog.cart[product]
    show_items(dialog)


def show_items(dialog):
    result = []
    total = 0
    for product in dialog.cart:
        count, price = dialog.cart[product]
        cost = count * price
        total += cost
        result.append((dialog.names[product], price, count, cost))
    fill(dialog.grid, result)
    dialog.total.setText("Итого   " + money(total))


def save_order(dialog):
    try:
        dialog.number = db.create_order(dialog.client.currentData(), dialog.cart)
    except ValueError:
        load_products(dialog)
        raise
    dialog.accept()


def orders_page():
    page = QWidget()
    page.start, page.end = dates()
    page.status = combo(db.rows("SELECT * FROM order_statuses ORDER BY status_id"), "Все статусы")
    page.client = combo(clients(), "Все клиенты")
    page.grid = table(columns, 2)
    page.total = label("", "sum")
    page.info = label("", "hint")
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(14)
    filters = row(label("С"), page.start, label("по"), page.end, page.status, page.client)
    filters.setStretch(4, 1)
    filters.setStretch(5, 2)
    layout.addLayout(filters)
    layout.addLayout(row(page.info, None, page.total))
    layout.addWidget(page.grid)
    layout.addLayout(row(button("Новый заказ", new_order, page, style="main"),
                         button("Изменить статус", change_status, page), None, label(tip, "hint")))
    page.grid.activated.connect(handler(details, page, page.grid))
    for item in (page.start, page.end):
        item.dateChanged.connect(handler(reload_orders, page))
    for item in (page.status, page.client):
        item.currentIndexChanged.connect(handler(reload_orders, page))
    reload_orders(page)
    return page


def refresh(page):
    client = page.client.currentData()
    page.client.blockSignals(True)
    page.client.clear()
    page.client.addItem("Все клиенты", None)
    for number, name in clients():
        page.client.addItem(name, number)
    page.client.setCurrentIndex(max(0, page.client.findData(client)))
    page.client.blockSignals(False)
    reload_orders(page)


def reload_orders(page):
    first = page.start.date().toPyDate()
    last = page.end.date().toPyDate()
    if first > last:
        fill(page.grid, [])
        page.info.setText("Дата начала позже даты окончания")
        page.total.clear()
        return
    data = db.orders(first, last, page.status.currentData(), page.client.currentData())
    fill(page.grid, data)
    sales = 0
    for record in data:
        if record[4] == "Выдан":
            sales += record[3]
    page.info.setText(f"Заказов в выборке  |  {len(data)}")
    page.total.setText("Продажи по выданным заказам    " + money(sales))


def new_order(page):
    dialog = order_form(page)
    if dialog.exec():
        for item in (page.client, page.status):
            item.setCurrentIndex(0)
        today = QDate.currentDate()
        page.end.setDate(today)
        if page.start.date() > today:
            page.start.setDate(today)
        reload_orders(page)
        # Другой менеджер мог успеть оформить следующий заказ.
        for i in range(page.grid.rowCount()):
            if page.grid.item(i, 0).text() == str(dialog.number):
                page.grid.selectRow(i)
                break
        page.info.setText(f"Оформлен заказ {dialog.number}")


def change_status(page):
    index = selected(page.grid)
    number = int(page.grid.item(index, 0).text())
    if page.grid.item(index, 4).text() != "Оформлен":
        raise ValueError("Менять статус можно только у оформленного заказа.")
    dialog = QDialog(page)
    dialog.setWindowTitle("Изменение статуса")
    dialog.setMinimumWidth(395)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(22, 22, 22, 22)
    layout.setSpacing(16)
    layout.addWidget(label(f"Заказ {number}", "title"))
    choice = combo(db.rows("SELECT * FROM order_statuses WHERE status_id <> 1 ORDER BY status_id"))
    layout.addWidget(choice)
    layout.addWidget(label("При отмене товар вернётся на склад.", "hint"))
    layout.addLayout(row(None, button("Назад", dialog.reject), button("Сохранить", dialog.accept, style="main")))
    if dialog.exec():
        if choice.currentData() == 3 and not ask(page, f"Отменить заказ {number} и вернуть товар?"):
            return
        try:
            db.change_status(number, choice.currentData())
        finally:
            reload_orders(page)
