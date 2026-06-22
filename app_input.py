"""
app_input.py — Aplicación para introducir transacciones.

Ejecutar desde la carpeta portfolio_manager/:
    python app_input.py
"""

import sys
from datetime import date, datetime
from typing import Optional

import yfinance as yf
from PyQt6.QtCore import Qt, QDate
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLabel, QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView,
    QDialog, QDialogButtonBox, QMessageBox, QFrame, QSizePolicy,
)

from database import Database
from models import Asset, AssetType, Transaction, TransactionType


# ---------------------------------------------------------------------------
# Paleta de colores
# ---------------------------------------------------------------------------
COLOR_BG        = "#1e1e2e"
COLOR_SURFACE   = "#2a2a3e"
COLOR_BORDER    = "#3a3a5c"
COLOR_ACCENT    = "#7c6af7"
COLOR_TEXT      = "#cdd6f4"
COLOR_SUBTEXT   = "#6c7086"
COLOR_GREEN     = "#a6e3a1"
COLOR_RED       = "#f38ba8"
COLOR_YELLOW    = "#f9e2af"

STYLESHEET = f"""
QMainWindow, QDialog {{
    background-color: {COLOR_BG};
}}
QWidget {{
    background-color: {COLOR_BG};
    color: {COLOR_TEXT};
    font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
    font-size: 13px;
}}
QLabel {{
    color: {COLOR_TEXT};
}}
QLabel#title {{
    font-size: 22px;
    font-weight: bold;
    color: {COLOR_ACCENT};
}}
QLabel#section {{
    font-size: 11px;
    font-weight: bold;
    color: {COLOR_SUBTEXT};
    letter-spacing: 1px;
}}
QLineEdit, QComboBox, QDateEdit, QDoubleSpinBox {{
    background-color: {COLOR_SURFACE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    padding: 6px 10px;
    color: {COLOR_TEXT};
    min-height: 28px;
}}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDoubleSpinBox:focus {{
    border: 1px solid {COLOR_ACCENT};
}}
QComboBox::drop-down {{
    border: none;
    padding-right: 8px;
}}
QComboBox QAbstractItemView {{
    background-color: {COLOR_SURFACE};
    border: 1px solid {COLOR_BORDER};
    selection-background-color: {COLOR_ACCENT};
    color: {COLOR_TEXT};
}}
QPushButton {{
    background-color: {COLOR_ACCENT};
    color: white;
    border: none;
    border-radius: 6px;
    padding: 8px 20px;
    font-weight: bold;
}}
QPushButton:hover {{
    background-color: #9b8cff;
}}
QPushButton:pressed {{
    background-color: #5a4fd6;
}}
QPushButton#secondary {{
    background-color: {COLOR_SURFACE};
    color: {COLOR_TEXT};
    border: 1px solid {COLOR_BORDER};
}}
QPushButton#secondary:hover {{
    border-color: {COLOR_ACCENT};
    color: {COLOR_ACCENT};
}}
QPushButton#danger {{
    background-color: transparent;
    color: {COLOR_RED};
    border: 1px solid {COLOR_RED};
}}
QPushButton#danger:hover {{
    background-color: {COLOR_RED};
    color: white;
}}
QTableWidget {{
    background-color: {COLOR_SURFACE};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    gridline-color: {COLOR_BORDER};
    outline: none;
}}
QTableWidget::item {{
    padding: 8px 12px;
    border: none;
}}
QTableWidget::item:selected {{
    background-color: {COLOR_ACCENT}33;
    color: {COLOR_TEXT};
}}
QHeaderView::section {{
    background-color: {COLOR_BG};
    color: {COLOR_SUBTEXT};
    border: none;
    border-bottom: 1px solid {COLOR_BORDER};
    padding: 8px 12px;
    font-size: 11px;
    font-weight: bold;
    letter-spacing: 1px;
}}
QFrame#separator {{
    background-color: {COLOR_BORDER};
    max-height: 1px;
}}
QScrollBar:vertical {{
    background: {COLOR_BG};
    width: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: {COLOR_BORDER};
    border-radius: 4px;
    min-height: 20px;
}}
QMessageBox {{
    background-color: {COLOR_BG};
}}
"""


