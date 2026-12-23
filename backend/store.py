# backend/store.py  (to move to MySQL/TiDB, keep these function names)
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager

PATH = os.getenv("DB_PATH", "panel.db")


@contextmanager
def db():
    con = sqlite3.connect(PATH, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


with db() as c:
    c.execute("CREATE TABLE IF NOT EXISTS wallet(id INTEGER PRIMARY KEY, balance INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, ref TEXT, phone TEXT,"
              " price INTEGER, status TEXT, code TEXT, created REAL)")
    c.execute("INSERT OR IGNORE INTO wallet VALUES(1, ?)",
              (int(os.getenv("START_BALANCE", "2000")),))


def balance():
    with db() as c:
        return c.execute("SELECT balance FROM wallet WHERE id=1").fetchone()[0]


def debit(amount):
    with db() as c:
        cur = c.execute("UPDATE wallet SET balance=balance-? WHERE id=1 AND balance>=?",
                        (amount, amount))
        return cur.rowcount == 1


def credit(amount):
    with db() as c:
        c.execute("UPDATE wallet SET balance=balance+? WHERE id=1", (amount,))


def add_order(ref, phone, price):
    oid = uuid.uuid4().hex
    with db() as c:
        c.execute("INSERT INTO orders VALUES(?,?,?,?,'PENDING',NULL,?)",
                  (oid, ref, phone, price, time.time()))
    return oid


def get_order(oid):
    with db() as c:
        return c.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()


def move(oid, old, new, code=None):
    """Change status only if it is still `old`, so a refund happens once."""
    with db() as c:
        cur = c.execute("UPDATE orders SET status=?, code=COALESCE(?,code)"
                        " WHERE id=? AND status=?", (new, code, oid, old))
        return cur.rowcount == 1
