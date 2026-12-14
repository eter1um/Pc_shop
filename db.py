import hashlib
import os
from pathlib import Path
import secrets
from decimal import Decimal
import psycopg2

# Порядок полей в форме совпадает с порядком полей в запросе.
tables = {
    "categories": ("category_id", "name"),
    "manufacturers": ("manufacturer_id", "name"),
    "suppliers": ("supplier_id", "name", "inn", "phone", "email"),
    "clients": ("client_id", "name", "phone", "email"),
    "users": ("user_id", "full_name", "login", "role_id", "password_hash"),
    "products": ("product_id", "article", "name", "category_id", "manufacturer_id",
                 "supplier_id", "price", "stock", "description")
}

conn = None
user = {}


def connect():
    global conn
    if os.getenv("PGDATABASE"):
        # Для подключения к серверу колледжа или для тестов.
        conn = psycopg2.connect("", connect_timeout=5)
    else:
        home = Path(os.getenv("PC_SHOP_HOME", Path.home() / "PCShopData"))
        conn = psycopg2.connect(host="127.0.0.1", port=os.getenv("PC_SHOP_PORT", "5433"),
                                dbname="pc_shop", user="pc_shop_user",
                                passfile=str(home / "app.pgpass"), connect_timeout=5)
    conn.set_client_encoding("UTF8")


def close():
    user.clear()
    conn.close()


def rows(query, params=()):
    with conn, conn.cursor() as cur:
        cur.execute(query, params)
        if cur.description:
            return cur.fetchall()


def password_hash(password, salt=None):
    if not salt:
        salt = secrets.token_hex(16)
    value = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600000)
    return salt + "$" + value.hex()


def login(name, password):
    user.clear()
    result = rows("""SELECT user_id, full_name, password_hash, role_id, roles.name
                     FROM users JOIN roles USING (role_id) WHERE login = %s""", (name.strip(),))
    if result:
        number, full_name, saved, role, title = result[0]
        salt = saved.split("$")[0]
        if secrets.compare_digest(password_hash(password, salt), saved):
            user.update(id=number, name=full_name, admin=role == 1, role=title)
            return True
    return False


def check_access(admin=False):
    if not user:
        raise ValueError("Сначала войдите в систему.")
    result = rows("SELECT role_id FROM users WHERE user_id = %s", (user["id"],))
    if not result or (result[0][0] == 1) != user["admin"]:
        raise ValueError("Права изменились. Выйдите и войдите заново.")
    if admin and not user["admin"]:
        raise ValueError("Это действие доступно только администратору.")


def records(table):
    check_access(table == "users")
    fields = tables[table]
    if table == "users":
        fields = fields[:-1]  # Не передаём хеш в окно программы.
    return rows(f"SELECT {', '.join(fields)} FROM {table} ORDER BY {fields[0]}")


def save(table, number, values, old_stock=None):
    check_access(table != "clients")
    key, *fields = tables[table]
    values = list(values)
    if table == "users":
        if user["id"] == number and values[2] != 1:
            raise ValueError("Нельзя снять с себя права администратора.")
        if values[-1].strip():
            values[-1] = password_hash(values[-1])
        elif number:
            fields.pop()
            values.pop()
        else:
            raise ValueError("Введите пароль нового пользователя.")
    if not number:
        places = ", ".join(["%s"] * len(fields))
        rows(f"INSERT INTO {table} ({', '.join(fields)}) VALUES ({places})", values)
    else:
        changes = ", ".join(field + " = %s" for field in fields)
        where = key + " = %s"
        values.append(number)
        if table == "products":
            where += " AND stock = %s"
            values.append(old_stock)
        result = rows(f"UPDATE {table} SET {changes} WHERE {where} RETURNING {key}", values)
        if not result:
            raise ValueError("Запись удалена или остаток изменился. Откройте карточку заново.")


def delete(table, number):
    check_access(True)
    key = tables[table][0]
    if table == "users" and number == user["id"]:
        raise ValueError("Нельзя удалить свою учётную запись.")
    rows(f"DELETE FROM {table} WHERE {key} = %s", (number,))


