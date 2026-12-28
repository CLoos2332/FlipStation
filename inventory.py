"""Inventory persistence, validation, and realized transaction math."""
from __future__ import annotations

import sqlite3
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Mapping

STATUSES = (
    "Purchased",
    "Researching",
    "Ready to List",
    "Listed",
    "Sold",
    "Returned",
    "Cancelled",
)

AMOUNT_FIELDS = (
    "purchase_price",
    "acquisition_shipping",
    "other_acquisition_cost",
    "listing_price",
    "sale_price",
    "selling_fees",
    "shipping_expense",
    "other_transaction_cost",
)

_CENT = Decimal("0.01")
_SORT_COLUMNS = {
    "name": "name COLLATE NOCASE",
    "status": "status",
    "acquired": "acquisition_date",
    "cost": "purchase_price + acquisition_shipping + other_acquisition_cost",
    "listing": "listing_price",
    "sale": "sale_price",
    "realized": "(sale_price - selling_fees - shipping_expense - other_transaction_cost - purchase_price - acquisition_shipping - other_acquisition_cost)",
    "roi": "CASE WHEN (purchase_price + acquisition_shipping + other_acquisition_cost)=0 THEN NULL ELSE (sale_price - selling_fees - shipping_expense - other_transaction_cost - purchase_price - acquisition_shipping - other_acquisition_cost) / (purchase_price + acquisition_shipping + other_acquisition_cost) END",
    "updated": "updated_at",
}


def _amount(value: Any, field: str) -> Decimal:
    try:
        amount = Decimal(str(value if value not in (None, "") else "0")).quantize(
            _CENT, rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field.replace('_', ' ').title()} must be a valid amount.")
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{field.replace('_', ' ').title()} must be a finite, nonnegative amount.")
    return amount


def calculate_realized_profit(values: Mapping[str, Any]) -> dict[str, float | None]:
    """Calculate whole-record realized net and ROI from actual sale values."""
    sale = _amount(values.get("sale_price"), "sale_price")
    selling = sum((_amount(values.get(k), k) for k in (
        "selling_fees", "shipping_expense", "other_transaction_cost"
    )), Decimal("0.00"))
    acquisition = sum((_amount(values.get(k), k) for k in (
        "purchase_price", "acquisition_shipping", "other_acquisition_cost"
    )), Decimal("0.00"))
    profit = (sale - selling - acquisition).quantize(_CENT, rounding=ROUND_HALF_UP)
    roi = None if acquisition == 0 else float(
        (profit / acquisition * Decimal("100")).quantize(_CENT, rounding=ROUND_HALF_UP)
    )
    return {
        "acquisition_cost": float(acquisition),
        "realized_profit": float(profit),
        "roi": roi,
    }


