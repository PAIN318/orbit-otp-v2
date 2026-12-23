# backend/store.py
"""SQLite store: accounts, sessions, wallet ledger and orders.

Balances are whole rupees. Each balance change writes a ledger row in the same
transaction, so a user's ledger sum equals balance_inr (debits are negative).

Calls without user_id (the current routes.py) use only an internal operator
wallet that cannot log in. It takes over the old shared-wallet balance. On a new
database it starts with START_BALANCE in mock mode and 0 in live mode; fund it
with credit(amount, reference="...", kind="deposit"). Use a fresh DB_PATH when
switching to live so demo money does not carry over.
"""
import hashlib
import hmac
import logging
import os
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager

from werkzeug.security import check_password_hash, generate_password_hash

PATH = os.getenv("DB_PATH", "panel.db")
MOCK = os.getenv("MOCK_MODE", "true").lower() != "false"
PANEL_KEY = os.getenv("PANEL_KEY", "")
SESSION_TTL = int(os.getenv("SESSION_TTL", str(7 * 24 * 3600)))
LEGACY_USER = "__operator_wallet__"

_ORDER_COLUMNS = "*, cost_inr AS price, otp_code AS code, created_at AS created"
_REFUNDABLE = {
    "FAILED": ("CREATING",),
    "CANCELLED": ("PENDING", "CANCELLING"),
    "EXPIRED": ("PENDING",),
}
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16))
_LEGACY_ID = None
_SECRET = None

_SCHEMA = (
    """CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin','system')),
        balance_inr INTEGER NOT NULL DEFAULT 0 CHECK(balance_inr >= 0),
        created_at REAL NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL REFERENCES users(id),
        type TEXT NOT NULL CHECK(type IN ('deposit','debit','refund','adjustment')),
        amount_inr INTEGER NOT NULL,
        reference TEXT,
        status TEXT NOT NULL DEFAULT 'completed',
        created_at REAL NOT NULL)""",
    # One debit or refund per order, one deposit per payment reference.
    """CREATE UNIQUE INDEX IF NOT EXISTS tx_once
        ON transactions(type, reference) WHERE reference IS NOT NULL""",
    "CREATE INDEX IF NOT EXISTS tx_user ON transactions(user_id, created_at)",
    """CREATE TABLE IF NOT EXISTS orders(
        id TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id),
        country_slug TEXT,
        cost_inr INTEGER NOT NULL CHECK(cost_inr >= 0),
        otp_code TEXT,
        status TEXT NOT NULL,
        created_at REAL NOT NULL,
        ref TEXT,
        phone TEXT)""",
    "CREATE INDEX IF NOT EXISTS orders_user ON orders(user_id, created_at)",
    """CREATE TABLE IF NOT EXISTS sessions(
        token_hash TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        expires_at REAL NOT NULL,
        created_at REAL NOT NULL)""",
    "CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)",
)


