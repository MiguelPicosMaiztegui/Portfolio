"""
models.py — Definición de tipos y estructuras de datos del portfolio.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional
from enum import Enum


# ---------------------------------------------------------------------------
# Enumeraciones
# ---------------------------------------------------------------------------

class AssetType(str, Enum):
    STOCK  = "stock"
    ETF    = "etf"
    CRYPTO = "crypto"
    BOND   = "bond"

    def label(self) -> str:
        labels = {
            "stock":  "Acción",
            "etf":    "ETF / Fondo indexado",
            "crypto": "Criptomoneda",
            "bond":   "Bono / Renta fija",
        }
        return labels[self.value]


class TransactionType(str, Enum):
    BUY      = "buy"
    SELL     = "sell"
    DIVIDEND = "dividend"
    SPLIT    = "split"
    FEE      = "fee"

    def label(self) -> str:
        labels = {
            "buy":      "Compra",
            "sell":     "Venta",
            "dividend": "Dividendo",
            "split":    "Split / Contrasplit",
            "fee":      "Comisión / Cargo",
        }
        return labels[self.value]


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class Asset:
    """Representa un activo financiero (acción, ETF, cripto, bono)."""
    id:       Optional[int]  # None hasta que se guarda en BD
    ticker:   str            # Símbolo bursátil, ej. "AAPL", "BTC"
    name:     str            # Nombre completo, ej. "Apple Inc."
    type:     AssetType
    currency: str = "EUR"

    def __str__(self) -> str:
        return f"{self.ticker} — {self.name} ({self.type.label()})"


@dataclass
class Transaction:
    """Representa una operación sobre un activo."""
    id:              Optional[int]   # None hasta que se guarda en BD
    asset_id:        int
    date:            date
    type:            TransactionType
    shares:          float           # Nº de acciones / unidades
    price_per_share: float           # Precio unitario en EUR
    commissions:     float = 0.0
    taxes:           float = 0.0
    notes:           str   = ""

    # ------------------------------------------------------------------
    # Campos calculados (propiedades, no se persisten)
    # ------------------------------------------------------------------

    @property
    def gross_amount(self) -> float:
        """Importe bruto: shares × precio."""
        return self.shares * self.price_per_share

    @property
    def total_cost(self) -> float:
        """Coste total incluyendo comisiones e impuestos."""
        return self.gross_amount + self.commissions + self.taxes

    @property
    def effective_price(self) -> float:
        """Precio efectivo por acción (con costes incluidos)."""
        if self.shares == 0:
            return 0.0
        return self.total_cost / self.shares


@dataclass
class PositionSummary:
    """
    Resumen calculado de la posición actual de un activo.
    Se genera a partir del historial de transacciones; nunca se persiste.
    """
    asset:            Asset
    total_shares:     float           # Acciones en cartera ahora mismo
    avg_buy_price:    float           # Precio medio de compra efectivo
    total_invested:   float           # Dinero invertido (€)
    total_dividends:  float           # Dividendos cobrados (€)
    current_price:    Optional[float] # Precio de mercado actual (None si no disponible)

    @property
    def current_value(self) -> Optional[float]:
        if self.current_price is None:
            return None
        return self.total_shares * self.current_price

    @property
    def unrealized_pnl(self) -> Optional[float]:
        """Ganancia/pérdida latente (no realizada)."""
        if self.current_value is None:
            return None
        return self.current_value - self.total_invested

    @property
    def unrealized_pnl_pct(self) -> Optional[float]:
        """Rentabilidad latente en %."""
        if self.unrealized_pnl is None or self.total_invested == 0:
            return None
        return (self.unrealized_pnl / self.total_invested) * 100