# ---------------------------------------------------------------------------
# Diálogo: nuevo activo (cuando el ticker no existe en BD)
# ---------------------------------------------------------------------------

class NewAssetDialog(QDialog):
    """
    Se abre cuando el nombre introducido no coincide con ningún activo de la BD.
    El usuario escribe el nombre que quiere darle, introduce el ticker (símbolo
    bursátil) y el tipo. Si el ticker es válido, yfinance rellena los datos
    automáticamente como sugerencia.
    """

    def __init__(self, name_hint: str, parent=None):
        """
        name_hint: el texto que escribió el usuario en el campo "Activo".
        Lo usamos como sugerencia para el nombre, pero puede cambiarlo.
        """
        super().__init__(parent)
        self.setWindowTitle("Nuevo activo")
        self.setMinimumWidth(440)
        self.name_hint = name_hint
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)

        # Cabecera
        title = QLabel("Registrar nuevo activo")
        title.setObjectName("title")
        layout.addWidget(title)

        info = QLabel(
            f"No encontré «{self.name_hint}» en tu base de datos.\n"
            "Introduce el ticker (símbolo bursátil) y pulsa Buscar para autocompletar,"
            " o rellena los datos manualmente."
        )
        info.setStyleSheet(f"color: {COLOR_SUBTEXT}; font-size: 12px;")
        info.setWordWrap(True)
        layout.addWidget(info)

        sep = QFrame(); sep.setObjectName("separator")
        layout.addWidget(sep)

        # Formulario
        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Fila del ticker con botón Buscar inline
        ticker_row = QHBoxLayout()
        self.ticker_edit = QLineEdit()
        self.ticker_edit.setPlaceholderText("Ej: AAPL, BTC-EUR, IWDA.AS")
        self.search_btn = QPushButton("Buscar")
        self.search_btn.setObjectName("secondary")
        self.search_btn.setFixedWidth(80)
        self.search_btn.clicked.connect(self._search_yfinance)
        ticker_row.addWidget(self.ticker_edit)
        ticker_row.addWidget(self.search_btn)

        self.name_edit = QLineEdit()
        self.name_edit.setText(self.name_hint)   # sugerencia inicial
        self.name_edit.setPlaceholderText("Nombre completo del activo")

        self.type_combo = QComboBox()
        for at in AssetType:
            self.type_combo.addItem(at.label(), at)

        form.addRow("Ticker:", ticker_row)
        form.addRow("Nombre:", self.name_edit)
        form.addRow("Tipo:", self.type_combo)
        layout.addLayout(form)

        # Estado de la búsqueda
        self.status_label = QLabel("Introduce el ticker y pulsa Buscar.")
        self.status_label.setStyleSheet(f"color: {COLOR_SUBTEXT}; font-size: 12px;")
        layout.addWidget(self.status_label)

        # Botones Aceptar / Cancelar
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _search_yfinance(self):
        """Consulta yfinance con el ticker introducido y rellena nombre y tipo."""
        ticker = self.ticker_edit.text().strip().upper()
        if not ticker:
            QMessageBox.warning(self, "Ticker vacío", "Escribe el ticker antes de buscar.")
            return

        self.status_label.setText("Buscando en Yahoo Finance…")
        self.status_label.setStyleSheet(f"color: {COLOR_YELLOW}; font-size: 12px;")
        QApplication.processEvents()   # fuerza el redibujado para que el mensaje aparezca

        try:
            info = yf.Ticker(ticker).info
            long_name  = info.get("longName") or info.get("shortName") or ""
            quote_type = info.get("quoteType", "").lower()

            if long_name:
                self.name_edit.setText(long_name)

            type_map = {
                "equity":         AssetType.STOCK,
                "etf":            AssetType.ETF,
                "cryptocurrency": AssetType.CRYPTO,
                "bond":           AssetType.BOND,
                "mutualfund":     AssetType.ETF,
            }
            asset_type = type_map.get(quote_type)
            if asset_type:
                idx = self.type_combo.findData(asset_type)
                if idx >= 0:
                    self.type_combo.setCurrentIndex(idx)

            if long_name:
                self.status_label.setText("✅ Datos encontrados. Revisa y confirma.")
                self.status_label.setStyleSheet(f"color: {COLOR_GREEN}; font-size: 12px;")
            else:
                self.status_label.setText("⚠️ Ticker no reconocido. Rellena el nombre manualmente.")
                self.status_label.setStyleSheet(f"color: {COLOR_YELLOW}; font-size: 12px;")

        except Exception:
            self.status_label.setText("⚠️ Sin conexión. Rellena los datos manualmente.")
            self.status_label.setStyleSheet(f"color: {COLOR_YELLOW}; font-size: 12px;")

    def _validate_and_accept(self):
        if not self.ticker_edit.text().strip():
            QMessageBox.warning(self, "Campo vacío", "El ticker es obligatorio.")
            return
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "Campo vacío", "El nombre del activo es obligatorio.")
            return
        self.accept()

    def get_asset(self) -> Asset:
        """Devuelve el Asset con los datos introducidos (sin id todavía)."""
        return Asset(
            id=None,
            ticker=self.ticker_edit.text().strip().upper(),
            name=self.name_edit.text().strip(),
            type=self.type_combo.currentData(),
            currency="EUR",
        )