@contextmanager
def db(write=False):
    """One transaction. write=True takes SQLite's write lock up front."""
    con = sqlite3.connect(PATH, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield con
        con.execute("COMMIT")
    except BaseException:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


# ---------- internal ledger helpers (call inside a write transaction) ----------

def _uid(user_id):
    if user_id is not None:
        return user_id
    if _LEGACY_ID is None:
        raise RuntimeError("Store is not initialized yet")
    return _LEGACY_ID


def _check_amount(amount):
    if type(amount) is not int or amount < 0:
        raise ValueError("Amount must be a non-negative whole number of rupees")


def _log(c, user_id, kind, amount, reference):
    c.execute(
        "INSERT INTO transactions(user_id,type,amount_inr,reference,created_at)"
        " VALUES(?,?,?,?,?)",
        (user_id, kind, amount, reference, time.time()),
    )


def _debit(c, user_id, amount, reference):
    _check_amount(amount)
    cur = c.execute(
        "UPDATE users SET balance_inr = balance_inr - ?"
        " WHERE id = ? AND balance_inr >= ?",
        (amount, user_id, amount),
    )
    if cur.rowcount != 1:
        return False
    _log(c, user_id, "debit", -amount, reference)
    return True


def _credit(c, user_id, amount, kind, reference):
    _check_amount(amount)
    cur = c.execute(
        "UPDATE users SET balance_inr = balance_inr + ? WHERE id = ?",
        (amount, user_id),
    )
    if cur.rowcount != 1:
        raise ValueError("Unknown user")
    _log(c, user_id, kind, amount, reference)


def _insert_order(c, oid, user_id, country_slug, cost, status, ref=None, phone=None):
    c.execute(
        "INSERT INTO orders(id,user_id,country_slug,cost_inr,status,created_at,ref,phone)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (oid, user_id, country_slug, cost, status, time.time(), ref, phone),
    )


# ---------- migration ----------

def _columns(c, table):
    return {row["name"] for row in c.execute(f"PRAGMA table_info({table})")}


def _migrate():
    """Create the schema, import v2 data once, and return the operator wallet id."""
    with db(write=True) as c:
        old_orders = "price" in _columns(c, "orders")
        if old_orders:
            c.execute("ALTER TABLE orders RENAME TO orders_v2_backup")
        for statement in _SCHEMA:
            c.execute(statement)

        row = c.execute("SELECT id FROM users WHERE role='system'").fetchone()
        if row:
            legacy_id = row["id"]
        else:
            has_wallet = bool(_columns(c, "wallet"))
            if has_wallet:
                old = c.execute("SELECT balance FROM wallet WHERE id=1").fetchone()
                opening = max(int(old["balance"]), 0) if old else 0
            else:
                opening = int(os.getenv("START_BALANCE", "2000")) if MOCK else 0
            legacy_id = c.execute(
                "INSERT INTO users(username,password_hash,role,created_at)"
                " VALUES(?,'!','system',?)",
                (LEGACY_USER, time.time()),
            ).lastrowid
            if opening:
                _credit(c, legacy_id, opening, "adjustment", "opening-balance")
            if has_wallet:
                c.execute("ALTER TABLE wallet RENAME TO wallet_v2_backup")

        if old_orders:
            c.execute(
                "INSERT INTO orders(id,user_id,cost_inr,otp_code,status,created_at,ref,phone)"
                " SELECT id,?,price,code,status,created,ref,phone FROM orders_v2_backup",
                (legacy_id,),
            )
        return legacy_id


# ---------- accounts ----------

def _public(row):
    if not row:
        return None
    return {k: row[k] for k in ("id", "username", "role", "balance_inr", "created_at")}


def create_user(username, password, role="user"):
    """Create an account with a zero balance. username may be an email address."""
    username = (username or "").strip()
    if not 3 <= len(username) <= 254 or username.startswith("__"):
        raise ValueError("Enter a username or email of 3 to 254 characters")
    if len(password or "") < 8:
        raise ValueError("Password needs at least 8 characters")
    if role not in ("user", "admin"):
        raise ValueError("Invalid role")
    hashed = generate_password_hash(password)
    try:
        with db(write=True) as c:
            return c.execute(
                "INSERT INTO users(username,password_hash,role,created_at) VALUES(?,?,?,?)",
                (username, hashed, role, time.time()),
            ).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("That account already exists") from None


def get_user(user_id):
    with db() as c:
        return _public(c.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone())


def verify_user(username, password):
    """Return the user for a correct password, otherwise None."""
    with db() as c:
        row = c.execute(
            "SELECT * FROM users WHERE LOWER(username)=LOWER(?) AND role!='system'",
            ((username or "").strip(),),
        ).fetchone()
    # Hash even for unknown names so timing does not reveal which accounts exist.
    valid = check_password_hash(row["password_hash"] if row else _DUMMY_HASH, password or "")
    return _public(row) if row and valid else None


def is_operator_key(candidate):
    """For admin actions only. It never skips a balance check."""
    return bool(PANEL_KEY) and hmac.compare_digest(
        (candidate or "").encode(), PANEL_KEY.encode()
    )


# ---------- sessions ----------

def _load_secret():
    configured = os.getenv("SECRET_KEY")
    if configured:
        return configured.encode()
    if not MOCK:
        logging.getLogger(__name__).warning(
            "SECRET_KEY is unset; using a random secret stored in the database"
        )
    with db(write=True) as c:
        c.execute("INSERT OR IGNORE INTO meta VALUES('secret',?)", (secrets.token_hex(32),))
        return c.execute("SELECT value FROM meta WHERE key='secret'").fetchone()[0].encode()


def _digest(token):
    if _SECRET is None:
        raise RuntimeError("Session secret is not initialized yet")
    return hmac.new(_SECRET, token.encode(), hashlib.sha256).hexdigest()


def create_token(user_id, ttl=SESSION_TTL):
    token = secrets.token_urlsafe(32)
    now = time.time()
    with db(write=True) as c:
        c.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        cur = c.execute(
            "INSERT INTO sessions SELECT ?,id,?,? FROM users WHERE id=? AND role!='system'",
            (_digest(token), now + ttl, now, user_id),
        )
        if cur.rowcount != 1:
            raise ValueError("Unknown user")
    return token


def verify_token(token):
    """Return the signed-in user, or None if the token is invalid or expired."""
    if not token:
        return None
    with db() as c:
        return _public(c.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id"
            " WHERE s.token_hash=? AND s.expires_at>?",
            (_digest(token), time.time()),
        ).fetchone())


