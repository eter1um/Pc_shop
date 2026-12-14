"""Запуск локального PostgreSQL. В обычной работе с данными участвует db.py."""
import os
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

import psycopg2

folder = Path(__file__).resolve().parent
home = Path(os.getenv("PC_SHOP_HOME", Path.home() / "PCShopData"))
data = home / "database"


def find_postgres():
    if os.getenv("PG_BIN"):
        return Path(os.environ["PG_BIN"])
    if (data / "PG_VERSION").exists():
        versions = [(data / "PG_VERSION").read_text().strip()]
    else:
        versions = ["19", "18", "17", "16"]
    if os.name == "nt":
        root = Path(os.getenv("ProgramFiles", "C:/Program Files")) / "PostgreSQL"
    else:
        root = Path("/usr/lib/postgresql")
    for version in versions:
        path = root / version / "bin"
        if shutil.which("initdb", path=str(path)):
            return path
    if shutil.which("initdb"):
        return Path(shutil.which("initdb")).parent
    raise RuntimeError("Установите PostgreSQL 16 или новее. Путь к папке bin можно задать в PG_BIN.")


def running():
    return subprocess.run([str(find_postgres() / "pg_ctl"), "-D", str(data), "status"],
                          stdout=subprocess.DEVNULL).returncode == 0


def stop():
    if (data / "PG_VERSION").exists() and running():
        subprocess.run([str(find_postgres() / "pg_ctl"), "-D", str(data),
                        "-m", "fast", "-w", "stop"], check=True)


def prepare(port):
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = find_postgres()
    ctl = str(path / "pg_ctl")
    keys = home / "keys.txt"
    if not (data / "PG_VERSION").exists():
        if not keys.exists():
            with keys.open("x", encoding="ascii") as f:
                f.write(secrets.token_hex(24) + "\n" + secrets.token_hex(24))
            keys.chmod(0o600)
        subprocess.run([str(path / "initdb"), "-D", str(data), "-U", "shop_owner",
                        "-A", "scram-sha-256", "--pwfile=" + str(keys),
                        "--encoding=UTF8", "--locale=C"], check=True)

    owner, password = keys.read_text(encoding="ascii").splitlines()
    if not running():
        options = f"-h 127.0.0.1 -p {port}"
        if os.name != "nt":
            options += " -c unix_socket_directories=''"
        subprocess.run([ctl, "-D", str(data), "-l", str(home / "postgres.log"),
                        "-o", options, "-w", "start"], check=True)
    actual = int((data / "postmaster.pid").read_bytes().splitlines()[3])
    if actual != port:
        raise RuntimeError(f"Сервер уже работает на порту {actual}. Проверьте PC_SHOP_PORT.")

    server = dict(host="127.0.0.1", port=port, user="shop_owner", password=owner, connect_timeout=5)
    conn = psycopg2.connect(dbname="postgres", **server)
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = 'pc_shop'")
            if not cur.fetchone():
                # В первой версии таблицы лежали в postgres. Копируем их один раз.
                cur.execute("SELECT to_regclass('public.products')")
                if cur.fetchone()[0]:
                    cur.execute("CREATE DATABASE pc_shop TEMPLATE postgres")
                else:
                    cur.execute("CREATE DATABASE pc_shop")
    finally:
        conn.close()

    view_file = home / "DBeaver.txt"
    conn = psycopg2.connect(dbname="pc_shop", **server)
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'pc_shop_user'")
            if not cur.fetchone():
                cur.execute("CREATE ROLE pc_shop_user LOGIN PASSWORD %s", (password,))
            cur.execute("SELECT to_regclass('public.products')")
            if not cur.fetchone()[0]:
                cur.execute((folder / "init.sql").read_text(encoding="utf-8"))
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'pc_shop_view'")
            if not cur.fetchone():
                viewer = secrets.token_hex(12)
                cur.execute("CREATE ROLE pc_shop_view LOGIN PASSWORD %s", (viewer,))
                cur.execute("""GRANT USAGE ON SCHEMA public TO pc_shop_view;
                    GRANT SELECT ON roles, categories, manufacturers, suppliers, clients,
                    products, orders, order_items, order_statuses TO pc_shop_view;
                    GRANT SELECT (user_id, full_name, login, role_id) ON users TO pc_shop_view""")
                view_file.write_text(f"PostgreSQL\nHost = 127.0.0.1\nPort = {port}\n"
                                     f"Database = pc_shop\nUsername = pc_shop_view\nPassword = {viewer}\n",
                                     encoding="utf-8")
                view_file.chmod(0o600)
            elif view_file.exists():
                lines = view_file.read_text(encoding="utf-8").splitlines()
                if lines[2] != f"Port = {port}":
                    lines[2] = f"Port = {port}"
                    view_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    finally:
        conn.close()

    # Отдельный файл пароля для клиента. В исходниках и архивах паролей БД нет.
    auth = home / "app.pgpass"
    auth.write_text(f"127.0.0.1:{port}:pc_shop:pc_shop_user:{password}\n", encoding="ascii")
    auth.chmod(0o600)
    os.environ.update(PGHOST="127.0.0.1", PGPORT=str(port), PGDATABASE="pc_shop",
                      PGUSER="pc_shop_user", PGPASSFILE=str(auth))
    os.environ.pop("PGPASSWORD", None)


def start(run):
    # Проверки работают на случайном порту только во временной папке.
    if not os.getenv("PC_SHOP_HOME") or (data / "PG_VERSION").exists():
        raise RuntimeError("Для теста нужна новая папка PC_SHOP_HOME.")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    try:
        prepare(port)
        run()
    finally:
        stop()


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "run"
    if command == "stop":
        stop()
    elif command in ("start", "run"):
        if command == "start" or not os.getenv("PGDATABASE"):
            prepare(int(os.getenv("PC_SHOP_PORT", "5433")))
            print("PostgreSQL / pc_shop / DBeaver:", home / "DBeaver.txt")
        if command == "run":
            from main import run
            run()
    else:
        sys.exit("Use demo.py [start|stop]")