# ---------------------------------------------------------------------------
# Diálogo: detalle de una transacción
# ---------------------------------------------------------------------------

class TransactionDetailDialog(QDialog):
    """Muestra todos los campos de una transacción en modo lectura."""

    def __init__(self, tx: Transaction, asset_name: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Detalle de transacción")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel(f"{asset_name}  ·  {tx.type.label()}")
        title.setObjectName("title")
        layout.addWidget(title)

        sep = QFrame(); sep.setObjectName("separator")
        layout.addWidget(sep)

        form = QFormLayout()
        form.setSpacing(8)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        def row(label, value):
            v = QLabel(str(value))
            v.setStyleSheet(f"color: {COLOR_TEXT};")
            form.addRow(f"<span style='color:{COLOR_SUBTEXT}'>{label}</span>", v)

        row("Fecha",        tx.date.strftime("%d/%m/%Y"))
        row("Acciones",     f"{tx.shares:,.4f}")
        row("Precio/acc.",  f"{tx.price_per_share:,.4f} €")
        row("Importe bruto",f"{tx.gross_amount:,.2f} €")
        row("Comisiones",   f"{tx.commissions:,.2f} €")
        row("Impuestos",    f"{tx.taxes:,.2f} €")
        row("Coste total",  f"{tx.total_cost:,.2f} €")
        if tx.notes:
            row("Notas", tx.notes)

        layout.addLayout(form)

        btn = QPushButton("Cerrar")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn)