def revoke_token(token):
    if not token:
        return False
    with db(write=True) as c:
        cur = c.execute("DELETE FROM sessions WHERE token_hash=?", (_digest(token),))
        return cur.rowcount == 1


def revoke_user_tokens(user_id):
    with db(write=True) as c:
        return c.execute("DELETE FROM sessions WHERE user_id=?", (user_id,)).rowcount


# ---------- wallet ----------

def balance(user_id=None):
    with db() as c:
        row = c.execute(
            "SELECT balance_inr FROM users WHERE id=?", (_uid(user_id),)
        ).fetchone()
        return row[0] if row else 0


def debit(amount, user_id=None, reference=None):
    """False if funds are short or this reference was already charged."""
    try:
        with db(write=True) as c:
            return _debit(c, _uid(user_id), amount, reference)
    except sqlite3.IntegrityError:
        return False


def credit(amount, user_id=None, reference=None, kind="refund"):
    """False if this reference was already credited."""
    if kind not in ("refund", "deposit", "adjustment"):
        raise ValueError("Invalid credit type")
    try:
        with db(write=True) as c:
            _credit(c, _uid(user_id), amount, kind, reference)
        return True
    except sqlite3.IntegrityError:
        return False


def list_transactions(user_id, limit=50):
    with db() as c:
        rows = c.execute(
            "SELECT * FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------- orders ----------

def add_order(ref, phone, price, user_id=None, country_slug=None):
    """Record an order whose cost was already debited."""
    oid = uuid.uuid4().hex
    with db(write=True) as c:
        _insert_order(c, oid, _uid(user_id), country_slug, price, "PENDING", ref, phone)
    return oid


def place_order(user_id, country_slug, cost_inr):
    """Debit and open a CREATING order together. None means funds are short."""
    oid = uuid.uuid4().hex
    with db(write=True) as c:
        if not _debit(c, user_id, cost_inr, oid):
            return None
        _insert_order(c, oid, user_id, country_slug, cost_inr, "CREATING")
    return oid


def confirm_order(order_id, ref, phone):
    """Attach the supplier's number to a CREATING order."""
    with db(write=True) as c:
        cur = c.execute(
            "UPDATE orders SET status='PENDING', ref=?, phone=?"
            " WHERE id=? AND status='CREATING'",
            (ref, phone, order_id),
        )
        return cur.rowcount == 1


def refund_order(order_id, status="CANCELLED", user_id=None):
    """Close an unused order and refund its owner, together and only once."""
    allowed = _REFUNDABLE[status]
    try:
        with db(write=True) as c:
            o = c.execute(
                "SELECT user_id,cost_inr,status FROM orders WHERE id=?", (order_id,)
            ).fetchone()
            if not o or o["status"] not in allowed:
                return False
            if user_id is not None and o["user_id"] != user_id:
                return False
            c.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
            _credit(c, o["user_id"], o["cost_inr"], "refund", order_id)
        return True
    except sqlite3.IntegrityError:
        return False


def fail_order(order_id):
    """Use when 5SIM could not create the number."""
    return refund_order(order_id, "FAILED")


def get_order(oid, user_id=None):
    with db() as c:
        return c.execute(
            f"SELECT {_ORDER_COLUMNS} FROM orders WHERE id=? AND user_id=?",
            (oid, _uid(user_id)),
        ).fetchone()


def list_orders(user_id, limit=50):
    with db() as c:
        rows = c.execute(
            f"SELECT {_ORDER_COLUMNS} FROM orders WHERE user_id=?"
            " ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    return [dict(r) for r in rows]


def move(oid, old, new, code=None, user_id=None):
    """Change status only if it is still `old`."""
    with db(write=True) as c:
        cur = c.execute(
            "UPDATE orders SET status=?, otp_code=COALESCE(?,otp_code)"
            " WHERE id=? AND status=? AND user_id=?",
            (new, code, oid, old, _uid(user_id)),
        )
        return cur.rowcount == 1


_LEGACY_ID = _migrate()
_SECRET = _load_secret()
