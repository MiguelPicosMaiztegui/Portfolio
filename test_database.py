"""
test_database.py — Prueba rápida de la capa de datos.
Ejecutar desde la carpeta portfolio_manager/:
    python test_database.py
"""

from datetime import date
from database import Database
from models import Asset, AssetType, Transaction, TransactionType


def main():
    # Usamos BD en memoria para no ensuciar datos reales
    db = Database(":memory:")
    print("✅ Base de datos creada\n")

    # -- Activos ----------------------------------------------------------
    apple = db.add_asset(Asset(None, "AAPL", "Apple Inc.", AssetType.STOCK))
    btc   = db.add_asset(Asset(None, "BTC",  "Bitcoin",   AssetType.CRYPTO))
    msci  = db.add_asset(Asset(None, "IWDA", "iShares MSCI World ETF", AssetType.ETF))
    print(f"Activos registrados: {apple}, {btc}, {msci}")

    # -- Transacciones ----------------------------------------------------
    # Compra de 10 acciones de Apple a 150 € con 5 € de comisión
    tx1 = db.add_transaction(Transaction(
        id=None, asset_id=apple.id,
        date=date(2024, 1, 15),
        type=TransactionType.BUY,
        shares=10, price_per_share=150.0,
        commissions=5.0, taxes=0.0,
        notes="Primera compra AAPL",
    ))

    # Compra adicional de 5 acciones a 160 €
    tx2 = db.add_transaction(Transaction(
        id=None, asset_id=apple.id,
        date=date(2024, 3, 10),
        type=TransactionType.BUY,
        shares=5, price_per_share=160.0,
        commissions=5.0, taxes=0.0,
    ))

    # Dividendo cobrado de Apple
    db.add_transaction(Transaction(
        id=None, asset_id=apple.id,
        date=date(2024, 5, 1),
        type=TransactionType.DIVIDEND,
        shares=15, price_per_share=0.25,   # 0.25 € por acción
        commissions=0.0, taxes=3.75 * 0.19,  # retención 19%
    ))

    print(f"\nTransacciones añadidas: tx1 (id={tx1.id}), tx2 (id={tx2.id})")
    print(f"  tx1 coste total: {tx1.total_cost:.2f} €")
    print(f"  tx2 coste total: {tx2.total_cost:.2f} €")

    # -- Precio de mercado ------------------------------------------------
    db.upsert_price(apple.id, 178.50)

    # -- Posición calculada -----------------------------------------------
    pos = db.get_position_summary(apple.id)
    print(f"\n📊 Posición AAPL:")
    print(f"  Acciones en cartera : {pos.total_shares}")
    print(f"  Precio medio compra : {pos.avg_buy_price:.4f} €")
    print(f"  Total invertido     : {pos.total_invested:.2f} €")
    print(f"  Dividendos cobrados : {pos.total_dividends:.2f} €")
    print(f"  Precio actual       : {pos.current_price:.2f} €")
    print(f"  Valor actual        : {pos.current_value:.2f} €")
    pnl = pos.unrealized_pnl
    pct = pos.unrealized_pnl_pct
    signo = "+" if pnl >= 0 else ""
    print(f"  P&L latente         : {signo}{pnl:.2f} € ({signo}{pct:.2f}%)")

    # -- Listado de todas las posiciones ----------------------------------
    db.upsert_price(btc.id, 58000.0)
    db.add_transaction(Transaction(
        None, btc.id, date(2024, 2, 1), TransactionType.BUY,
        0.05, 45000.0, 2.0, 0.0,
    ))
    todas = db.get_all_positions()
    print(f"\n📋 Activos en cartera: {len(todas)}")
    for p in todas:
        print(f"  {p.asset.ticker:<6}  acciones={p.total_shares}  invertido={p.total_invested:.2f} €")

    # -- Actualización y borrado ------------------------------------------
    tx1_reload = db.get_transaction(tx1.id)
    tx1_reload.notes = "Compra revisada"
    db.update_transaction(tx1_reload)

    db.delete_transaction(tx2.id)
    restantes = db.get_transactions_by_asset(apple.id)
    print(f"\nTransacciones AAPL tras borrar tx2: {len(restantes)}")

    print("\n✅ Todas las pruebas pasaron correctamente.")


if __name__ == "__main__":
    main()