# ---------------------------------------------------------------------------
# Ventana principal
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.db = Database()
        self.setWindowTitle("Portfolio Manager — Transacciones")
        self.setMinimumSize(820, 680)

        self._editing_tx_id: Optional[int] = None   # None = modo inserción

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(20)

        self._build_header(root)
        self._build_form(root)
        self._build_separator(root)
        self._build_history(root)

        self._refresh_history()

    # ------------------------------------------------------------------
    # Construcción de la UI
    # ------------------------------------------------------------------

    def _build_header(self, parent_layout):
        title = QLabel("Nueva transacción")
        title.setObjectName("title")
        parent_layout.addWidget(title)

    def _build_form(self, parent_layout):
        """Formulario de entrada de datos."""
        form_frame = QWidget()
        grid = QHBoxLayout(form_frame)
        grid.setSpacing(20)
        grid.setContentsMargins(0, 0, 0, 0)

        # -- Columna izquierda --
        left = QFormLayout()
        left.setSpacing(10)
        left.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        from PyQt6.QtWidgets import QCompleter
        from PyQt6.QtCore import QStringListModel

        self.asset_edit = QLineEdit()
        self.asset_edit.setPlaceholderText("Ej: Apple, Bitcoin, MSCI World…")
        self.asset_edit.setMaximumWidth(280)

        # Autocompletado: se actualiza mientras el usuario escribe
        self._completer_model = QStringListModel()
        completer = QCompleter(self._completer_model, self.asset_edit)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.asset_edit.setCompleter(completer)
        self.asset_edit.textChanged.connect(self._update_completer)

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setMaximumWidth(200)
        self.date_edit.setDisplayFormat("dd/MM/yyyy")

        self.type_combo = QComboBox()
        for tt in TransactionType:
            self.type_combo.addItem(tt.label(), tt)
        self.type_combo.setMaximumWidth(200)
        self.type_combo.currentIndexChanged.connect(self._on_type_changed)

        left.addRow("Activo:", self.asset_edit)
        left.addRow("Fecha:", self.date_edit)
        left.addRow("Tipo:", self.type_combo)

        # -- Columna derecha --
        right = QFormLayout()
        right.setSpacing(10)
        right.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        def spinbox(decimals=2, max_val=999_999_999.0) -> QDoubleSpinBox:
            s = QDoubleSpinBox()
            s.setDecimals(decimals)
            s.setMaximum(max_val)
            s.setMaximumWidth(200)
            s.setGroupSeparatorShown(True)
            return s

        self.shares_spin      = spinbox(decimals=8)
        self.total_spin       = spinbox(decimals=2)   # importe total que introduce el usuario
        self.commissions_spin = spinbox(decimals=2)
        self.taxes_spin       = spinbox(decimals=2)

        # Etiqueta informativa: precio por acción calculado en tiempo real
        self.price_info = QLabel("—")
        self.price_info.setStyleSheet(f"color: {COLOR_SUBTEXT}; font-size: 12px; padding: 2px 0;")

        self.shares_label = QLabel("Nº acciones:")
        self.total_label  = QLabel("Importe total (€):")

        # Recalcular precio/acción cada vez que cambian acciones o importe
        self.shares_spin.valueChanged.connect(self._update_price_info)
        self.total_spin.valueChanged.connect(self._update_price_info)

        right.addRow(self.shares_label,    self.shares_spin)
        right.addRow(self.total_label,     self.total_spin)
        right.addRow("",                   self.price_info)
        right.addRow("Comisiones (€):",    self.commissions_spin)
        right.addRow("Impuestos (€):",     self.taxes_spin)

        self.notes_edit = QLineEdit()
        self.notes_edit.setPlaceholderText("Opcional")

        grid.addLayout(left)
        grid.addLayout(right)
        parent_layout.addWidget(form_frame)

        # Notas en fila aparte (ancho completo)
        notes_layout = QFormLayout()
        notes_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        notes_layout.addRow("Notas:", self.notes_edit)
        parent_layout.addLayout(notes_layout)

        # Botón guardar
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self.save_btn = QPushButton("  Guardar transacción")
        self.save_btn.setMinimumWidth(200)
        self.save_btn.clicked.connect(self._save_transaction)
        btn_row.addWidget(self.save_btn)
        parent_layout.addLayout(btn_row)

    def _build_separator(self, parent_layout):
        sep = QFrame(); sep.setObjectName("separator")
        parent_layout.addWidget(sep)
        lbl = QLabel("HISTORIAL RECIENTE")
        lbl.setObjectName("section")
        parent_layout.addWidget(lbl)

    def _build_history(self, parent_layout):
        """Tabla de historial resumido."""
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["Fecha", "Activo", "Tipo", "Importe", "", ""])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for col, w in {4: 75, 5: 85}.items():
            self.table.horizontalHeader().setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(col, w)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.setShowGrid(False)
        parent_layout.addWidget(self.table)

    # ------------------------------------------------------------------
    # Lógica de la UI
    # ------------------------------------------------------------------

    def _on_type_changed(self):
        """Adapta las etiquetas y campos habilitados según el tipo de transacción."""
        tx_type: TransactionType = self.type_combo.currentData()

        # Primero habilitamos todo y luego desactivamos lo que no aplique
        for w in (self.shares_spin, self.total_spin,
                  self.commissions_spin, self.taxes_spin):
            w.setEnabled(True)

        if tx_type in (TransactionType.BUY, TransactionType.SELL):
            self.shares_label.setText("Nº acciones:")
            self.total_label.setText("Importe total (€):")
            self.commissions_spin.setEnabled(True)
            self.taxes_spin.setEnabled(False)
            self.taxes_spin.setValue(0)

        elif tx_type == TransactionType.DIVIDEND:
            # Para dividendos: el usuario mete el bruto percibido y los impuestos retenidos.
            # No se introduce nº de acciones ni importe por acción: son irrelevantes para
            # el registro contable (lo que importa es cuánto entró y cuánto retuvieron).
            self.shares_label.setText("Nº acciones (opcional):")
            self.total_label.setText("Importe bruto cobrado (€):")
            self.commissions_spin.setEnabled(False)
            self.commissions_spin.setValue(0)
            self.taxes_spin.setEnabled(True)

        elif tx_type == TransactionType.SPLIT:
            self.shares_label.setText("Ratio del split (Ej: 4 = 4:1):")
            self.total_label.setText("(no aplica)")
            self.total_spin.setEnabled(False)
            self.total_spin.setValue(0)
            self.commissions_spin.setEnabled(False)
            self.commissions_spin.setValue(0)
            self.taxes_spin.setEnabled(False)
            self.taxes_spin.setValue(0)

        elif tx_type == TransactionType.FEE:
            self.shares_label.setText("(no aplica)")
            self.total_label.setText("(no aplica)")
            self.shares_spin.setEnabled(False)
            self.shares_spin.setValue(0)
            self.total_spin.setEnabled(False)
            self.total_spin.setValue(0)
            self.commissions_spin.setEnabled(True)
            self.taxes_spin.setEnabled(False)
            self.taxes_spin.setValue(0)

        self._update_price_info()

    def _update_price_info(self):
        """Muestra el precio por acción calculado en tiempo real bajo el campo de importe."""
        tx_type: TransactionType = self.type_combo.currentData()
        shares = self.shares_spin.value()
        total  = self.total_spin.value()

        if tx_type == TransactionType.DIVIDEND:
            # En dividendos no tiene sentido mostrar precio/acción
            self.price_info.setText("")
            return

        if tx_type == TransactionType.SPLIT or tx_type == TransactionType.FEE:
            self.price_info.setText("")
            return

        if shares > 0 and total > 0:
            price_per_share = total / shares
            self.price_info.setText(f"→  {price_per_share:,.4f} € / acción")
            self.price_info.setStyleSheet(f"color: {COLOR_ACCENT}; font-size: 12px; padding: 2px 0;")
        else:
            self.price_info.setText("—")
            self.price_info.setStyleSheet(f"color: {COLOR_SUBTEXT}; font-size: 12px; padding: 2px 0;")

    def _update_completer(self, text: str):
        """Actualiza las sugerencias del autocompletado según lo que escribe el usuario."""
        if len(text) < 2:
            self._completer_model.setStringList([])
            return
        matches = self.db.search_assets_by_name(text)
        # Mostramos "Nombre (TICKER)" para que sea inequívoco
        suggestions = [f"{a.name} ({a.ticker})" for a in matches]
        self._completer_model.setStringList(suggestions)

    def _resolve_asset(self, query: str):
        """
        Busca el activo que mejor coincide con el texto introducido.

        Orden de búsqueda:
          1. Coincidencia exacta de nombre (ignorando mayúsculas)
          2. Coincidencia exacta de ticker
          3. El usuario eligió una sugerencia del autocompletado → extraemos el ticker
          4. Coincidencia parcial única → la usamos directamente
          5. Varias coincidencias → pedimos que sea más específico
          6. Sin coincidencias → abrimos el diálogo de nuevo activo

        Devuelve el Asset guardado, o None si el usuario cancela.
        """
        query = query.strip()

        # Caso: el usuario seleccionó una sugerencia del tipo "Apple Inc. (AAPL)"
        if "(" in query and query.endswith(")"):
            ticker_candidate = query[query.rfind("(") + 1 : -1].strip()
            asset = self.db.get_asset_by_ticker(ticker_candidate)
            if asset:
                return asset

        # Búsqueda por nombre o ticker
        matches = self.db.search_assets_by_name(query)

        # Coincidencia exacta de nombre o ticker (prioridad máxima)
        exact = [
            a for a in matches
            if a.name.lower() == query.lower() or a.ticker.lower() == query.lower()
        ]
        if exact:
            return exact[0]

        # Una sola coincidencia parcial → usar sin preguntar
        if len(matches) == 1:
            return matches[0]

        # Varias coincidencias parciales → pedir más detalle
        if len(matches) > 1:
            names = "\n".join(f"  • {a.name} ({a.ticker})" for a in matches[:6])
            QMessageBox.information(
                self, "Varios resultados",
                f"Encontré varios activos que coinciden con «{query}»:\n\n{names}\n\n"
                "Sé más específico o elige una opción del desplegable."
            )
            return None

        # Sin coincidencias → crear activo nuevo
        dialog = NewAssetDialog(name_hint=query, parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return self.db.add_asset(dialog.get_asset())

    def _save_transaction(self):
        query = self.asset_edit.text().strip()
        if not query:
            QMessageBox.warning(self, "Campo vacío", "Introduce el nombre del activo.")
            return

        asset = self._resolve_asset(query)
        if asset is None:
            return  # usuario canceló o hay ambigüedad

        tx_type: TransactionType = self.type_combo.currentData()
        qdate = self.date_edit.date()
        tx_date = date(qdate.year(), qdate.month(), qdate.day())

        shares      = self.shares_spin.value()
        total       = self.total_spin.value()
        commissions = self.commissions_spin.value()
        taxes       = self.taxes_spin.value()

        # Calcular price_per_share según el tipo de operación
        if tx_type in (TransactionType.BUY, TransactionType.SELL):
            if shares <= 0:
                QMessageBox.warning(self, "Datos inválidos", "El número de acciones debe ser mayor que 0.")
                return
            if total <= 0:
                QMessageBox.warning(self, "Datos inválidos", "El importe total debe ser mayor que 0.")
                return
            # El importe total ya incluye comisiones: el precio neto por acción es (total - comisiones) / shares
            price_per_share = (total - commissions) / shares

        elif tx_type == TransactionType.DIVIDEND:
            # Guardamos el bruto en price_per_share (con shares=1 si el usuario no lo indicó)
            # Así total_cost = bruto, y taxes = retención.
            # Si el usuario introdujo acciones, calculamos el dividendo por acción.
            if shares > 0 and total > 0:
                price_per_share = total / shares
            elif total > 0:
                shares = 1.0
                price_per_share = total
            else:
                QMessageBox.warning(self, "Datos inválidos", "Introduce el importe bruto del dividendo.")
                return

        elif tx_type == TransactionType.SPLIT:
            if shares <= 0:
                QMessageBox.warning(self, "Datos inválidos", "Introduce el ratio del split (ej: 4 para un split 4:1).")
                return
            price_per_share = 0.0   # no aplica en splits

        elif tx_type == TransactionType.FEE:
            if commissions <= 0:
                QMessageBox.warning(self, "Datos inválidos", "Introduce el importe de la comisión/cargo.")
                return
            shares = 0.0
            price_per_share = 0.0

        else:
            price_per_share = 0.0

        tx = Transaction(
            id=self._editing_tx_id,   # None si es inserción, int si es edición
            asset_id=asset.id,
            date=tx_date,
            type=tx_type,
            shares=shares,
            price_per_share=price_per_share,
            commissions=commissions,
            taxes=taxes,
            notes=self.notes_edit.text().strip(),
        )

        if self._editing_tx_id is None:
            self.db.add_transaction(tx)
            msg = f"✅ Guardado ({asset.ticker})"
        else:
            self.db.update_transaction(tx)
            msg = f"✅ Actualizado ({asset.ticker})"

        self._cancel_edit()          # resetea formulario y modo
        self._refresh_history()

        from PyQt6.QtCore import QTimer
        self.setWindowTitle(f"Portfolio Manager — {msg}")
        QTimer.singleShot(2000, lambda: self.setWindowTitle("Portfolio Manager — Transacciones"))

    def _reset_form(self):
        self.asset_edit.clear()
        self.date_edit.setDate(QDate.currentDate())
        self.type_combo.setCurrentIndex(0)
        self.shares_spin.setValue(0)
        self.total_spin.setValue(0)
        self.commissions_spin.setValue(0)
        self.taxes_spin.setValue(0)
        self.notes_edit.clear()
        self._on_type_changed()

    # ------------------------------------------------------------------
    # Historial
    # ------------------------------------------------------------------

    def _refresh_history(self):
        """Recarga las últimas 50 transacciones en la tabla."""
        all_txs = self.db.get_all_transactions()
        recent  = list(reversed(all_txs))[:50]
        assets  = {a.id: a for a in self.db.get_all_assets()}

        self.table.setRowCount(len(recent))
        self._tx_map = {}  # row → Transaction (para el botón Ver)

        for row, tx in enumerate(recent):
            self._tx_map[row] = tx
            asset = assets.get(tx.asset_id)
            asset_name = asset.name if asset else "—"
            asset_ticker = asset.ticker if asset else "?"

            # Fecha
            self._cell(row, 0, tx.date.strftime("%d/%m/%Y"), align="center")

            # Activo
            self._cell(row, 1, f"{asset_ticker}  ·  {asset_name}")

            # Tipo con color
            type_item = QTableWidgetItem(tx.type.label())
            type_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            color = {
                TransactionType.BUY:      COLOR_GREEN,
                TransactionType.SELL:     COLOR_RED,
                TransactionType.DIVIDEND: COLOR_YELLOW,
                TransactionType.SPLIT:    COLOR_ACCENT,
                TransactionType.FEE:      COLOR_SUBTEXT,
            }.get(tx.type, COLOR_TEXT)
            type_item.setForeground(QColor(color))
            self.table.setItem(row, 2, type_item)

            # Importe
            self._cell(row, 3, f"{tx.total_cost:,.2f} €", align="right")

            # Botones de acción
            btn_ver = QPushButton("Ver")
            btn_ver.setObjectName("secondary")
            btn_ver.setFixedWidth(65)
            btn_ver.clicked.connect(lambda _, r=row: self._show_detail(r))
            self.table.setCellWidget(row, 4, btn_ver)

            btn_edit = QPushButton("✏ Editar")
            btn_edit.setObjectName("secondary")
            btn_edit.clicked.connect(lambda _, r=row: self._edit_transaction(r))

            btn_del = QPushButton("🗑 Borrar")
            btn_del.setObjectName("danger")
            btn_del.clicked.connect(lambda _, r=row: self._delete_transaction(r))

            # Los dos últimos botones van en un widget contenedor para que quepan
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(2, 2, 2, 2)
            action_layout.setSpacing(4)
            action_layout.addWidget(btn_edit)
            action_layout.addWidget(btn_del)
            self.table.setCellWidget(row, 5, action_widget)

            self.table.setRowHeight(row, 40)

    def _cell(self, row, col, text, align="left"):
        item = QTableWidgetItem(text)
        flags = Qt.AlignmentFlag.AlignVCenter
        if align == "center":
            flags |= Qt.AlignmentFlag.AlignHCenter
        elif align == "right":
            flags |= Qt.AlignmentFlag.AlignRight
        else:
            flags |= Qt.AlignmentFlag.AlignLeft
        item.setTextAlignment(flags)
        self.table.setItem(row, col, item)

    def _show_detail(self, row: int):
        tx    = self._tx_map[row]
        asset = self.db.get_asset(tx.asset_id)
        name  = asset.name if asset else "Desconocido"
        dialog = TransactionDetailDialog(tx, name, parent=self)
        dialog.exec()

    def _edit_transaction(self, row: int):
        """
        Rellena el formulario principal con los datos de la transacción
        seleccionada y cambia el modo a 'edición' (el botón Guardar
        actualiza en lugar de insertar).
        """
        tx    = self._tx_map[row]
        asset = self.db.get_asset(tx.asset_id)
        if not asset:
            return

        # Guardar referencia a la transacción que estamos editando
        self._editing_tx_id = tx.id

        # Rellenar campos de identificación
        self.asset_edit.setText(f"{asset.name} ({asset.ticker})")

        qdate = QDate(tx.date.year, tx.date.month, tx.date.day)
        self.date_edit.setDate(qdate)

        # Seleccionar el tipo correcto en el combo
        idx = self.type_combo.findData(tx.type)
        if idx >= 0:
            self.type_combo.setCurrentIndex(idx)
        self._on_type_changed()   # adapta etiquetas y campos habilitados

        # Rellenar importes: reconstruimos el "importe total" que el usuario
        # habría introducido originalmente (shares × price + commissions)
        self.shares_spin.setValue(tx.shares)
        self.commissions_spin.setValue(tx.commissions)
        self.taxes_spin.setValue(tx.taxes)
        self.notes_edit.setText(tx.notes)

        if tx.type in (TransactionType.BUY, TransactionType.SELL):
            # total = precio neto × acciones + comisiones
            total = tx.price_per_share * tx.shares + tx.commissions
            self.total_spin.setValue(total)
        elif tx.type == TransactionType.DIVIDEND:
            # total = importe bruto (price_per_share × shares)
            self.total_spin.setValue(tx.gross_amount)
        else:
            self.total_spin.setValue(0)

        # Cambiar el formulario a modo edición
        self.save_btn.setText("  Guardar cambios")
        self.save_btn.setStyleSheet(f"background-color: #e8a400; color: white; font-weight: bold;")

        # Añadir botón Cancelar edición si no existe ya
        if not hasattr(self, "_cancel_btn"):
            self._cancel_btn = QPushButton("Cancelar")
            self._cancel_btn.setObjectName("secondary")
            self._cancel_btn.clicked.connect(self._cancel_edit)
            # Insertarlo junto al botón guardar
            btn_row = self.save_btn.parent().layout()
            if btn_row:
                btn_row.insertWidget(1, self._cancel_btn)
        self._cancel_btn.setVisible(True)

        # Scroll hacia arriba para que el usuario vea el formulario
        self.centralWidget().layout().itemAt(0).widget()

    def _cancel_edit(self):
        """Descarta la edición en curso y vuelve al modo inserción normal."""
        self._editing_tx_id = None
        self._reset_form()
        self.save_btn.setText("  Guardar transacción")
        self.save_btn.setStyleSheet("")
        if hasattr(self, "_cancel_btn"):
            self._cancel_btn.setVisible(False)

    def _delete_transaction(self, row: int):
        """Pide confirmación y elimina la transacción seleccionada."""
        tx    = self._tx_map[row]
        asset = self.db.get_asset(tx.asset_id)
        nombre = asset.name if asset else "activo desconocido"

        resp = QMessageBox.question(
            self,
            "Confirmar eliminación",
            f"¿Eliminar la transacción de {tx.type.label().lower()} "
            f"de {nombre} del {tx.date.strftime('%d/%m/%Y')} "
            f"por {tx.total_cost:,.2f} €?\n\nEsta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.db.delete_transaction(tx.id)
            self._refresh_history()


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()