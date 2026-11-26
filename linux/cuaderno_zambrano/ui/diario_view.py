from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QCalendarWidget,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import date_utils, exporters
from ..database import DatabaseManager
from ..models import DiarioClase
from .dialogs import EditClaseDialog


class DiarioView(QWidget):
    def __init__(
        self,
        db: DatabaseManager,
        on_toast: Callable[[str], None],
        on_ir_a_alumnos_unidad: Callable[[str], None],
        on_abrir_ajustes_horario: Callable[[], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.on_toast = on_toast
        self.on_ir_a_alumnos_unidad = on_ir_a_alumnos_unidad
        self.on_abrir_ajustes_horario = on_abrir_ajustes_horario
        self.fecha_actual: date = date.today()

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(16, 12, 16, 12)
        main_lay.setSpacing(12)

        # Barra de navegación de fecha
        nav_card = QFrame()
        nav_card.setProperty("class", "card")
        nav_lay = QVBoxLayout(nav_card)
        nav_lay.setContentsMargins(14, 10, 14, 10)

        top_row = QHBoxLayout()
        self.btn_prev = QPushButton("◀ Anterior")
        self.btn_prev.clicked.connect(self._dia_anterior)
        self.btn_fecha = QPushButton()
        self.btn_fecha.setStyleSheet("font-size: 15px; font-weight: 800; color: #1565C0; background: transparent;")
        self.btn_fecha.setToolTip("Abrir calendario")
        self.btn_fecha.clicked.connect(self._abrir_calendario)

        self.btn_hoy = QPushButton("Hoy")
        self.btn_hoy.setProperty("class", "outlinedBtn")
        self.btn_hoy.clicked.connect(self._ir_a_hoy)

        self.btn_next = QPushButton("Siguiente ▶")
        self.btn_next.clicked.connect(self._dia_siguiente)

        top_row.addWidget(self.btn_prev)
        top_row.addStretch()
        top_row.addWidget(self.btn_fecha)
        top_row.addWidget(self.btn_hoy)
        top_row.addStretch()
        top_row.addWidget(self.btn_next)
        nav_lay.addLayout(top_row)

        actions_row = QHBoxLayout()
        self.lbl_resumen_dia = QLabel()
        self.lbl_resumen_dia.setStyleSheet("color:#64748B; font-size:12px;")
        actions_row.addWidget(self.lbl_resumen_dia)
        actions_row.addStretch()

        btn_wsp = QPushButton("📋 Copiar / WhatsApp")
        btn_wsp.setProperty("class", "whatsappBtn")
        btn_wsp.clicked.connect(self._compartir_whatsapp)

        btn_pdf = QPushButton("📄 Exportar PDF Día")
        btn_pdf.setProperty("class", "primaryBtn")
        btn_pdf.clicked.connect(self._exportar_pdf)

        actions_row.addWidget(btn_wsp)
        actions_row.addWidget(btn_pdf)
        nav_lay.addLayout(actions_row)
        main_lay.addWidget(nav_card)

        # Lista de sesiones del día
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.cards_layout = QVBoxLayout(self.container)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.cards_layout.setSpacing(10)
        self.scroll.setWidget(self.container)
        main_lay.addWidget(self.scroll, 1)

        self.refresh()

    def set_fecha(self, nueva: date):
        self.fecha_actual = nueva
        self.refresh()

    def _dia_anterior(self):
        self.set_fecha(self.fecha_actual - timedelta(days=1))

    def _dia_siguiente(self):
        self.set_fecha(self.fecha_actual + timedelta(days=1))

    def _ir_a_hoy(self):
        self.set_fecha(date.today())

    def _ir_al_lunes(self):
        self.set_fecha(date_utils.siguiente_dia_lectivo(self.fecha_actual))

    def _abrir_calendario(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Seleccionar fecha")
        lay = QVBoxLayout(dlg)
        cal = QCalendarWidget()
        cal.setSelectedDate(QDate(self.fecha_actual.year, self.fecha_actual.month, self.fecha_actual.day))
        cal.activated.connect(lambda qd: (self.set_fecha(date(qd.year(), qd.month(), qd.day())), dlg.accept()))
        lay.addWidget(cal)
        btn_ok = QPushButton("Ir a la fecha seleccionada")
        btn_ok.setProperty("class", "primaryBtn")
        btn_ok.clicked.connect(
            lambda: (
                self.set_fecha(date(cal.selectedDate().year(), cal.selectedDate().month(), cal.selectedDate().day())),
                dlg.accept(),
            )
        )
        lay.addWidget(btn_ok)
        dlg.exec()

    def refresh(self):
        docente = self.db.get_docente_activo()
        self.btn_fecha.setText(f"📅  {date_utils.formato_fecha_larga(self.fecha_actual)}")
        es_finde = date_utils.es_fin_de_semana(self.fecha_actual)
        if not es_finde:
            self.db.sincronizar_dia_lectivo(self.fecha_actual, docente)

        while self.cards_layout.count():
            it = self.cards_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if es_finde:
            self.lbl_resumen_dia.setText("Fin de semana")
            card = QFrame()
            card.setProperty("class", "card")
            v = QVBoxLayout(card)
            v.setContentsMargins(30, 30, 30, 30)
            v.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl1 = QLabel("🌴 Fin de semana no lectivo")
            lbl1.setStyleSheet("font-size:18px; font-weight:800;")
            lbl2 = QLabel("Disfruta del descanso. Puedes saltar directamente al próximo día lectivo.")
            lbl2.setStyleSheet("color:#64748B;")
            btn_lunes = QPushButton("Ir al próximo día lectivo")
            btn_lunes.setProperty("class", "primaryBtn")
            btn_lunes.clicked.connect(self._ir_al_lunes)
            v.addWidget(lbl1, 0, Qt.AlignmentFlag.AlignCenter)
            v.addWidget(lbl2, 0, Qt.AlignmentFlag.AlignCenter)
            v.addSpacing(8)
            v.addWidget(btn_lunes, 0, Qt.AlignmentFlag.AlignCenter)
            self.cards_layout.addWidget(card)
            return

        clases = self.db.get_clases_por_fecha(self.fecha_actual.isoformat())
        completadas = sum(1 for c in clases if c.completada)
        self.lbl_resumen_dia.setText(f"{len(clases)} sesiones • {completadas} completadas")

        if not clases:
            card = QFrame()
            card.setProperty("class", "card")
            v = QVBoxLayout(card)
            v.setContentsMargins(30, 30, 30, 30)
            v.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl1 = QLabel(f"No hay clases configuradas para {docente or 'el docente activo'}")
            lbl1.setStyleSheet("font-size:16px; font-weight:700;")
            lbl2 = QLabel("Configura el horario semanal desde Ajustes o importa un archivo horario.csv (FET).")
            lbl2.setStyleSheet("color:#64748B;")
            btn_cfg = QPushButton("⚙ Abrir Ajustes de Horario")
            btn_cfg.setProperty("class", "primaryBtn")
            btn_cfg.clicked.connect(self.on_abrir_ajustes_horario)
            v.addWidget(lbl1, 0, Qt.AlignmentFlag.AlignCenter)
            v.addWidget(lbl2, 0, Qt.AlignmentFlag.AlignCenter)
            v.addSpacing(8)
            v.addWidget(btn_cfg, 0, Qt.AlignmentFlag.AlignCenter)
            self.cards_layout.addWidget(card)
            return

        for clase in clases:
            self.cards_layout.addWidget(self._crear_tarjeta_clase(clase))

    def _crear_tarjeta_clase(self, clase: DiarioClase) -> QFrame:
        card = QFrame()
        if clase.completada:
            card.setProperty("class", "cardCompleted")
        elif clase.actividad.strip():
            card.setProperty("class", "cardNote")
        else:
            card.setProperty("class", "card")

        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)

        hdr = QHBoxLayout()
        btn_check = QPushButton("✅ Realizada" if clase.completada else "⭕ Pendiente")
        btn_check.setProperty("class", "tealBtn" if clase.completada else "outlinedBtn")
        btn_check.clicked.connect(lambda _=False, c=clase: self._toggle_completada(c))

        lbl_hora = QLabel(f"<b>{clase.hora}</b>")
        lbl_hora.setStyleSheet("color:#1565C0; font-size:14px;")
        lbl_grupo = QLabel(f"<b>{clase.grupo}</b>")
        lbl_grupo.setStyleSheet("font-size:15px;")

        btn_alumnos = QPushButton("👥 Alumnado")
        btn_alumnos.clicked.connect(lambda _=False, g=clase.grupo: self.on_ir_a_alumnos_unidad(g))

        btn_edit = QPushButton("✏ Editar")
        btn_edit.setProperty("class", "primaryBtn")
        btn_edit.clicked.connect(lambda _=False, c=clase: self._editar_clase(c))

        hdr.addWidget(btn_check)
        hdr.addSpacing(6)
        hdr.addWidget(lbl_hora)
        hdr.addWidget(QLabel("|"))
        hdr.addWidget(lbl_grupo, 1)
        hdr.addWidget(btn_alumnos)
        hdr.addWidget(btn_edit)
        lay.addLayout(hdr)

        act_txt = clase.actividad.strip()
        lbl_act = QLabel(
            f"<b>Actividad:</b> {act_txt}" if act_txt else "<i>Sin actividad planificada (pulsa Editar)</i>"
        )
        lbl_act.setWordWrap(True)
        lay.addWidget(lbl_act)

        if clase.observaciones.strip():
            lbl_obs = QLabel(f"<span style='color:#C62828; font-weight:700;'>📌 Observaciones:</span> {clase.observaciones}")
            lbl_obs.setWordWrap(True)
            lay.addWidget(lbl_obs)

        return card

    def _toggle_completada(self, clase: DiarioClase):
        self.db.toggle_completada(clase.id, not clase.completada)
        self.refresh()

    def _editar_clase(self, clase: DiarioClase):
        dlg = EditClaseDialog(clase, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            act, obs = dlg.get_values()
            self.db.actualizar_actividad_y_observaciones(clase.id, act, obs)
            self.refresh()
            self.on_toast("Planificación actualizada correctamente")

    def _compartir_whatsapp(self):
        clases = self.db.get_clases_por_fecha(self.fecha_actual.isoformat())
        fecha_vis = date_utils.formato_fecha_corta(self.fecha_actual)
        texto = exporters.formatear_texto_whatsapp(fecha_vis, clases)
        QGuiApplication.clipboard().setText(texto)
        self.on_toast("Programación copiada al portapapeles para WhatsApp")

    def _exportar_pdf(self):
        clases = self.db.get_clases_por_fecha(self.fecha_actual.isoformat())
        fecha_vis = date_utils.formato_fecha_corta(self.fecha_actual)
        fecha_larga = date_utils.formato_fecha_larga(self.fecha_actual)
        sugerido = f"programacion_{fecha_vis.replace('/', '-')}.pdf"
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar Programación Docente en PDF", str(Path.home() / sugerido), "Archivos PDF (*.pdf)"
        )
        if not ruta:
            return
        out = exporters.generar_pdf_programacion(ruta, fecha_vis, fecha_larga, clases)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        self.on_toast(f"PDF guardado: {out.name}")
