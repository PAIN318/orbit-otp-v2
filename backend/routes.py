# backend/routes.py
import hmac
import os
import time
from flask import Blueprint, request
from . import store, supplier

api = Blueprint("api", __name__)
PANEL_KEY = os.getenv("PANEL_KEY", "")


@api.before_request
def guard():
    """Live mode spends real money, so everything but the catalog needs a key."""
    if supplier.MOCK or request.method == "OPTIONS" or request.endpoint in ("api.catalog", "api.quote"):
        return None
    sent = request.headers.get("X-Panel-Key", "")
    if not PANEL_KEY or not hmac.compare_digest(sent.encode(), PANEL_KEY.encode()):
        return {"error": "Panel key required"}, 401


def view(o):
    fields = ("id", "phone", "price", "status", "code")
    return {**{k: o[k] for k in fields}, "balance": store.balance()}


@api.get("/catalog")
def catalog():
    return {"countries": supplier.CATALOG, "balance": store.balance(), "mock": supplier.MOCK}


@api.get("/quote/<slug>")
def quote(slug):
    country = supplier.find(slug)
    if not country:
        return {"error": "Unknown country"}, 404
    return {app: {k: v for k, v in q.items() if k != "cost"}
            for app, q in supplier.quote(country).items()}


@api.post("/buy")
def buy():
    data = request.get_json(silent=True) or {}
    country = supplier.find(str(data.get("country")))
    app = str(data.get("app"))
    if not country or app not in supplier.APPS:
        return {"error": "Unknown country or app"}, 400
    q = supplier.quote(country)[app]
    if not q["in_stock"]:
        return {"error": "Sold out. You were not charged."}, 409
    if data.get("price") != q["price"]:
        return {"error": "The price changed. Check it and tap again."}, 409
    price = q["price"]
    if not store.debit(price):
        return {"error": "Insufficient balance"}, 402
    try:
        number = supplier.buy(country["slug"], app, q.get("cost"))
    except Exception:
        store.credit(price)
        return {"error": "No number available. You were not charged."}, 502
    oid = store.add_order(number["ref"], number["phone"], price)
    return view(store.get_order(oid)), 201


@api.get("/status/<order_id>")
def status(order_id):
    o = store.get_order(order_id)
    if not o:
        return {"error": "Order not found"}, 404
    if o["status"] == "PENDING":
        try:
            state, code = supplier.check(o["ref"], time.time() - o["created"])
        except Exception:
            return view(o)
        if state == "RECEIVED":
            store.move(order_id, "PENDING", state, code)
        elif state == "EXPIRED" and store.move(order_id, "PENDING", state):
            store.credit(o["price"])
    return view(store.get_order(order_id))


@api.post("/cancel/<order_id>")
def cancel(order_id):
    o = store.get_order(order_id)
    if not o:
        return {"error": "Order not found"}, 404
    if not store.move(order_id, "PENDING", "CANCELLING"):
        return {"error": "This order can no longer be cancelled"}, 409
    try:
        supplier.cancel(o["ref"])
    except Exception:
        store.move(order_id, "CANCELLING", "PENDING")
        return {"error": "Supplier refused the cancel"}, 502
    store.move(order_id, "CANCELLING", "CANCELLED")
    store.credit(o["price"])
    return view(store.get_order(order_id))
