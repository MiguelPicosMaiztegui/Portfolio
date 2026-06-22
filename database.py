"""
database.py — Capa de acceso a datos con SQLite.

Uso típico:
    from database import Database
    db = Database()                   # abre/crea portfolio.db en ./data/
    db = Database("ruta/custom.db")   # ruta personalizada
"""

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from models import Asset, AssetType, PositionSummary, Transaction, TransactionType


# ---------------------------------------------------------------------------
# Clase principal
# ---------------------------------------------------------------------------

class Database:
    """Gestiona todas las operaciones sobre la base de datos SQLite."""

    DEFAULT_PATH = Path(__file__).parent / "data" / "portfolio.db"

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = Path(db_path) if db_path else self.DEFAULT_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection: Optional[sqlite3.Connection] = None
        self._create_tables()

    # ------------------------------------------------------------------
    # Conexión
    # ------------------------------------------------------------------

    def _connect(self) -> sqlite3.Connection:
        if self._connection is None:
            self._connection = sqlite3.connect(
                self.db_path,
                detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
            )
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
        return self._connection

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # ------------------------------------------------------------------
    # Inicialización del esquema
    # ------------------------------------------------------------------

    def _create_tables(self):
        conn = self._connect()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS assets (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker   TEXT    NOT NULL UNIQUE,
                name     TEXT    NOT NULL,
                type     TEXT    NOT NULL,
                currency TEXT    NOT NULL DEFAULT 'EUR'
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                asset_id        INTEGER NOT NULL REFERENCES assets(id),
                date            TEXT    NOT NULL,   -- ISO 8601: YYYY-MM-DD
                type            TEXT    NOT NULL,
                shares          REAL    NOT NULL,
                price_per_share REAL    NOT NULL,
                commissions     REAL    NOT NULL DEFAULT 0.0,
                taxes           REAL    NOT NULL DEFAULT 0.0,
                notes           TEXT             DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS price_cache (
                asset_id     INTEGER PRIMARY KEY REFERENCES assets(id),
                price        REAL    NOT NULL,
                updated_at   TEXT    NOT NULL    -- ISO 8601 datetime
            );
        """)
        conn.commit()

    # ------------------------------------------------------------------
    # Assets — CRUD
    # ------------------------------------------------------------------

    def add_asset(self, asset: Asset) -> Asset:
        """Inserta un activo y devuelve el objeto con su id asignado."""
        conn = self._connect()
        cursor = conn.execute(
            "INSERT INTO assets (ticker, name, type, currency) VALUES (?, ?, ?, ?)",
            (asset.ticker.upper(), asset.name, asset.type.value, asset.currency),
        )
        conn.commit()
        return Asset(
            id=cursor.lastrowid,
            ticker=asset.ticker.upper(),
            name=asset.name,
            type=asset.type,
            currency=asset.currency,
        )

    def get_asset(self, asset_id: int) -> Optional[Asset]:
        row = self._connect().execute(
            "SELECT * FROM assets WHERE id = ?", (asset_id,)
        ).fetchone()
        return _row_to_asset(row) if row else None

    def get_asset_by_ticker(self, ticker: str) -> Optional[Asset]:
        row = self._connect().execute(
            "SELECT * FROM assets WHERE ticker = ?", (ticker.upper(),)
        ).fetchone()
        return _row_to_asset(row) if row else None

    def search_assets_by_name(self, query: str) -> list[Asset]:
        """
        Busca activos cuyo nombre o ticker contenga el texto dado (sin distinción
        de mayúsculas/minúsculas). Devuelve todos los resultados ordenados por nombre.
        Útil para el autocompletado del formulario.
        """
        pattern = f"%{query}%"
        rows = self._connect().execute(
            "SELECT * FROM assets WHERE name LIKE ? OR ticker LIKE ? ORDER BY name",
            (pattern, pattern),
        ).fetchall()
        return [_row_to_asset(r) for r in rows]

    def get_all_assets(self) -> list[Asset]:
        rows = self._connect().execute(
            "SELECT * FROM assets ORDER BY ticker"
        ).fetchall()
        return [_row_to_asset(r) for r in rows]

    def update_asset(self, asset: Asset):
        """Actualiza nombre y tipo de un activo existente."""
        self._connect().execute(
            "UPDATE assets SET name = ?, type = ?, currency = ? WHERE id = ?",
            (asset.name, asset.type.value, asset.currency, asset.id),
        )
        self._connect().commit()

    def delete_asset(self, asset_id: int):
        """Elimina un activo y en cascada todas sus transacciones."""
        conn = self._connect()
        conn.execute("DELETE FROM transactions WHERE asset_id = ?", (asset_id,))
        conn.execute("DELETE FROM price_cache WHERE asset_id = ?", (asset_id,))
        conn.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
        conn.commit()

    # ------------------------------------------------------------------
    # Transactions — CRUD
    # ------------------------------------------------------------------

    def add_transaction(self, tx: Transaction) -> Transaction:
        conn = self._connect()
        cursor = conn.execute(
            """INSERT INTO transactions
               (asset_id, date, type, shares, price_per_share, commissions, taxes, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                tx.asset_id,
                tx.date.isoformat(),
                tx.type.value,
                tx.shares,
                tx.price_per_share,
                tx.commissions,
                tx.taxes,
                tx.notes,
            ),
        )
        conn.commit()
        return Transaction(
            id=cursor.lastrowid,
            asset_id=tx.asset_id,
            date=tx.date,
            type=tx.type,
            shares=tx.shares,
            price_per_share=tx.price_per_share,
            commissions=tx.commissions,
            taxes=tx.taxes,
            notes=tx.notes,
        )

    def get_transaction(self, tx_id: int) -> Optional[Transaction]:
        row = self._connect().execute(
            "SELECT * FROM transactions WHERE id = ?", (tx_id,)
        ).fetchone()
        return _row_to_transaction(row) if row else None

    def get_transactions_by_asset(self, asset_id: int) -> list[Transaction]:
        rows = self._connect().execute(
            "SELECT * FROM transactions WHERE asset_id = ? ORDER BY date",
            (asset_id,),
        ).fetchall()
        return [_row_to_transaction(r) for r in rows]

    def get_all_transactions(self) -> list[Transaction]:
        rows = self._connect().execute(
            "SELECT * FROM transactions ORDER BY date"
        ).fetchall()
        return [_row_to_transaction(r) for r in rows]

    def update_transaction(self, tx: Transaction):
        self._connect().execute(
            """UPDATE transactions SET
               asset_id = ?, date = ?, type = ?, shares = ?,
               price_per_share = ?, commissions = ?, taxes = ?, notes = ?
               WHERE id = ?""",
            (
                tx.asset_id,
                tx.date.isoformat(),
                tx.type.value,
                tx.shares,
                tx.price_per_share,
                tx.commissions,
                tx.taxes,
                tx.notes,
                tx.id,
            ),
        )
        self._connect().commit()

    def delete_transaction(self, tx_id: int):
        conn = self._connect()
        conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
        conn.commit()

    # ------------------------------------------------------------------
    # Price cache
    # ------------------------------------------------------------------

    def upsert_price(self, asset_id: int, price: float):
        """Guarda o actualiza el precio de mercado de un activo."""
        conn = self._connect()
        conn.execute(
            """INSERT INTO price_cache (asset_id, price, updated_at)
               VALUES (?, ?, ?)
               ON CONFLICT(asset_id) DO UPDATE SET price = excluded.price,
                                                    updated_at = excluded.updated_at""",
            (asset_id, price, datetime.now().isoformat(timespec="seconds")),
        )
        conn.commit()

    def get_price(self, asset_id: int) -> Optional[tuple[float, str]]:
        """Devuelve (precio, fecha_actualización) o None si no hay caché."""
        row = self._connect().execute(
            "SELECT price, updated_at FROM price_cache WHERE asset_id = ?",
            (asset_id,),
        ).fetchone()
        return (row["price"], row["updated_at"]) if row else None

    # ------------------------------------------------------------------
    # Cálculo de posiciones
    # ------------------------------------------------------------------

    def get_position_summary(self, asset_id: int) -> Optional[PositionSummary]:
        """
        Calcula la posición actual de un activo a partir de sus transacciones.
        Devuelve None si el activo no existe.
        """
        asset = self.get_asset(asset_id)
        if not asset:
            return None

        txs = self.get_transactions_by_asset(asset_id)

        total_shares   = 0.0
        total_invested = 0.0
        total_dividends = 0.0

        for tx in txs:
            if tx.type == TransactionType.BUY:
                total_shares   += tx.shares
                total_invested += tx.total_cost
            elif tx.type == TransactionType.SELL:
                # Reduce posición proporcionalmente
                if total_shares > 0:
                    avg = total_invested / total_shares
                    total_invested -= avg * tx.shares
                total_shares -= tx.shares
            elif tx.type == TransactionType.DIVIDEND:
                total_dividends += tx.gross_amount
            elif tx.type == TransactionType.SPLIT:
                # shares contiene el ratio (ej. 4 para un split 4:1)
                total_shares *= tx.shares
            elif tx.type == TransactionType.FEE:
                total_invested += tx.total_cost

        avg_buy_price = (total_invested / total_shares) if total_shares > 0 else 0.0

        price_data   = self.get_price(asset_id)
        current_price = price_data[0] if price_data else None

        return PositionSummary(
            asset=asset,
            total_shares=round(total_shares, 8),
            avg_buy_price=round(avg_buy_price, 4),
            total_invested=round(total_invested, 2),
            total_dividends=round(total_dividends, 2),
            current_price=current_price,
        )

    def get_all_positions(self) -> list[PositionSummary]:
        """Devuelve el resumen de posición de todos los activos con acciones > 0."""
        assets = self.get_all_assets()
        positions = []
        for asset in assets:
            pos = self.get_position_summary(asset.id)
            if pos and pos.total_shares > 0:
                positions.append(pos)
        return positions


# ---------------------------------------------------------------------------
# Helpers de conversión fila → dataclass
# ---------------------------------------------------------------------------

def _row_to_asset(row: sqlite3.Row) -> Asset:
    return Asset(
        id=row["id"],
        ticker=row["ticker"],
        name=row["name"],
        type=AssetType(row["type"]),
        currency=row["currency"],
    )


def _row_to_transaction(row: sqlite3.Row) -> Transaction:
    return Transaction(
        id=row["id"],
        asset_id=row["asset_id"],
        date=date.fromisoformat(row["date"]),
        type=TransactionType(row["type"]),
        shares=row["shares"],
        price_per_share=row["price_per_share"],
        commissions=row["commissions"],
        taxes=row["taxes"],
        notes=row["notes"] or "",
    )