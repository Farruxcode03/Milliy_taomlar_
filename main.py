
import os
import json
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
STATE_FILE = "state.json"

def read_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"initialized": False}

def write_state(data):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/state", methods=["GET", "POST"])
def api_state():
    if request.method == "POST":
        data = request.get_json(silent=True)
        if isinstance(data, dict):
            write_state(data)
            return jsonify({"ok": True})
        return jsonify({"ok": False}), 400
    return jsonify(read_state())

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
import os
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import (
    create_engine, Column, String, Integer, BigInteger, Boolean, JSON
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL topilmadi! Lokal uchun .env, Render uchun Environment bo'limiga kiriting.")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ==================== POSTGRESQL JADVALLARI (pgAdmin'da ko'rinadi) ====================

class SystemSetting(Base):
    __tablename__ = "system_settings"
    id = Column(Integer, primary_key=True, default=1)
    initialized = Column(Boolean, default=False)
    dalet_salt = Column(String, nullable=True)
    dalet_hash = Column(String, nullable=True)
    obsluga_percent = Column(Integer, default=10)
    updated_at = Column(BigInteger, default=0)


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    role = Column(String, nullable=False)
    salt = Column(String, nullable=False)
    code_hash = Column(String, nullable=False)
    created_at = Column(BigInteger, default=0)


class RestaurantTable(Base):
    __tablename__ = "restaurant_tables"
    id = Column(String, primary_key=True)
    number = Column(Integer, nullable=False)
    name = Column(String, nullable=False)


class MenuItem(Base):
    __tablename__ = "menu_items"
    id = Column(String, primary_key=True)
    code = Column(String, nullable=False)
    name = Column(String, nullable=False)
    category = Column(String, nullable=False)
    price = Column(Integer, nullable=False)
    image = Column(String, nullable=True)


class Order(Base):
    __tablename__ = "orders"
    id = Column(String, primary_key=True)
    receipt_no = Column(String, nullable=False)
    table_id = Column(String, nullable=False)
    table_name = Column(String, nullable=False)
    waiter_id = Column(String, nullable=True)
    waiter_name = Column(String, nullable=True)
    created_by_role = Column(String, nullable=True)
    items = Column(JSON, default=list)
    comment = Column(String, nullable=True)
    obsluga_percent = Column(Integer, default=10)
    subtotal = Column(Integer, default=0)
    obsluga_amount = Column(Integer, default=0)
    total = Column(Integer, default=0)
    status = Column(String, default="active")
    kitchen_status = Column(String, default="new")
    created_at = Column(BigInteger, default=0)
    ready_at = Column(BigInteger, nullable=True)
    closed_at = Column(BigInteger, nullable=True)
    closed_by_name = Column(String, nullable=True)
    hidden_by_waiter = Column(Boolean, default=False)


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ==================== FASTAPI ILOVASI ====================

app = FastAPI(title="Oltin Qozon POS & KDS")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StatePayload(BaseModel):
    initialized: bool = False
    daletSalt: Optional[str] = None
    daletHash: Optional[str] = None
    obslugaPercent: int = 10
    users: List[Dict[str, Any]] = []
    tables: List[Dict[str, Any]] = []
    menu: List[Dict[str, Any]] = []
    orders: List[Dict[str, Any]] = []
    updatedAt: int = 0


@app.get("/api/state")
def get_state(db: Session = Depends(get_db)):
    settings = db.query(SystemSetting).filter(SystemSetting.id == 1).first()
    if not settings or not settings.initialized:
        return {"initialized": False}

    users = db.query(User).all()
    tables = db.query(RestaurantTable).order_by(RestaurantTable.number.asc()).all()
    menu = db.query(MenuItem).all()
    orders = db.query(Order).order_by(Order.created_at.desc()).all()

    return {
        "initialized": settings.initialized,
        "daletSalt": settings.dalet_salt,
        "daletHash": settings.dalet_hash,
        "obslugaPercent": settings.obsluga_percent,
        "updatedAt": settings.updated_at,
        "users": [
            {
                "id": u.id,
                "name": u.name,
                "role": u.role,
                "salt": u.salt,
                "codeHash": u.code_hash,
                "createdAt": u.created_at,
            }
            for u in users
        ],
        "tables": [
            {
                "id": t.id,
                "number": t.number,
                "name": t.name,
            }
            for t in tables
        ],
        "menu": [
            {
                "id": m.id,
                "code": m.code,
                "name": m.name,
                "category": m.category,
                "price": m.price,
                "image": m.image,
            }
            for m in menu
        ],
        "orders": [
            {
                "id": o.id,
                "receiptNo": o.receipt_no,
                "tableId": o.table_id,
                "tableName": o.table_name,
                "waiterId": o.waiter_id,
                "waiterName": o.waiter_name,
                "createdByRole": o.created_by_role,
                "items": o.items or [],
                "comment": o.comment or "",
                "obslugaPercent": o.obsluga_percent,
                "subtotal": o.subtotal,
                "obslugaAmount": o.obsluga_amount,
                "total": o.total,
                "status": o.status,
                "kitchenStatus": o.kitchen_status,
                "createdAt": o.created_at,
                "readyAt": o.ready_at,
                "closedAt": o.closed_at,
                "closedByName": o.closed_by_name,
                "hiddenByWaiter": o.hidden_by_waiter,
            }
            for o in orders
        ],
    }


@app.post("/api/state")
def save_state(payload: StatePayload, db: Session = Depends(get_db)):
    try:
        settings = db.query(SystemSetting).filter(SystemSetting.id == 1).first()
        if not settings:
            settings = SystemSetting(id=1)
            db.add(settings)

        settings.initialized = payload.initialized
        settings.dalet_salt = payload.daletSalt
        settings.dalet_hash = payload.daletHash
        settings.obsluga_percent = payload.obslugaPercent
        settings.updated_at = payload.updatedAt

        incoming_user_ids = {u["id"] for u in payload.users}
        if incoming_user_ids:
            db.query(User).filter(~User.id.in_(incoming_user_ids)).delete(synchronize_session=False)
        else:
            db.query(User).delete()

        for u in payload.users:
            db.merge(User(
                id=u["id"],
                name=u["name"],
                role=u["role"],
                salt=u["salt"],
                code_hash=u["codeHash"],
                created_at=u.get("createdAt", 0),
            ))

        incoming_table_ids = {t["id"] for t in payload.tables}
        if incoming_table_ids:
            db.query(RestaurantTable).filter(~RestaurantTable.id.in_(incoming_table_ids)).delete(synchronize_session=False)
        else:
            db.query(RestaurantTable).delete()

        for t in payload.tables:
            db.merge(RestaurantTable(
                id=t["id"],
                number=t.get("number", 0),
                name=t["name"],
            ))

        incoming_menu_ids = {m["id"] for m in payload.menu}
        if incoming_menu_ids:
            db.query(MenuItem).filter(~MenuItem.id.in_(incoming_menu_ids)).delete(synchronize_session=False)
        else:
            db.query(MenuItem).delete()

        for m in payload.menu:
            db.merge(MenuItem(
                id=m["id"],
                code=m["code"],
                name=m["name"],
                category=m["category"],
                price=m["price"],
                image=m.get("image", ""),
            ))

        incoming_order_ids = {o["id"] for o in payload.orders}
        if incoming_order_ids:
            db.query(Order).filter(~Order.id.in_(incoming_order_ids)).delete(synchronize_session=False)
        else:
            db.query(Order).delete()

        for o in payload.orders:
            db.merge(Order(
                id=o["id"],
                receipt_no=str(o.get("receiptNo", "")),
                table_id=o["tableId"],
                table_name=o["tableName"],
                waiter_id=o.get("waiterId"),
                waiter_name=o.get("waiterName"),
                created_by_role=o.get("createdByRole"),
                items=o.get("items", []),
                comment=o.get("comment", ""),
                obsluga_percent=o.get("obslugaPercent", 10),
                subtotal=o.get("subtotal", 0),
                obsluga_amount=o.get("obslugaAmount", 0),
                total=o.get("total", 0),
                status=o.get("status", "active"),
                kitchen_status=o.get("kitchenStatus", "new"),
                created_at=o.get("createdAt", 0),
                ready_at=o.get("readyAt"),
                closed_at=o.get("closedAt"),
                closed_by_name=o.get("closedByName"),
                hidden_by_waiter=o.get("hiddenByWaiter", False),
            ))

        db.commit()
        return {"ok": True, "updatedAt": payload.updatedAt}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/")
def serve_frontend():
    return FileResponse("index.html")

import os
import json
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
STATE_FILE = "state.json"

def read_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"initialized": False}

def write_state(data):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/api/state", methods=["GET", "POST"])
def api_state():
    if request.method == "POST":
        data = request.get_json(silent=True)
        if isinstance(data, dict):
            write_state(data)
            return jsonify({"ok": True})
        return jsonify({"ok": False}), 400
    return jsonify(read_state())

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
