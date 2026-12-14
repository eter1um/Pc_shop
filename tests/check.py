"""Проверка с новой одноразовой базой. Рабочие данные не затрагиваются."""
import sys
import os
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import runpy

import psycopg2
from openpyxl import load_workbook
folder = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(folder))
import db
from reports import excel


def refused(action, *args):
    try:
        action(*args)
    except (ValueError, psycopg2.IntegrityError, psycopg2.errors.InsufficientPrivilege):
        return
    raise AssertionError("Операция должна быть запрещена: " + action.__name__)


def test():
    db.connect()
    print("PostgreSQL", db.conn.server_version, "  Python", sys.version.split()[0])
    assert db.rows("SELECT current_user")[0][0] == "pc_shop_user"
    refused(db.rows, "CREATE TABLE public.extra (n int)")
    assert not db.login("manager", "ошибка")
    assert db.login("manager", "Manager2026")
    refused(db.records, "users")
    refused(db.receive, 1, 1)
    refused(db.report, 0, date.today(), date.today())
    db.save("clients", None, ["Новый клиент", None, None])
    client = db.records("clients")[-1][0]
    db.save("clients", client, ["Покупатель", None, "mail@example.org"])
    refused(db.delete, "clients", client)
    print("OK  Вход, права менеджера и редактирование клиента")

    assert db.login("admin", "Admin2026")
    refused(db.delete, "users", db.user["id"])
    refused(db.delete, "categories", 1)
    refused(db.save, "categories", None, ["Процессоры"])
    db.delete("clients", client)
    db.save("users", None, ["Тест", "test", 2, "пример"])
    number = db.records("users")[-1][0]
    db.save("users", number, ["Тест 2", "test", 2, ""])
    assert db.login("test", "пример")
    assert db.login("admin", "Admin2026")
    db.delete("users", number)
    print("OK  Смена пользователя, хеш пароля, защита связанных записей")

    values = ["T-01", "Тест", 1, 1, 1, Decimal("10.55"), 0, None]
    db.save("products", None, values)
    product = db.records("products")[-1][0]
    assert db.receive(product, 2) == 2
    refused(db.save, "products", product, values, 0)
    db.delete("products", product)
    print("OK  Добавление, поступление, конфликт остатков и удаление")

    def stock():
        return db.rows("SELECT stock FROM products WHERE product_id IN (1, 4) ORDER BY product_id")

    assert stock() == [(14,), (3,)]
    refused(db.create_order, 1, {})
    refused(db.create_order, 1, {1: (1, 17)})
    refused(db.create_order, 1, {1: (2, 18990), 4: (4, 8790)})
    assert stock() == [(14,), (3,)]
    assert db.rows("SELECT count(*) FROM orders")[0][0] == 14
    cart = {1: (2, 18990), 4: (1, 8790)}
    number = db.create_order(1, cart)
    today = date.today()
    assert db.orders(today, today, 1, 1)[0][3] == 46770
    assert stock() == [(12,), (2,)]
    db.change_status(number, 3)
    refused(db.change_status, number, 3)
    assert stock() == [(14,), (3,)]
    print("OK  Откат при нехватке, заказ на 46 770 руб., отмена и повторная отмена")

    first = today - timedelta(days=30)
    before = db.report(0, first, today)
    number = db.create_order(1, cart)
    db.change_status(number, 2)
    refused(db.change_status, number, 3)
    assert stock() == [(12,), (2,)]
    assert db.report(0, first, today)[-1][-1] == before[-1][-1] + 46770
    assert not db.orders(today, today, 2, 7)
    assert not db.report(0, first, first)
    for kind in range(3):
        data = db.report(kind, first, today)
        path = Path(os.environ["PC_SHOP_HOME"]) / f"{kind}.xlsx"
        excel(path, kind, "Проверка", data)
        book = load_workbook(path)
        sheet = book.active
        for i, record in enumerate(data, 4):
            for j, value in enumerate(record, 1):
                cell = sheet.cell(i, j).value
                if isinstance(value, date):
                    cell = cell.date()
                assert cell == value
        if kind == 0:
            assert sheet.cell(sheet.max_row, 3).value == sum(r[2] for r in data)
        if kind == 1:
            assert len(data) == 10 and data[0][-1] >= data[-1][-1]
        if kind == 2:
            assert len(data) == 3 and all(r[2] < 5 and r[3] for r in data)
        book.close()
    print("OK  Выдача, два фильтра, три отчёта, проверка всех значений XLSX")

    # Два независимых подключения одновременно оформляют последнюю единицу.
    db.receive(10, 1)
    ready = Barrier(2, timeout=15)

    def buy(i):
        worker = runpy.run_path(str(folder / "db.py"))
        worker["connect"]()
        assert worker["login"]("manager", "Manager2026")
        ready.wait()
        try:
            worker["create_order"](i, {10: (1, 3290)})
            return 1
        except ValueError as error:
            assert "в наличии 0" in str(error)
            return 0
        finally:
            worker["close"]()

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(buy, [1, 2])) == 1
    assert db.rows("SELECT stock FROM products WHERE product_id = 10")[0][0] == 0
    assert db.rows("SELECT count(*) FROM order_items WHERE product_id = 10")[0][0] == 1
    print("OK  Два подключения, один товар, одна успешная продажа")
    db.close()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="shop_test_") as folder_name:
        os.environ["PC_SHOP_HOME"] = folder_name
        import demo
        demo.start(test)
