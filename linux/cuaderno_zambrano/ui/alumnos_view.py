from __future__ import annotations

from datetime import date, datetime
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import csv_parser
from ..database import DatabaseManager
from ..models import Alumno
from .dialogs import AlumnoDetalleDialog, ObservacionDialog


class AlumnosView(QWidget):
    def __init__(
        self,
        db: DatabaseManager,
        on_toast: Callable[[str], None],
        get_fecha_activa: Callable[[], date],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.on_toast = on_toast
        self.get_fecha_activa = get_fecha_activa
        self.unidad_seleccionada: str = ""

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(16, 12, 16, 12)
        main_lay.setSpacing(10)

        # Cabecera buscador y chips de unidad
        hdr_card = QFrame()
        hdr_card.setProperty("class", "card")
        hdr_lay = QVBoxLayout(hdr_card)
        hdr_lay.setContentsMargins(14, 10, 14, 10)
        hdr_lay.setSpacing(8)

        search_row = QHBoxLayout()
        self.txt_buscar = QLineEdit()
        self.txt_buscar.setPlaceholderText("🔍 Buscar alumno por nombre o unidad...")
        self.txt_buscar.textChanged.connect(lambda: self._recargar_lista())
        btn_clear = QPushButton("Limpiar")
        btn_clear.clicked.connect(lambda: self.txt_buscar.setText(""))
        search_row.addWidget(self.txt_buscar, 1)
        search_row.addWidget(btn_clear)
        hdr_lay.addLayout(search_row)

        lbl_u = QLabel("<b>Unidad / Clase:</b>")
        lbl_u.setStyleSheet("font-size:12px; color:#64748B;")
        hdr_lay.addWidget(lbl_u)

        self.chips_scroll = QScrollArea()
        self.chips_scroll.setWidgetResizable(True)
        self.chips_scroll.setMaximumHeight(52)
        self.chips_container = QWidget()
        self.chips_layout = QHBoxLayout(self.chips_container)
        self.chips_layout.setContentsMargins(0, 0, 0, 0)
        self.chips_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.chips_scroll.setWidget(self.chips_container)
        hdr_lay.addWidget(self.chips_scroll)

        main_lay.addWidget(hdr_card)

        # Barra de subtítulo
        sub_row = QHBoxLayout()
        self.lbl_subtitulo = QLabel()
        self.lbl_subtitulo.setStyleSheet("font-weight:700; color:#1565C0;")
        self.lbl_conteo = QLabel()
        self.lbl_conteo.setStyleSheet(
            "background:#E3F2FD; color:#0D47A1; border-radius:8px; padding:4px 10px; font-weight:700; font-size:12px;"
        )
        sub_row.addWidget(self.lbl_subtitulo)
        sub_row.addStretch()
        sub_row.addWidget(self.lbl_conteo)
        main_lay.addLayout(sub_row)

        # Lista de tarjetas de alumnos
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_layout.setSpacing(8)
        self.scroll.setWidget(self.list_container)
        main_lay.addWidget(self.scroll, 1)

        self.refresh()

    def navegar_a_grupo(self, grupo_clase: str):
        norm = csv_parser.normalizar_unidad(grupo_clase).lower()
        unidades = self.db.get_todas_unidades()
        encontrada = next(
            (
                u for u in unidades
                if csv_parser.normalizar_unidad(u).lower() == norm
                or grupo_clase.lower() in u.lower()
            ),
            "",
        )
        self.unidad_seleccionada = encontrada
        self.refresh()

    def refresh(self):
        self._reconstruir_chips()
        self._recargar_lista()

    def _reconstruir_chips(self):
        while self.chips_layout.count():
            it = self.chips_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        unidades = self.db.get_todas_unidades()
        total_alumnos = len(self.db.get_alumnos())

        btn_todas = QPushButton(f"Todas ({total_alumnos})")
        btn_todas.setProperty("class", "chipBtn")
        btn_todas.setProperty("selected", "true" if not self.unidad_seleccionada else "false")
        btn_todas.clicked.connect(lambda: self._seleccionar_unidad(""))
        self.chips_layout.addWidget(btn_todas)

        for u in unidades:
            btn = QPushButton(u)
            btn.setProperty("class", "chipBtn")
            btn.setProperty("selected", "true" if self.unidad_seleccionada == u else "false")
            btn.clicked.connect(lambda _=False, unit=u: self._seleccionar_unidad(unit))
            self.chips_layout.addWidget(btn)

        # Reaplicar estilos dinámicos de propiedades
        self.chips_container.style().unpolish(self.chips_container)
        self.chips_container.style().polish(self.chips_container)

    def _seleccionar_unidad(self, unidad: str):
        self.unidad_seleccionada = unidad
        self.refresh()

    def _recargar_lista(self):
        while self.list_layout.count():
            it = self.list_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        alumnos = self.db.get_alumnos(self.unidad_seleccionada, self.txt_buscar.text())
        self.lbl_subtitulo.setText(
            "Mostrando todo el alumnado"
            if not self.unidad_seleccionada
            else f"Alumnado de {self.unidad_seleccionada}"
        )
        self.lbl_conteo.setText(f"{len(alumnos)} alumnos")

        if not alumnos:
            card = QFrame()
            card.setProperty("class", "card")
            v = QVBoxLayout(card)
            v.setContentsMargins(24, 24, 24, 24)
            lbl = QLabel("No se encontraron alumnos con el filtro actual.")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl.setStyleSheet("color:#64748B;")
            v.addWidget(lbl)
            self.list_layout.addWidget(card)
            return

        fecha_iso = self.get_fecha_activa().isoformat()
        conteos = self.db.get_conteo_conductas_hoy_por_alumno(fecha_iso)

        for al in alumnos:
            pos, neg, obs = conteos.get(al.id, (0, 0, 0))
            self.list_layout.addWidget(self._crear_tarjeta_alumno(al, pos, neg, obs))

    def _crear_tarjeta_alumno(self, al: Alumno, pos_hoy: int, neg_hoy: int, obs_hoy: int) -> QFrame:
        card = QFrame()
        card.setProperty("class", "card")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(12)

        col_info = QVBoxLayout()
        btn_nombre = QPushButton(f"👤  {al.nombre_seneca}")
        btn_nombre.setStyleSheet(
            "text-align:left; background:transparent; font-size:14px; font-weight:700; padding:2px 0;"
        )
        btn_nombre.setToolTip("Abrir ficha completa e historial de conducta")
        btn_nombre.clicked.connect(lambda _=False, a=al: self._abrir_detalle(a))
        col_info.addWidget(btn_nombre)

        sub_parts = [f"Unidad: <b>{al.unidad}</b>"]
        if pos_hoy > 0:
            sub_parts.append(f"<span style='color:#2E7D32; font-weight:700;'>Hoy: +{pos_hoy} 😊</span>")
        if neg_hoy > 0:
            sub_parts.append(f"<span style='color:#C62828; font-weight:700;'>Hoy: -{neg_hoy} 😟</span>")
        if obs_hoy > 0:
            sub_parts.append(f"<span style='color:#1565C0; font-weight:700;'>{obs_hoy} nota(s) 📝</span>")

        lbl_sub = QLabel(" &nbsp;•&nbsp; ".join(sub_parts))
        lbl_sub.setStyleSheet("font-size:12px; color:#64748B;")
        col_info.addWidget(lbl_sub)
        row.addLayout(col_info, 1)

        btn_pos = QPushButton("😊 +1")
        btn_pos.setProperty("class", "tealBtn")
        btn_pos.setToolTip("Añadir carita positiva en la fecha actual")
        btn_pos.clicked.connect(lambda _=False, a=al: self._sumar_positivo(a))

        btn_neg = QPushButton("😟 -1")
        btn_neg.setProperty("class", "dangerBtn")
        btn_neg.setToolTip("Añadir carita negativa en la fecha actual")
        btn_neg.clicked.connect(lambda _=False, a=al: self._sumar_negativo(a))

        btn_nota = QPushButton("📝 Anotar")
        btn_nota.setProperty("class", "outlinedBtn")
        btn_nota.clicked.connect(lambda _=False, a=al: self._abrir_observacion(a))

        btn_ficha = QPushButton("Ficha")
        btn_ficha.clicked.connect(lambda _=False, a=al: self._abrir_detalle(a))

        row.addWidget(btn_pos)
        row.addWidget(btn_neg)
        row.addWidget(btn_nota)
        row.addWidget(btn_ficha)
        return card

    def _sumar_positivo(self, al: Alumno):
        fecha_iso = self.get_fecha_activa().isoformat()
        hora_str = datetime.now().strftime("%H:%M")
        self.db.agregar_registro_conducta(al.id, fecha_iso, hora_str, "POSITIVO", "Participación y actitud positiva")
        self._recargar_lista()
        self.on_toast(f"😊 +1 Positivo a {al.nombre_seneca}")

    def _sumar_negativo(self, al: Alumno):
        fecha_iso = self.get_fecha_activa().isoformat()
        hora_str = datetime.now().strftime("%H:%M")
        self.db.agregar_registro_conducta(al.id, fecha_iso, hora_str, "NEGATIVO", "Amonestación / Llamada de atención")
        self._recargar_lista()
        self.on_toast(f"😟 -1 Negativo a {al.nombre_seneca}")

    def _abrir_observacion(self, al: Alumno):
        dlg = ObservacionDialog(al, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            fecha_iso = self.get_fecha_activa().isoformat()
            hora_str = datetime.now().strftime("%H:%M")
            self.db.agregar_registro_conducta(al.id, fecha_iso, hora_str, "OBSERVACION", dlg.get_texto())
            self._recargar_lista()
            self.on_toast(f"Anotación guardada para {al.nombre_seneca}")

    def _abrir_detalle(self, al: Alumno):
        dlg = AlumnoDetalleDialog(self.db, al, on_changed=self._recargar_lista, parent=self)
        dlg.exec()