def receive(number, count):
    check_access(True)
    if count <= 0:
        raise ValueError("Количество должно быть больше нуля.")
    result = rows("""UPDATE products SET stock = stock + %s
                     WHERE product_id = %s RETURNING stock""",
                  (count, number))
    if not result:
        raise ValueError("Карточка товара удалена.")
    return result[0][0]


def create_order(client, cart):
    check_access()
    if not client or not cart:
        raise ValueError("Выберите клиента и добавьте хотя бы один товар.")
    total = Decimal("0")
    with conn, conn.cursor() as cur:
        # В разных окнах блокируем товары в одинаковом порядке.
        for product in sorted(cart):
            count, price = cart[product]
            if type(count) != int or count < 1:
                raise ValueError("Количество должно быть целым и больше нуля.")
            cur.execute("""SELECT name, stock, price FROM products
                           WHERE product_id = %s FOR UPDATE""",
                        (product,))
            row = cur.fetchone()
            if not row:
                raise ValueError("Товар удалён из каталога. Обновите список.")
            if count > row[1]:
                raise ValueError(
                    f"{row[0]} - в наличии {row[1]} шт. Запрошено {count}.")
            if price != row[2]:
                raise ValueError(
                    f"Цена на {row[0]} изменилась. Добавьте товар заново.")
            total += price * count
            cur.execute("""UPDATE products SET stock = stock - %s
                           WHERE product_id = %s""",
                        (count, product))

        cur.execute("""INSERT INTO orders (client_id, user_id, total)
                       VALUES (%s, %s, %s) RETURNING order_id""",
                    (client, user["id"], total))
        number = cur.fetchone()[0]
        for product in cart:
            count, price = cart[product]
            cur.execute("INSERT INTO order_items VALUES (%s, %s, %s, %s)",
                        (number, product, count, price))
    return number


def change_status(number, status):
    check_access()
    if status not in (2, 3):
        raise ValueError("Выберите выдачу или отмену заказа.")
    with conn, conn.cursor() as cur:
        cur.execute("""UPDATE orders SET status_id = %s
                       WHERE order_id = %s AND status_id = 1
                       RETURNING order_id""", (status, number))
        if not cur.fetchone():
            raise ValueError("Заказ уже выдан или отменён. Обновите список.")
        if status == 3:
            cur.execute("""SELECT product_id, quantity FROM order_items
                           WHERE order_id = %s ORDER BY product_id""",
                        (number,))
            for product, count in cur.fetchall():
                cur.execute("""UPDATE products SET stock = stock + %s
                               WHERE product_id = %s""",
                            (count, product))


def orders(start, end, status=None, client=None):
    check_access()
    query = """SELECT o.order_id, o.order_date, c.name, o.total, s.name
               FROM orders o JOIN clients c USING (client_id)
               JOIN order_statuses s USING (status_id)
               WHERE o.order_date >= %s AND o.order_date < %s::date + 1"""
    params = [start, end]
    if status:
        query += " AND o.status_id = %s"
        params.append(status)
    if client:
        query += " AND o.client_id = %s"
        params.append(client)
    return rows(query + " ORDER BY o.order_date DESC, o.order_id DESC", params)


def report(kind, start, end):
    check_access(True)
    if kind == 2:
        return rows("""SELECT p.article, p.name, p.stock, s.name
                       FROM products p JOIN suppliers s USING (supplier_id)
                       WHERE p.stock < 5 ORDER BY p.stock, p.article""")
    if start > end:
        raise ValueError("Дата начала позже даты окончания.")
    period = """ WHERE status_id = 2
                 AND order_date >= %s AND order_date < %s::date + 1 """
    if kind == 0:
        return rows("""SELECT order_date::date, count(*), sum(total)
                       FROM orders""" + period + "GROUP BY 1 ORDER BY 1",
                    (start, end))
    return rows("""SELECT p.article, p.name, sum(i.quantity)
                   FROM orders JOIN order_items i USING (order_id)
                   JOIN products p USING (product_id)""" + period +
                "GROUP BY p.product_id ORDER BY 3 DESC, p.article LIMIT 10",
                (start, end))
