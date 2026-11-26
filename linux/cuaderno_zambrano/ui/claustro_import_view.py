from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .. import backup_manager, csv_parser
from ..database import DatabaseManager
from .dialogs import SelectorDocenteFetDialog, SelectorUnidadesAreasDialog


class ClaustroView(QWidget):
    def __init__(
        self,
        db: DatabaseManager,
        on_toast: Callable[[str], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.on_toast = on_toast

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(10)

        top_row = QHBoxLayout()
        self.txt_buscar = QLineEdit()
        self.txt_buscar.setPlaceholderText("🔍 Buscar compañero por nombre, apellidos o correo...")
        self.txt_buscar.textChanged.connect(lambda: self.refresh())
        self.lbl_count = QLabel()
        self.lbl_count.setStyleSheet(
            "background:#E3F2FD; color:#0D47A1; border-radius:8px; padding:4px 10px; font-weight:700;"
        )
        top_row.addWidget(self.txt_buscar, 1)
        top_row.addWidget(self.lbl_count)
        lay.addLayout(top_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.cont = QWidget()
        self.list_lay = QVBoxLayout(self.cont)
        self.list_lay.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.list_lay.setSpacing(8)
        scroll.setWidget(self.cont)
        lay.addWidget(scroll, 1)

        self.refresh()

    def refresh(self):
        while self.list_lay.count():
            it = self.list_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        companeros = self.db.get_companeros(self.txt_buscar.text())
        self.lbl_count.setText(f"{len(companeros)} profesores en plantilla")

        if not companeros:
            lbl = QLabel("No hay profesorado cargado o no hay coincidencias. Puedes importar RelPerCen.csv en 'Importar Archivos'.")
            lbl.setStyleSheet("color:#64748B; padding:24px;")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.list_lay.addWidget(lbl)
            return

        for comp in companeros:
            card = QFrame()
            card.setProperty("class", "card")
            h = QHBoxLayout(card)
            h.setContentsMargins(14, 10, 14, 10)
            inicial = (csv_parser.extraer_nombre_de_pila(comp.nombre)[:1] or "?").upper()
            avatar = QLabel(inicial)
            avatar.setFixedSize(40, 40)
            avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
            avatar.setStyleSheet(
                "background:#DBEAFE; color:#0D47A1; border-radius:20px; font-weight:800; font-size:15px;"
            )
            col = QVBoxLayout()
            col.addWidget(QLabel(f"<b>{comp.nombre}</b>"))
            lbl_mail = QLabel(comp.email)
            lbl_mail.setStyleSheet("color:#1565C0;")
            col.addWidget(lbl_mail)

            btn_copy = QPushButton("📋 Copiar email")
            btn_copy.clicked.connect(lambda _=False, em=comp.email: self._copiar_email(em))
            btn_mail = QPushButton("✉ Enviar correo")
            btn_mail.setProperty("class", "outlinedBtn")
            btn_mail.clicked.connect(lambda _=False, em=comp.email: QDesktopServices.openUrl(QUrl(f"mailto:{em}")))

            h.addWidget(avatar)
            h.addLayout(col, 1)
            h.addWidget(btn_copy)
            h.addWidget(btn_mail)
            self.list_lay.addWidget(card)

    def _copiar_email(self, email: str):
        QGuiApplication.clipboard().setText(email)
        self.on_toast(f"Correo copiado: {email}")


class ImportarBackupView(QWidget):
    def __init__(
        self,
        db: DatabaseManager,
        on_toast: Callable[[str], None],
        on_data_reloaded: Callable[[], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.on_toast = on_toast
        self.on_data_reloaded = on_data_reloaded

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        cont = QWidget()
        lay = QVBoxLayout(cont)
        lay.setContentsMargins(16, 12, 16, 16)
        lay.setSpacing(14)
        lay.setAlignment(Qt.AlignmentFlag.AlignTop)

        # 1. Tarjeta destacada: Copia de Seguridad Completa (.json)
        backup_card = QFrame()
        backup_card.setProperty("class", "cardBackup")
        bl = QVBoxLayout(backup_card)
        bl.setContentsMargins(18, 16, 18, 16)
        bl.setSpacing(8)
        bl.addWidget(QLabel("<b style='font-size:16px;'>💾 Copia de Seguridad Completa (.json) — Compatible 100% con Android</b>"))
        desc_b = QLabel(
            "Abre aquí la copia exportada desde tu móvil Android, edita con comodidad en Linux y vuelve a exportarla "
            "para restaurarla en Android. Incluye: Alumnado, claustro, horario, diario, caritas, observaciones, SdAs, actividades y calificaciones."
        )
        desc_b.setWordWrap(True)
        bl.addWidget(desc_b)

        row_b = QHBoxLayout()
        btn_export_json = QPushButton("⬇ Exportar Copia (.json)")
        btn_export_json.setProperty("class", "primaryBtn")
        btn_export_json.clicked.connect(self.exportar_copia_json)

        btn_restore_json = QPushButton("📂 Abrir / Restaurar Copia (.json)")
        btn_restore_json.setProperty("class", "tealBtn")
        btn_restore_json.clicked.connect(self.restaurar_copia_json)

        row_b.addWidget(btn_export_json)
        row_b.addWidget(btn_restore_json)
        row_b.addStretch()
        bl.addLayout(row_b)
        lay.addWidget(backup_card)

        # 2. Guía informativa
        info_card = QFrame()
        info_card.setProperty("class", "cardInfo")
        il = QVBoxLayout(info_card)
        il.setContentsMargins(16, 14, 16, 14)
        il.addWidget(QLabel("<b style='font-size:14px;'>📘 ¿Cómo obtener tus archivos CSV del centro?</b>"))
        guia = QLabel(
            "<b>1. Profesorado y Claustro:</b> Séneca &gt; Personal &gt; Personal de centro &gt; Exportar CSV (<i>RelPerCen.csv</i>).<br>"
            "<b>2. Alumnado:</b> Séneca &gt; Alumnado &gt; Mis alumnos y alumnas (<i>RegMisAlu.csv</i>) o archivo general (<i>RegAlum.csv</i>).<br>"
            "<b>3. Horario Semanal:</b> Archivo CSV generado por FET (<i>horario.csv</i>) con las columnas Activity Id, Day, Hour, Students Sets, Subject, Teachers, Room."
        )
        guia.setWordWrap(True)
        il.addWidget(guia)
        lay.addWidget(info_card)

        # 3. Tarjetas de importación CSV
        lay.addWidget(self._crear_card_csv(
            "1. Horario FET (horario.csv)",
            "Selecciona tu nombre del desplegable de 'Teachers'. Fusiona automáticamente tramos de 30 min.",
            self._importar_fet,
        ))
        lay.addWidget(self._crear_card_csv(
            "2. Alumnado Séneca (RegMisAlu.csv o RegAlum.csv)",
            "Carga por curso o selecciona manualmente tus grupos y las áreas que impartes en cada uno.",
            self._importar_seneca,
        ))
        lay.addWidget(self._crear_card_csv(
            "3. Claustro Docente (RelPerCen.csv)",
            "Directorio de compañeros ordenados por nombre de pila con acceso directo a email.",
            self._importar_claustro,
        ))

        # 4. Acciones de muestra y limpieza
        row_util = QHBoxLayout()
        btn_sample = QPushButton("📚 Cargar muestra didáctica de ejemplo")
        btn_sample.setProperty("class", "outlinedBtn")
        btn_sample.clicked.connect(self._cargar_ejemplo)

        btn_clear = QPushButton("🗑 Limpiar todos los datos (dejar app en blanco)")
        btn_clear.setProperty("class", "dangerBtn")
        btn_clear.clicked.connect(self._vaciar_bd)

        row_util.addWidget(btn_sample)
        row_util.addWidget(btn_clear)
        row_util.addStretch()
        lay.addLayout(row_util)

        scroll.setWidget(cont)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

    def _crear_card_csv(self, titulo: str, desc: str, callback) -> QFrame:
        card = QFrame()
        card.setProperty("class", "card")
        h = QHBoxLayout(card)
        h.setContentsMargins(14, 12, 14, 12)
        col = QVBoxLayout()
        col.addWidget(QLabel(f"<b>{titulo}</b>"))
        d = QLabel(desc)
        d.setStyleSheet("color:#64748B; font-size:12px;")
        d.setWordWrap(True)
        col.addWidget(d)
        btn = QPushButton("Cargar archivo...")
        btn.setProperty("class", "primaryBtn")
        btn.clicked.connect(callback)
        h.addLayout(col, 1)
        h.addWidget(btn)
        return card

    def exportar_copia_json(self):
        sugerido = backup_manager.nombre_archivo_copia_defecto()
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar Copia de Seguridad (.json)", str(Path.home() / sugerido), "Copia JSON (*.json)"
        )
        if not ruta:
            return
        res = backup_manager.exportar_copia_seguridad(self.db, ruta)
        QMessageBox.information(
            self,
            "Copia de Seguridad Exportada",
            f"Archivo guardado correctamente en:\n{ruta}\n\n"
            f"• Alumnos: {res.alumnos}\n"
            f"• Claustro: {res.companeros}\n"
            f"• Horario: {res.slotsHorario} tramos\n"
            f"• Diario: {res.clasesDiario} registros\n"
            f"• Caritas y observaciones: {res.conductas}\n"
            f"• Actividades: {res.actividades}\n"
            f"• Notas: {res.notas}",
        )
        self.on_toast("Copia de seguridad JSON exportada")

    def restaurar_copia_json(self, ruta_directa: str | None = None):
        ruta = ruta_directa
        if not ruta:
            ruta, _ = QFileDialog.getOpenFileName(
                self, "Abrir Copia de Seguridad (.json)", str(Path.home()), "Archivos JSON (*.json);;Todos (*)"
            )
        if not ruta:
            return
        try:
            res = backup_manager.restaurar_copia_seguridad(self.db, ruta)
            self.on_data_reloaded()
            QMessageBox.information(
                self,
                "Copia de Seguridad Restaurada",
                f"Datos cargados desde:\n{ruta}\n\n"
                f"• {res.alumnos} alumnos\n"
                f"• {res.companeros} docentes en claustro\n"
                f"• {res.slotsHorario} tramos de horario\n"
                f"• {res.clasesDiario} registros de diario\n"
                f"• {res.conductas} caritas/observaciones\n"
                f"• {res.actividades} actividades y {res.notas} notas",
            )
            self.on_toast(f"Copia restaurada: {res.alumnos} alumnos, {res.actividades} actividades")
        except Exception as exc:
            QMessageBox.critical(self, "Error al restaurar copia", f"No se pudo leer la copia de seguridad:\n{exc}")

    def _importar_fet(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar horario FET (horario.csv)", str(Path.home()), "Archivos CSV (*.csv);;Todos (*)"
        )
        if not ruta:
            return
        raw = Path(ruta).read_bytes()
        profesores = csv_parser.extract_all_teachers(raw)
        docente = self.db.get_docente_activo()
        if len(profesores) > 1:
            dlg = SelectorDocenteFetDialog(profesores, docente, parent=self)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            docente = dlg.get_docente()
        elif profesores:
            docente = profesores[0]

        cant = self.db.importar_horario_desde_bytes(raw, docente)
        self.on_data_reloaded()
        self.on_toast(f"Importadas {cant} clases de horario para {docente}")

    def _importar_seneca(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar alumnado Séneca (RegAlum / RegMisAlu)", str(Path.home()), "Archivos CSV (*.csv);;Todos (*)"
        )
        if not ruta:
            return
        raw = Path(ruta).read_bytes()
        unidades = csv_parser.extraer_unidades_disponibles(raw)
        unidades_filtro: set[str] = set()
        if len(unidades) > 1:
            criterios = self.db.get_todos_criterios()
            todas_areas = sorted({c.area for c in criterios if c.area}) or [
                "Cono", "Ed. Artística", "Ed. Física", "Francés", "Inglés", "Lengua", "Matemáticas"
            ]
            guardadas = self.db.get_asignaciones_unidades_areas()
            dlg = SelectorUnidadesAreasDialog(unidades, todas_areas, guardadas, parent=self)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            unidades_filtro = dlg.get_unidades_marcadas()
            areas_por_unidad = dlg.get_areas_por_unidad()
            if areas_por_unidad:
                actuales = dict(guardadas)
                actuales.update(areas_por_unidad)
                self.db.guardar_asignaciones_unidades_areas(actuales)

        cant = self.db.importar_alumnos_desde_bytes(raw, unidades_filtro)
        self.on_data_reloaded()
        self.on_toast(f"Importados {cant} alumnos correctamente")

    def _importar_claustro(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Seleccionar Claustro (RelPerCen.csv)", str(Path.home()), "Archivos CSV (*.csv);;Todos (*)"
        )
        if not ruta:
            return
        raw = Path(ruta).read_bytes()
        cant = self.db.importar_companeros_desde_bytes(raw)
        self.on_data_reloaded()
        self.on_toast(f"Importados {cant} profesores en el Claustro")

    def _cargar_ejemplo(self):
        resp = QMessageBox.question(
            self,
            "Cargar muestra didáctica",
            "¿Quieres reemplazar horario, alumnado y claustro por la muestra didáctica de ejemplo?",
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.db.cargar_muestra_literatura()
            self.on_data_reloaded()
            self.on_toast("Muestra didáctica cargada con éxito")

    def _vaciar_bd(self):
        resp = QMessageBox.warning(
            self,
            "Vaciar base de datos",
            "Se eliminarán todos los datos locales (alumnado, horario, diario, caritas y evaluación). ¿Continuar?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.db.limpiar_todos_los_datos()
            self.on_data_reloaded()
            self.on_toast("Base de datos vaciada. Lista para importar datos.")