def normalize_inventory(values: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize fields accepted for an inventory record."""
    name = str(values.get("name", "")).strip()
    if not name:
        raise ValueError("Product name is required.")
    status = str(values.get("status", "Purchased")).strip()
    if status not in STATUSES:
        raise ValueError("Choose a supported inventory status.")

    acquisition_date = str(values.get("acquisition_date") or date.today().isoformat()).strip()
    try:
        date.fromisoformat(acquisition_date)
    except ValueError:
        raise ValueError("Acquisition date must use YYYY-MM-DD.")

    sale_date = str(values.get("sale_date") or "").strip()
    if sale_date:
        try:
            date.fromisoformat(sale_date)
        except ValueError:
            raise ValueError("Sale date must use YYYY-MM-DD.")

    record: dict[str, Any] = {
        "product_id": values.get("product_id"),
        "name": name,
        "category": str(values.get("category", "")).strip(),
        "image_path": str(values.get("image_path", "")).strip(),
        "acquisition_date": acquisition_date,
        "purchase_source": str(values.get("purchase_source", "")).strip(),
        "marketplace": str(values.get("marketplace", "")).strip(),
        "status": status,
        "sale_date": sale_date or None,
    }
    for field in AMOUNT_FIELDS:
        record[field] = float(_amount(values.get(field), field))

    if status == "Sold":
        if not sale_date:
            raise ValueError("A sale date is required when status is Sold.")
        if record["sale_price"] <= 0:
            raise ValueError("Sale price must be greater than zero when status is Sold.")
    return record


class InventoryRepository:
    """Inventory records sharing the application's existing SQLite database."""

    def __init__(self, db: sqlite3.Connection):
        self.db = db
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS inventory_items (
                id INTEGER PRIMARY KEY,
                product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
                name TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                image_path TEXT NOT NULL DEFAULT '',
                acquisition_date TEXT NOT NULL,
                purchase_source TEXT NOT NULL DEFAULT '',
                purchase_price REAL NOT NULL DEFAULT 0 CHECK(purchase_price >= 0),
                acquisition_shipping REAL NOT NULL DEFAULT 0 CHECK(acquisition_shipping >= 0),
                other_acquisition_cost REAL NOT NULL DEFAULT 0 CHECK(other_acquisition_cost >= 0),
                listing_price REAL NOT NULL DEFAULT 0 CHECK(listing_price >= 0),
                marketplace TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Purchased',
                sale_price REAL NOT NULL DEFAULT 0 CHECK(sale_price >= 0),
                selling_fees REAL NOT NULL DEFAULT 0 CHECK(selling_fees >= 0),
                shipping_expense REAL NOT NULL DEFAULT 0 CHECK(shipping_expense >= 0),
                other_transaction_cost REAL NOT NULL DEFAULT 0 CHECK(other_transaction_cost >= 0),
                sale_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_inventory_status_updated
                ON inventory_items(status, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_inventory_name
                ON inventory_items(name COLLATE NOCASE);
        """)
        self.db.commit()

    def create(self, values: Mapping[str, Any]) -> int:
        record = normalize_inventory(values)
        now = datetime.now().isoformat(timespec="seconds")
        columns = list(record)
        with self.db:
            cursor = self.db.execute(
                f"INSERT INTO inventory_items ({','.join(columns)},created_at,updated_at) "
                f"VALUES ({','.join('?' for _ in columns)},?,?)",
                [record[column] for column in columns] + [now, now],
            )
        return int(cursor.lastrowid)

    def update(self, item_id: int, values: Mapping[str, Any]) -> bool:
        record = normalize_inventory(values)
        columns = list(record)
        with self.db:
            cursor = self.db.execute(
                f"UPDATE inventory_items SET "
                f"{','.join(f'{column}=?' for column in columns)},updated_at=? WHERE id=?",
                [record[column] for column in columns] + [datetime.now().isoformat(timespec="seconds"), item_id],
            )
        return cursor.rowcount == 1

    def delete(self, item_id: int) -> bool:
        with self.db:
            cursor = self.db.execute("DELETE FROM inventory_items WHERE id=?", (item_id,))
        return cursor.rowcount == 1

    def get(self, item_id: int) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM inventory_items WHERE id=?", (item_id,)).fetchone()

    def list_items(
        self,
        search: str = "",
        status: str = "All statuses",
        sort_by: str = "updated",
        descending: bool = True,
    ) -> list[dict[str, Any]]:
        order = _SORT_COLUMNS.get(sort_by, _SORT_COLUMNS["updated"])
        sql = "SELECT * FROM inventory_items WHERE 1=1"
        params: list[Any] = []
        if search.strip():
            sql += " AND (name LIKE ? OR category LIKE ? OR purchase_source LIKE ? OR marketplace LIKE ?)"
            pattern = f"%{search.strip()}%"
            params.extend([pattern] * 4)
        if status in STATUSES:
            sql += " AND status=?"
            params.append(status)
        sql += f" ORDER BY {order} {'DESC' if descending else 'ASC'},id DESC"
        rows = self.db.execute(sql, params).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item.update(calculate_realized_profit(item))
            result.append(item)
        return result
