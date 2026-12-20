from __future__ import annotations

import json
from typing import Callable, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import csv_parser
from ..database import DatabaseManager
from ..models import ActividadEvaluacion, Alumno, CriterioEvaluacion, DiarioClase, HorarioSlot, NotaEvaluacion


def resolver_criterio_para_actividad(
    codigo: str,
    actividad: ActividadEvaluacion,
    criterios_catalogo: list[CriterioEvaluacion],
) -> CriterioEvaluacion | None:
    """Busca un criterio por código priorizando el área y curso de la actividad."""
    import re

    candidatos = [c for c in criterios_catalogo if c.codigo == codigo]
    if not candidatos:
        return None
    if len(candidatos) == 1:
        return candidatos[0]

    area_act = (actividad.area or "").strip()
    area_norm = csv_parser.casar_area_con_catalogo(area_act).lower() if area_act else ""
    curso_raw = (actividad.curso or "").strip() or csv_parser.extraer_curso_numero(actividad.grupo or "")
    m_act = re.search(r"(\d+)", curso_raw)
    num_act = m_act.group(1) if m_act else ""

    por_area = [
        c for c in candidatos
        if area_act and (
            c.area.strip().lower() == area_act.lower()
            or csv_parser.casar_area_con_catalogo(c.area).lower() == area_norm
        )
    ]
    if por_area:
        if num_act:
            for c in por_area:
                m_c = re.search(r"(\d+)", c.curso or "")
                if m_c and m_c.group(1) == num_act:
                    return c
        return por_area[0]
    return candidatos[0]


class EditClaseDialog(QDialog):
    def __init__(self, clase: DiarioClase, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Editar sesión — {clase.hora}")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)

        lbl_info = QLabel(f"<b>{clase.grupo}</b> &nbsp;•&nbsp; {clase.fechaVisible}")
        lbl_info.setStyleSheet("color: #1565C0; font-size: 14px;")
        layout.addWidget(lbl_info)

        form = QFormLayout()
        self.txt_actividad = QTextEdit()
        self.txt_actividad.setPlainText(clase.actividad)
        self.txt_actividad.setPlaceholderText("Describe los contenidos o tareas planificadas...")
        self.txt_actividad.setMinimumHeight(110)

        self.txt_observaciones = QTextEdit()
        self.txt_observaciones.setPlainText(clase.observaciones)
        self.txt_observaciones.setPlaceholderText("Deberes, incidencias, material necesario...")
        self.txt_observaciones.setMinimumHeight(85)

        form.addRow("Actividad:", self.txt_actividad)
        form.addRow("Observaciones / Tareas:", self.txt_observaciones)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_values(self) -> tuple[str, str]:
        return self.txt_actividad.toPlainText(), self.txt_observaciones.toPlainText()


class EditHorarioSlotDialog(QDialog):
    def __init__(self, slot: HorarioSlot, es_nuevo: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.slot = slot
        self.es_nuevo = es_nuevo
        self.eliminar_solicitado = False
        self.setWindowTitle("Añadir tramo horario" if es_nuevo else "Editar tramo horario")
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.cmb_dia = QComboBox()
        for num, nombre in [(1, "Lunes"), (2, "Martes"), (3, "Miércoles"), (4, "Jueves"), (5, "Viernes")]:
            self.cmb_dia.addItem(nombre, num)
        idx = self.cmb_dia.findData(slot.diaSemana)
        if idx >= 0:
            self.cmb_dia.setCurrentIndex(idx)

        self.txt_inicio = QLineEdit(slot.horaInicio)
        self.txt_inicio.setPlaceholderText("09:00")
        self.txt_fin = QLineEdit(slot.horaFin)
        self.txt_fin.setPlaceholderText("10:00")
        self.txt_grupo = QLineEdit(slot.grupo)
        self.txt_grupo.setPlaceholderText("Ej: 3ºA, 5ºB")
        self.txt_asignatura = QLineEdit(slot.asignatura)
        self.txt_asignatura.setPlaceholderText("Ej: Matemáticas, Lengua")
        self.txt_aula = QLineEdit(slot.aula)
        self.txt_aula.setPlaceholderText("Ej: Aula 102")

        form.addRow("Día de la semana:", self.cmb_dia)
        form.addRow("Hora inicio (HH:MM):", self.txt_inicio)
        form.addRow("Hora fin (HH:MM):", self.txt_fin)
        form.addRow("Grupo / Unidad:", self.txt_grupo)
        form.addRow("Asignatura / Área:", self.txt_asignatura)
        form.addRow("Aula:", self.txt_aula)
        layout.addLayout(form)

        row_btns = QHBoxLayout()
        if not es_nuevo:
            btn_del = QPushButton("Eliminar tramo")
            btn_del.setProperty("class", "dangerBtn")
            btn_del.clicked.connect(self._on_delete)
            row_btns.addWidget(btn_del)
        row_btns.addStretch()

        btn_cancel = QPushButton("Cancelar")
        btn_cancel.clicked.connect(self.reject)
        btn_save = QPushButton("Guardar")
        btn_save.setProperty("class", "primaryBtn")
        btn_save.clicked.connect(self._on_save)
        row_btns.addWidget(btn_cancel)
        row_btns.addWidget(btn_save)
        layout.addLayout(row_btns)

    def _on_delete(self):
        self.eliminar_solicitado = True
        self.accept()

    def _on_save(self):
        if not self.txt_inicio.text().strip():
            QMessageBox.warning(self, "Validación", "Introduce al menos la hora de inicio.")
            return
        self.accept()

    def get_slot(self) -> HorarioSlot:
        return HorarioSlot(
            id=self.slot.id,
            docente=self.slot.docente,
            diaSemana=int(self.cmb_dia.currentData()),
            horaInicio=self.txt_inicio.text().strip(),
            horaFin=self.txt_fin.text().strip(),
            grupo=self.txt_grupo.text().strip(),
            asignatura=self.txt_asignatura.text().strip(),
            aula=self.txt_aula.text().strip(),
            colorHex=self.slot.colorHex,
        )


class AjustesHorarioDialog(QDialog):
    def __init__(
        self,
        db: DatabaseManager,
        docente_activo: str,
        on_changed: Callable[[str], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.docente_activo = docente_activo
        self.on_changed = on_changed
        self.setWindowTitle("Ajustes de Horario y Docente")
        self.setMinimumSize(640, 560)

        layout = QVBoxLayout(self)

        lbl_doc = QLabel("<b>Docente seleccionado (FET / Horario):</b>")
        layout.addWidget(lbl_doc)

        row_doc = QHBoxLayout()
        self.cmb_docente = QComboBox()
        self.cmb_docente.setEditable(True)
        row_doc.addWidget(self.cmb_docente, 1)
        btn_aplicar_doc = QPushButton("Cambiar docente")
        btn_aplicar_doc.setProperty("class", "primaryBtn")
        btn_aplicar_doc.clicked.connect(self._cambiar_docente)
        row_doc.addWidget(btn_aplicar_doc)
        layout.addLayout(row_doc)

        self.tabs = QTabWidget()
        self.day_lists: dict[int, QWidget] = {}
        self.day_layouts: dict[int, QVBoxLayout] = {}
        for dia_num, nombre in [(1, "Lun"), (2, "Mar"), (3, "Mié"), (4, "Jue"), (5, "Vie")]:
            page = QWidget()
            v = QVBoxLayout(page)
            top_row = QHBoxLayout()
            lbl = QLabel(f"<b>Tramos de {nombre}</b>")
            btn_add = QPushButton("+ Añadir clase")
            btn_add.setProperty("class", "outlinedBtn")
            btn_add.clicked.connect(lambda _=False, d=dia_num: self._nuevo_slot(d))
            top_row.addWidget(lbl)
            top_row.addStretch()
            top_row.addWidget(btn_add)
            v.addLayout(top_row)

            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            container = QWidget()
            c_lay = QVBoxLayout(container)
            c_lay.setAlignment(Qt.AlignmentFlag.AlignTop)
            scroll.setWidget(container)
            v.addWidget(scroll, 1)

            self.day_layouts[dia_num] = c_lay
            self.tabs.addTab(page, nombre)

        layout.addWidget(self.tabs, 1)

        btn_close = QPushButton("Cerrar")
        btn_close.setProperty("class", "primaryBtn")
        btn_close.clicked.connect(self.accept)
        row_end = QHBoxLayout()
        row_end.addStretch()
        row_end.addWidget(btn_close)
        layout.addLayout(row_end)

        self._recargar()

    def _recargar(self):
        self.cmb_docente.blockSignals(True)
        self.cmb_docente.clear()
        docentes = self.db.get_todos_docentes()
        if self.docente_activo and self.docente_activo not in docentes:
            docentes.insert(0, self.docente_activo)
        for d in docentes:
            self.cmb_docente.addItem(d)
        self.cmb_docente.setCurrentText(self.docente_activo)
        self.cmb_docente.blockSignals(False)

        slots = self.db.get_slots_por_docente(self.docente_activo)
        for dia_num, lay in self.day_layouts.items():
            while lay.count():
                item = lay.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            slots_dia = [s for s in slots if s.diaSemana == dia_num]
            if not slots_dia:
                lbl = QLabel("No hay tramos programados para este día. Pulsa '+ Añadir clase'.")
                lbl.setStyleSheet("color: #64748B; padding: 12px;")
                lay.addWidget(lbl)
            else:
                for slot in slots_dia:
                    card = QFrame()
                    card.setProperty("class", "card")
                    h = QHBoxLayout(card)
                    h.setContentsMargins(12, 10, 12, 10)
                    info = QVBoxLayout()
                    t1 = QLabel(f"<span style='color:#1565C0; font-weight:700;'>{slot.horaInicio} - {slot.horaFin}</span>")
                    t2 = QLabel(f"<b>{slot.grupo}</b> • {slot.asignatura}")
                    info.addWidget(t1)
                    info.addWidget(t2)
                    if slot.aula.strip():
                        t3 = QLabel(f"Aula: {slot.aula}")
                        t3.setStyleSheet("color:#64748B; font-size:11px;")
                        info.addWidget(t3)
                    h.addLayout(info, 1)

                    btn_edit = QPushButton("Editar")
                    btn_edit.clicked.connect(lambda _=False, s=slot: self._editar_slot(s))
                    btn_del = QPushButton("Borrar")
                    btn_del.setProperty("class", "dangerBtn")
                    btn_del.clicked.connect(lambda _=False, s=slot: self._eliminar_slot(s))
                    h.addWidget(btn_edit)
                    h.addWidget(btn_del)
                    lay.addWidget(card)

    def _cambiar_docente(self):
        nuevo = self.cmb_docente.currentText().strip()
        if not nuevo:
            return
        self.docente_activo = nuevo
        self.db.set_docente_activo(nuevo)
        self._recargar()
        self.on_changed(f"Docente cambiado a {nuevo}")

    def _nuevo_slot(self, dia_num: int):
        nuevo = HorarioSlot(
            docente=self.docente_activo,
            diaSemana=dia_num,
            horaInicio="09:00",
            horaFin="10:00",
        )
        dlg = EditHorarioSlotDialog(nuevo, es_nuevo=True, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.db.guardar_slot(dlg.get_slot())
            self._recargar()
            self.on_changed("Tramo horario guardado")

    def _editar_slot(self, slot: HorarioSlot):
        dlg = EditHorarioSlotDialog(slot, es_nuevo=False, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            if dlg.eliminar_solicitado:
                self.db.eliminar_slot(slot.id)
                self.on_changed("Tramo horario eliminado")
            else:
                self.db.guardar_slot(dlg.get_slot())
                self.on_changed("Tramo horario actualizado")
            self._recargar()

    def _eliminar_slot(self, slot: HorarioSlot):
        self.db.eliminar_slot(slot.id)
        self._recargar()
        self.on_changed("Tramo horario eliminado")


class ObservacionDialog(QDialog):
    def __init__(self, alumno: Alumno, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Anotación de conducta — {alumno.nombreCompleto}")
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)

        lbl = QLabel(f"<b>{alumno.nombre_seneca}</b> ({alumno.unidad})")
        lbl.setStyleSheet("color: #1565C0;")
        layout.addWidget(lbl)

        self.txt_obs = QTextEdit()
        self.txt_obs.setPlaceholderText("Escribe la observación, incidente, mérito o aviso para tutoría...")
        self.txt_obs.setMinimumHeight(110)
        layout.addWidget(self.txt_obs)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar Anotación")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self._on_save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_save(self):
        if not self.txt_obs.toPlainText().strip():
            QMessageBox.warning(self, "Aviso", "Escribe un texto antes de guardar.")
            return
        self.accept()

    def get_texto(self) -> str:
        return self.txt_obs.toPlainText().strip()


class AlumnoDetalleDialog(QDialog):
    def __init__(
        self,
        db: DatabaseManager,
        alumno: Alumno,
        on_changed: Callable[[], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.alumno = alumno
        self.on_changed = on_changed
        self.setWindowTitle(f"Ficha del Alumno — {alumno.nombre_seneca}")
        self.setMinimumSize(540, 500)

        self.main_layout = QVBoxLayout(self)
        header = QFrame()
        header.setProperty("class", "cardInfo")
        hl = QVBoxLayout(header)
        hl.addWidget(QLabel(f"<b style='font-size:15px;'>{alumno.nombre_seneca}</b>"))
        meta = [f"Unidad: <b>{alumno.unidad}</b>"]
        if alumno.curso:
            meta.append(f"Curso: {alumno.curso}")
        if alumno.nie:
            meta.append(f"NIE: {alumno.nie}")
        if alumno.email:
            meta.append(f"Email: {alumno.email}")
        hl.addWidget(QLabel(" &nbsp;|&nbsp; ".join(meta)))

        self.lbl_totales = QLabel()
        hl.addWidget(self.lbl_totales)
        self.main_layout.addWidget(header)

        self.main_layout.addWidget(QLabel("<b>Historial de Conducta y Observaciones:</b>"))
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.records_layout = QVBoxLayout(self.container)
        self.records_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.container)
        self.main_layout.addWidget(self.scroll, 1)

        btn_close = QPushButton("Cerrar")
        btn_close.setProperty("class", "primaryBtn")
        btn_close.clicked.connect(self.accept)
        row_b = QHBoxLayout()
        row_b.addStretch()
        row_b.addWidget(btn_close)
        self.main_layout.addLayout(row_b)

        self._recargar()

    def _recargar(self):
        pos, neg = self.db.get_totales_conducta_alumno(self.alumno.id)
        self.lbl_totales.setText(
            f"<span style='color:#2E7D32; font-weight:700;'>😊 Positivos totales: +{pos}</span>"
            f" &nbsp;&nbsp; <span style='color:#C62828; font-weight:700;'>😟 Negativos totales: -{neg}</span>"
        )
        while self.records_layout.count():
            it = self.records_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        registros = self.db.get_registros_por_alumno(self.alumno.id)
        if not registros:
            lbl = QLabel("Sin registros de conducta ni observaciones todavía.")
            lbl.setStyleSheet("color:#64748B; padding:16px;")
            self.records_layout.addWidget(lbl)
            return

        for reg in registros:
            card = QFrame()
            card.setProperty("class", "card")
            row = QHBoxLayout(card)
            row.setContentsMargins(10, 8, 10, 8)
            icono = "😊" if reg.tipo == "POSITIVO" else ("😟" if reg.tipo == "NEGATIVO" else "📝")
            color = "#2E7D32" if reg.tipo == "POSITIVO" else ("#C62828" if reg.tipo == "NEGATIVO" else "#1565C0")
            col = QVBoxLayout()
            col.addWidget(QLabel(f"<b style='color:{color};'>{icono} {reg.tipo}</b> &nbsp;•&nbsp; {reg.fecha} {reg.hora}"))
            if reg.observacion:
                obs = QLabel(reg.observacion)
                obs.setWordWrap(True)
                col.addWidget(obs)
            row.addLayout(col, 1)

            btn_del = QPushButton("Eliminar")
            btn_del.setProperty("class", "dangerBtn")
            btn_del.clicked.connect(lambda _=False, r_id=reg.id: self._eliminar(r_id))
            row.addWidget(btn_del)
            self.records_layout.addWidget(card)

    def _eliminar(self, reg_id: int):
        self.db.eliminar_registro_conducta(reg_id)
        self._recargar()
        self.on_changed()


def _normalizar_nombre_actividad(nombre: str) -> str:
    return " ".join(nombre.strip().split()).lower()


def _existe_nombre_actividad_en_grupo_y_sda(
    actividades: list[ActividadEvaluacion],
    nombre: str,
    grupo: str,
    unidad_sda: str,
    excluir_id: int | None = None,
) -> bool:
    norm_nombre = _normalizar_nombre_actividad(nombre)
    if not norm_nombre:
        return False
    norm_grupo = grupo.strip().lower()
    norm_sda = unidad_sda.strip().lower()
    for act in actividades:
        if excluir_id is not None and act.id == excluir_id:
            continue
        if (
            (act.grupo or "").strip().lower() == norm_grupo
            and (act.unidadSda or "").strip().lower() == norm_sda
            and _normalizar_nombre_actividad(act.nombre or "") == norm_nombre
        ):
            return True
    return False


class CrearActividadDialog(QDialog):
    def __init__(
        self,
        unidad_sda: str,
        area: str,
        curso: str,
        grupo: str,
        criterios: list[CriterioEvaluacion],
        actividades_existentes: list[ActividadEvaluacion] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.unidad_sda = unidad_sda
        self.grupo = grupo
        self.criterios = criterios
        self.actividades_existentes = list(actividades_existentes or [])
        self.setWindowTitle("Nueva Actividad de Evaluación")
        self.setMinimumSize(580, 540)

        layout = QVBoxLayout(self)
        sda_label = unidad_sda.replace("SA", "SdA ")
        lbl_sub = QLabel(f"<b>{sda_label}</b> &nbsp;•&nbsp; {area} &nbsp;•&nbsp; {grupo}")
        lbl_sub.setStyleSheet("color:#1565C0;")
        layout.addWidget(lbl_sub)

        self.txt_nombre = QLineEdit()
        self.txt_nombre.setPlaceholderText("Ej: Control tema 1, Exposición oral, Cuaderno...")
        self.txt_nombre.textChanged.connect(self._comprobar_nombre_duplicado)
        layout.addWidget(QLabel("Nombre de la actividad:"))
        layout.addWidget(self.txt_nombre)

        self.lbl_error_nombre = QLabel()
        self.lbl_error_nombre.setStyleSheet("color:#C62828; font-size:12px;")
        self.lbl_error_nombre.setWordWrap(True)
        self.lbl_error_nombre.setVisible(False)
        layout.addWidget(self.lbl_error_nombre)

        self.txt_buscar = QLineEdit()
        self.txt_buscar.setPlaceholderText("Filtrar criterios por código o descripción...")
        self.txt_buscar.textChanged.connect(self._filtrar)
        layout.addWidget(self.txt_buscar)

        self.lbl_count = QLabel("Selecciona los criterios oficiales (0 marcados):")
        layout.addWidget(self.lbl_count)

        self.list_widget = QListWidget()
        self.list_widget.itemChanged.connect(self._actualizar_conteo)
        layout.addWidget(self.list_widget, 1)

        self._poblar_lista()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.btn_ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.btn_ok.setText("Crear Actividad")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self._validar)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._comprobar_nombre_duplicado()

    def _poblar_lista(self):
        for c in self.criterios:
            comp = c.competencia or "—"
            item = QListWidgetItem(f"{c.codigo} (Comp. {comp}) — {c.descripcion}")
            item.setData(Qt.ItemDataRole.UserRole, c.codigo)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.list_widget.addItem(item)

    def _filtrar(self, texto: str):
        q = texto.strip().lower()
        for i in range(self.list_widget.count()):
            it = self.list_widget.item(i)
            it.setHidden(bool(q) and q not in it.text().lower())

    def _actualizar_conteo(self):
        n = len(self.get_criterios_seleccionados())
        self.lbl_count.setText(f"Selecciona los criterios oficiales ({n} marcados):")

    def _es_nombre_duplicado(self) -> bool:
        return _existe_nombre_actividad_en_grupo_y_sda(
            self.actividades_existentes,
            self.txt_nombre.text(),
            self.grupo,
            self.unidad_sda,
        )

    def _comprobar_nombre_duplicado(self) -> None:
        duplicado = self._es_nombre_duplicado()
        if duplicado:
            sda_lbl = self.unidad_sda.replace("SA", "SdA ")
            self.lbl_error_nombre.setText(f"Ya existe una actividad con ese nombre en {self.grupo} ({sda_lbl}).")
        self.lbl_error_nombre.setVisible(duplicado)
        if hasattr(self, "btn_ok") and self.btn_ok is not None:
            self.btn_ok.setEnabled(not duplicado)

    def _validar(self):
        if not self.txt_nombre.text().strip():
            QMessageBox.warning(self, "Faltan datos", "Introduce un nombre para la actividad.")
            return
        if self._es_nombre_duplicado():
            sda_lbl = self.unidad_sda.replace("SA", "SdA ")
            QMessageBox.warning(
                self,
                "Nombre duplicado",
                f"Ya existe una actividad con ese nombre en {self.grupo} ({sda_lbl}).",
            )
            return
        if not self.get_criterios_seleccionados():
            QMessageBox.warning(self, "Faltan datos", "Marca al menos un criterio de evaluación.")
            return
        self.accept()

    def get_nombre(self) -> str:
        return self.txt_nombre.text().strip()

    def get_criterios_seleccionados(self) -> list[str]:
        res = []
        for i in range(self.list_widget.count()):
            it = self.list_widget.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                res.append(str(it.data(Qt.ItemDataRole.UserRole)))
        return res


class CalificarAlumnoDialog(QDialog):
    def __init__(
        self,
        alumno: Alumno,
        actividad: ActividadEvaluacion,
        criterios_catalogo: list[CriterioEvaluacion],
        notas_actuales: list[NotaEvaluacion],
        alumnos_lista: list[Alumno] | None = None,
        on_guardar_y_navegar: Optional[
            Callable[[Alumno, dict[str, Optional[float]], Alumno], list[NotaEvaluacion]]
        ] = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.actividad = actividad
        self.criterios_catalogo = criterios_catalogo
        self.notas_actuales = list(notas_actuales)
        self.alumnos_lista = list(alumnos_lista) if alumnos_lista else [alumno]
        self.on_guardar_y_navegar = on_guardar_y_navegar

        self.indice_actual = next(
            (i for i, a in enumerate(self.alumnos_lista) if a.nombreCompleto.lower() == alumno.nombreCompleto.lower()),
            0,
        )
        self.alumno_actual = self.alumnos_lista[self.indice_actual] if self.alumnos_lista else alumno

        self.setMinimumSize(520, 420)
        layout = QVBoxLayout(self)

        # Cabecera de alumno con flechas anterior / siguiente
        nav_row = QHBoxLayout()
        self.btn_prev = QPushButton("◀")
        self.btn_prev.setProperty("class", "outlinedBtn")
        self.btn_prev.setMinimumWidth(48)
        self.btn_prev.setMinimumHeight(40)
        self.btn_prev.setAutoDefault(False)
        self.btn_prev.setDefault(False)
        self.btn_prev.setToolTip("Guardar notas y pasar al alumno anterior")
        self.btn_prev.clicked.connect(lambda: self._cambiar_alumno(-1))

        info_col = QVBoxLayout()
        info_col.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_alumno = QLabel()
        self.lbl_alumno.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_alumno.setWordWrap(True)
        self.lbl_pos = QLabel()
        self.lbl_pos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_pos.setStyleSheet("color:#64748B; font-size:11px;")
        info_col.addWidget(self.lbl_alumno)
        info_col.addWidget(self.lbl_pos)

        self.btn_next = QPushButton("▶")
        self.btn_next.setProperty("class", "outlinedBtn")
        self.btn_next.setMinimumWidth(48)
        self.btn_next.setMinimumHeight(40)
        self.btn_next.setAutoDefault(False)
        self.btn_next.setDefault(False)
        self.btn_next.setToolTip("Guardar notas y pasar al alumno siguiente")
        self.btn_next.clicked.connect(lambda: self._cambiar_alumno(1))

        nav_row.addWidget(self.btn_prev)
        nav_row.addLayout(info_col, 1)
        nav_row.addWidget(self.btn_next)
        layout.addLayout(nav_row)

        sda_lbl = actividad.unidadSda.replace("SA", "SdA ")
        lbl_act = QLabel(f"{actividad.nombre}  •  {sda_lbl}")
        lbl_act.setStyleSheet("color:#1565C0; font-weight:600;")
        lbl_act.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl_act)

        row_help = QHBoxLayout()
        lbl_help = QLabel("Notas de 1 a 10 (0, vacío o Limpiar borra la nota):")
        lbl_help.setStyleSheet("color:#64748B; font-size:12px;")
        lbl_help.setWordWrap(True)
        btn_clear_all = QPushButton("Limpiar todas")
        btn_clear_all.setProperty("class", "dangerBtn")
        btn_clear_all.setAutoDefault(False)
        btn_clear_all.setDefault(False)
        btn_clear_all.clicked.connect(self._limpiar_todas)
        row_help.addWidget(lbl_help, 1)
        row_help.addWidget(btn_clear_all)
        layout.addLayout(row_help)

        try:
            codigos = json.loads(actividad.criteriosCodigosJson)
        except Exception:
            codigos = []

        crit_map = {
            cod: c
            for cod in codigos
            if (c := resolver_criterio_para_actividad(cod, actividad, criterios_catalogo)) is not None
        }
        self.inputs: dict[str, QLineEdit] = {}

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMinimumHeight(180)
        cont = QWidget()
        form = QVBoxLayout(cont)
        form.setAlignment(Qt.AlignmentFlag.AlignTop)
        form.setContentsMargins(4, 6, 4, 6)
        form.setSpacing(10)

        if not codigos:
            lbl_vacio = QLabel(
                "Esta actividad no tiene criterios configurados. Crea una actividad con criterios para poder calificar."
            )
            lbl_vacio.setWordWrap(True)
            lbl_vacio.setStyleSheet("color:#64748B; padding:12px;")
            form.addWidget(lbl_vacio)

        for cod in codigos:
            crit = crit_map.get(cod)
            desc = crit.descripcion if crit else ""
            lbl_c = QLabel(f"<b style='color:#1565C0;'>{cod}</b>" + (f" — {desc}" if desc else ""))
            lbl_c.setWordWrap(True)
            form.addWidget(lbl_c)

            row_input = QHBoxLayout()
            edt = QLineEdit()
            edt.setEnabled(True)
            edt.setReadOnly(False)
            edt.setMinimumHeight(38)
            edt.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            edt.setPlaceholderText("Nota (1.0 - 10.0)")
            btn_clear = QPushButton("Limpiar")
            btn_clear.setProperty("class", "outlinedBtn")
            btn_clear.setAutoDefault(False)
            btn_clear.setDefault(False)
            btn_clear.clicked.connect(lambda _=False, e=edt: e.clear())
            row_input.addWidget(edt, 1)
            row_input.addWidget(btn_clear)
            form.addLayout(row_input)
            self.inputs[cod] = edt

        scroll.setWidget(cont)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Guardar Notas")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._cargar_alumno_en_ui()

    def _cargar_alumno_en_ui(self) -> None:
        al = self.alumno_actual
        self.setWindowTitle(f"Calificar — {al.nombre_seneca}")
        self.lbl_alumno.setText(f"<b style='font-size:15px;'>{al.nombre_seneca}</b>")

        total = len(self.alumnos_lista)
        tiene_varios = total > 1
        self.btn_prev.setVisible(tiene_varios)
        self.btn_next.setVisible(tiene_varios)
        self.lbl_pos.setVisible(tiene_varios)
        if tiene_varios:
            self.lbl_pos.setText(f"Alumno {self.indice_actual + 1} de {total} (guarda automático al cambiar)")
            self.btn_prev.setEnabled(self.indice_actual > 0)
            self.btn_next.setEnabled(self.indice_actual < total - 1)

        for cod, edt in self.inputs.items():
            coincidentes = [
                n for n in self.notas_actuales
                if n.alumnoNombre.lower() == al.nombreCompleto.lower()
                and n.actividadId == self.actividad.id
                and n.criterioCodigo == cod
            ]
            existente = max(coincidentes, key=lambda n: n.id) if coincidentes else None
            if existente and existente.valor is not None:
                edt.setText(f"{existente.valor:.1f}")
            else:
                edt.clear()

        QTimer.singleShot(0, self._enfocar_primer_input)

    def _enfocar_primer_input(self) -> None:
        if self.inputs:
            first_edt = next(iter(self.inputs.values()))
            first_edt.setFocus(Qt.FocusReason.OtherFocusReason)
            if first_edt.text():
                first_edt.selectAll()

    def _cambiar_alumno(self, delta: int) -> None:
        nuevo_idx = self.indice_actual + delta
        if nuevo_idx < 0 or nuevo_idx >= len(self.alumnos_lista):
            return
        nuevo_alumno = self.alumnos_lista[nuevo_idx]
        if self.on_guardar_y_navegar is not None:
            notas_actualizadas = self.on_guardar_y_navegar(self.alumno_actual, self.get_notas(), nuevo_alumno)
            if notas_actualizadas is not None:
                self.notas_actuales = list(notas_actualizadas)
        self.indice_actual = nuevo_idx
        self.alumno_actual = nuevo_alumno
        self._cargar_alumno_en_ui()

    def _limpiar_todas(self) -> None:
        for edt in self.inputs.values():
            edt.clear()

    def get_alumno(self) -> Alumno:
        return self.alumno_actual

    def get_notas(self) -> dict[str, Optional[float]]:
        resultado: dict[str, Optional[float]] = {}
        for cod, edt in self.inputs.items():
            txt = edt.text().strip().replace(",", ".")
            if not txt:
                resultado[cod] = None
                continue
            try:
                val = float(txt)
                resultado[cod] = min(10.0, val) if val > 0.0 else None
            except ValueError:
                resultado[cod] = None
        return resultado


class DuplicarActividadDestinoDialog(QDialog):
    def __init__(
        self,
        actividad: ActividadEvaluacion,
        unidades_disponibles: list[str],
        actividades_existentes: list[ActividadEvaluacion] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.actividad = actividad
        self.actividades_existentes = list(actividades_existentes or [])
        self.setWindowTitle("Duplicar actividad a otro grupo")
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        sda_lbl = actividad.unidadSda.replace("SA", "SdA ")
        lbl_info = QLabel(
            f"<b>{actividad.nombre}</b><br>"
            f"<span style='color:#1565C0;'>Origen: {actividad.grupo} • {actividad.area} • {sda_lbl}</span>"
        )
        lbl_info.setWordWrap(True)
        layout.addWidget(lbl_info)

        lbl_note = QLabel("Se copiará únicamente el nombre y los criterios de evaluación (sin copiar notas).")
        lbl_note.setStyleSheet("color:#64748B; font-size:12px;")
        lbl_note.setWordWrap(True)
        layout.addWidget(lbl_note)

        curso_origen = csv_parser.extraer_curso_numero(actividad.grupo)
        candidatos = [u for u in unidades_disponibles if u.lower() != actividad.grupo.lower()]
        candidatos.sort(
            key=lambda u: (0 if csv_parser.extraer_curso_numero(u) == curso_origen else 1, u.lower())
        )

        self.cmb_destino = QComboBox()
        self.cmb_destino.setEditable(True)
        primer_libre_idx = -1
        for i, u in enumerate(candidatos):
            paralelo = csv_parser.extraer_curso_numero(u) == curso_origen
            conflicto = _existe_nombre_actividad_en_grupo_y_sda(
                self.actividades_existentes, actividad.nombre, u, actividad.unidadSda
            )
            if conflicto:
                etiqueta = f"{u} (ya existe en {sda_lbl})"
            elif paralelo:
                etiqueta = f"{u} (curso paralelo)"
            else:
                etiqueta = u
            if not conflicto and primer_libre_idx < 0:
                primer_libre_idx = i
            self.cmb_destino.addItem(etiqueta, u)

        if candidatos and primer_libre_idx >= 0:
            self.cmb_destino.setCurrentIndex(primer_libre_idx)
        elif not candidatos:
            sugerencia = (
                f"{actividad.grupo[:-1]}B"
                if actividad.grupo.upper().endswith("A")
                else f"{actividad.grupo} B"
            )
            self.cmb_destino.setEditText(sugerencia)

        layout.addWidget(QLabel("<b>Grupo / curso de destino:</b>"))
        layout.addWidget(self.cmb_destino)

        self.lbl_error_destino = QLabel()
        self.lbl_error_destino.setStyleSheet("color:#C62828; font-size:12px;")
        self.lbl_error_destino.setWordWrap(True)
        self.lbl_error_destino.setVisible(False)
        layout.addWidget(self.lbl_error_destino)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.btn_ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.btn_ok.setText("Duplicar aquí")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self._validar)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.cmb_destino.currentTextChanged.connect(self._comprobar_destino)
        self._comprobar_destino()

    def _conflicto_en_destino(self, destino: str) -> bool:
        return bool(destino) and _existe_nombre_actividad_en_grupo_y_sda(
            self.actividades_existentes,
            self.actividad.nombre,
            destino,
            self.actividad.unidadSda,
        )

    def _comprobar_destino(self) -> None:
        dest = self.get_grupo_destino()
        conflicto = self._conflicto_en_destino(dest)
        mismo_origen = bool(dest) and dest.strip().lower() == self.actividad.grupo.strip().lower()
        sda_lbl = self.actividad.unidadSda.replace("SA", "SdA ")
        if conflicto:
            self.lbl_error_destino.setText(
                f"Ya existe '{self.actividad.nombre}' en {dest} ({sda_lbl}). Elige otro grupo."
            )
        elif mismo_origen:
            self.lbl_error_destino.setText("Elige un grupo distinto al de origen.")
        self.lbl_error_destino.setVisible(conflicto or mismo_origen)
        if hasattr(self, "btn_ok") and self.btn_ok is not None:
            self.btn_ok.setEnabled(bool(dest) and not conflicto and not mismo_origen)

    def _validar(self) -> None:
        dest = self.get_grupo_destino()
        if not dest:
            QMessageBox.warning(self, "Aviso", "Introduce o selecciona un grupo de destino.")
            return
        if self._conflicto_en_destino(dest):
            sda_lbl = self.actividad.unidadSda.replace("SA", "SdA ")
            QMessageBox.warning(
                self,
                "Nombre duplicado",
                f"Ya existe una actividad llamada '{self.actividad.nombre}' en {dest} ({sda_lbl}).",
            )
            return
        self.accept()

    def get_grupo_destino(self) -> str:
        idx = self.cmb_destino.currentIndex()
        texto_edit = self.cmb_destino.currentText().strip()
        sda_lbl = self.actividad.unidadSda.replace("SA", "SdA ")
        if idx >= 0:
            data = self.cmb_destino.itemData(idx)
            item_txt = self.cmb_destino.itemText(idx).strip()
            if data and texto_edit == item_txt:
                return str(data).strip()
        return (
            texto_edit
            .replace(" (curso paralelo)", "")
            .replace(f" (ya existe en {sda_lbl})", "")
            .strip()
        )


class EditarActividadDialog(QDialog):
    def __init__(
        self,
        actividad: ActividadEvaluacion,
        criterios: list[CriterioEvaluacion],
        criterios_bloqueados_por_notas: bool,
        actividades_existentes: list[ActividadEvaluacion] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.actividad = actividad
        self.criterios = list(criterios)
        self.criterios_bloqueados_por_notas = criterios_bloqueados_por_notas
        self.actividades_existentes = list(actividades_existentes or [])
        self.setWindowTitle("Editar Actividad de Evaluación")
        self.setMinimumSize(580, 540)

        try:
            self.criterios_iniciales = [
                str(c).strip()
                for c in json.loads(actividad.criteriosCodigosJson or "[]")
                if str(c).strip()
            ]
        except Exception:
            self.criterios_iniciales = []

        layout = QVBoxLayout(self)
        sda_label = actividad.unidadSda.replace("SA", "SdA ")
        lbl_sub = QLabel(f"<b>{sda_label}</b> &nbsp;•&nbsp; {actividad.area} &nbsp;•&nbsp; {actividad.grupo}")
        lbl_sub.setStyleSheet("color:#1565C0;")
        layout.addWidget(lbl_sub)

        layout.addWidget(QLabel("Nombre de la actividad:"))
        self.txt_nombre = QLineEdit(actividad.nombre)
        self.txt_nombre.setPlaceholderText("Nombre de la actividad")
        self.txt_nombre.textChanged.connect(self._comprobar_nombre_duplicado)
        layout.addWidget(self.txt_nombre)

        self.lbl_error_nombre = QLabel()
        self.lbl_error_nombre.setStyleSheet("color:#C62828; font-size:12px;")
        self.lbl_error_nombre.setWordWrap(True)
        self.lbl_error_nombre.setVisible(False)
        layout.addWidget(self.lbl_error_nombre)

        if self.criterios_bloqueados_por_notas:
            aviso = QFrame()
            aviso.setStyleSheet(
                "background-color:#FFF7ED; border:1px solid #FDBA74; border-radius:8px; padding:6px;"
            )
            aviso_lay = QVBoxLayout(aviso)
            aviso_lay.setContentsMargins(8, 6, 8, 6)
            lbl_aviso = QLabel(
                "🔒 Esta actividad ya tiene notas guardadas: puedes editar el nombre, "
                "pero los criterios están bloqueados para proteger las calificaciones."
            )
            lbl_aviso.setWordWrap(True)
            lbl_aviso.setStyleSheet("color:#9A3412; font-size:12px; border:none; background:transparent;")
            aviso_lay.addWidget(lbl_aviso)
            layout.addWidget(aviso)
            self.txt_buscar = None
        else:
            self.txt_buscar = QLineEdit()
            self.txt_buscar.setPlaceholderText("Filtrar criterios por código o descripción...")
            self.txt_buscar.textChanged.connect(self._filtrar)
            layout.addWidget(self.txt_buscar)

        self.lbl_count = QLabel()
        layout.addWidget(self.lbl_count)

        self.list_widget = QListWidget()
        if not self.criterios_bloqueados_por_notas:
            self.list_widget.itemChanged.connect(self._actualizar_conteo)
        layout.addWidget(self.list_widget, 1)

        self._poblar_lista()
        self._actualizar_conteo()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.btn_ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.btn_ok.setText("Guardar cambios")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self._validar)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._comprobar_nombre_duplicado()

    def _poblar_lista(self) -> None:
        existentes = {c.codigo for c in self.criterios}
        lista_criterios = list(self.criterios)
        for cod in self.criterios_iniciales:
            if cod not in existentes:
                lista_criterios.append(
                    CriterioEvaluacion(
                        codigo=cod,
                        area=self.actividad.area,
                        curso=self.actividad.curso,
                        competencia="",
                        descripcion="Criterio asignado actualmente a esta actividad",
                    )
                )
                existentes.add(cod)

        iniciales_set = set(self.criterios_iniciales)
        for c in sorted(lista_criterios, key=lambda x: x.codigo):
            comp = c.competencia or "—"
            item = QListWidgetItem(f"{c.codigo} (Comp. {comp}) — {c.descripcion}")
            item.setData(Qt.ItemDataRole.UserRole, c.codigo)
            marcado = c.codigo in iniciales_set
            item.setCheckState(Qt.CheckState.Checked if marcado else Qt.CheckState.Unchecked)
            if self.criterios_bloqueados_por_notas:
                flags = item.flags() & ~Qt.ItemFlag.ItemIsEnabled & ~Qt.ItemFlag.ItemIsUserCheckable
                item.setFlags(flags)
            else:
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            self.list_widget.addItem(item)

    def _filtrar(self, texto: str) -> None:
        q = texto.strip().lower()
        for i in range(self.list_widget.count()):
            it = self.list_widget.item(i)
            it.setHidden(bool(q) and q not in it.text().lower())

    def _actualizar_conteo(self) -> None:
        n = len(self.get_criterios_seleccionados())
        self.lbl_count.setText(f"Criterios asignados ({n} marcados):")

    def _es_nombre_duplicado(self) -> bool:
        return _existe_nombre_actividad_en_grupo_y_sda(
            self.actividades_existentes,
            self.txt_nombre.text(),
            self.actividad.grupo,
            self.actividad.unidadSda,
            excluir_id=self.actividad.id,
        )

    def _comprobar_nombre_duplicado(self) -> None:
        duplicado = self._es_nombre_duplicado()
        if duplicado:
            sda_lbl = self.actividad.unidadSda.replace("SA", "SdA ")
            self.lbl_error_nombre.setText(
                f"Ya existe otra actividad con ese nombre en {self.actividad.grupo} ({sda_lbl})."
            )
        self.lbl_error_nombre.setVisible(duplicado)
        if hasattr(self, "btn_ok") and self.btn_ok is not None:
            self.btn_ok.setEnabled(not duplicado)

    def _validar(self) -> None:
        if not self.txt_nombre.text().strip():
            QMessageBox.warning(self, "Faltan datos", "Introduce un nombre para la actividad.")
            return
        if self._es_nombre_duplicado():
            sda_lbl = self.actividad.unidadSda.replace("SA", "SdA ")
            QMessageBox.warning(
                self,
                "Nombre duplicado",
                f"Ya existe otra actividad con ese nombre en {self.actividad.grupo} ({sda_lbl}).",
            )
            return
        if not self.criterios_bloqueados_por_notas and not self.get_criterios_seleccionados():
            QMessageBox.warning(self, "Faltan datos", "Marca al menos un criterio de evaluación.")
            return
        self.accept()

    def get_nombre(self) -> str:
        return self.txt_nombre.text().strip()

    def get_criterios_seleccionados(self) -> list[str]:
        if self.criterios_bloqueados_por_notas:
            return list(self.criterios_iniciales)
        res = []
        for i in range(self.list_widget.count()):
            it = self.list_widget.item(i)
            if it.checkState() == Qt.CheckState.Checked:
                res.append(str(it.data(Qt.ItemDataRole.UserRole)))
        return res


def _calcular_siguiente_sda(unidad_sda_actual: str) -> Optional[str]:
    import re
    m = re.search(r"(\d+)", (unidad_sda_actual or "").strip())
    if not m:
        return None
    num = int(m.group(1))
    if num < 1 or num >= 12:
        return None
    return f"SA{num + 1}"


class CopiarSiguienteSdaDialog(QDialog):
    def __init__(
        self,
        origen: ActividadEvaluacion,
        siguiente_sda: str,
        actividades_existentes: list[ActividadEvaluacion] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.origen = origen
        self.siguiente_sda = siguiente_sda
        self.actividades_existentes = list(actividades_existentes or [])
        self.setWindowTitle("Copiar a siguiente SdA")
        self.setMinimumWidth(480)

        sda_orig_lbl = origen.unidadSda.replace("SA", "SdA ")
        sda_dest_lbl = siguiente_sda.replace("SA", "SdA ")

        layout = QVBoxLayout(self)
        lbl_info = QLabel(
            f"<b>{origen.nombre}</b><br>"
            f"<span style='color:#1565C0;'>{sda_orig_lbl} → {sda_dest_lbl} • {origen.area} ({origen.grupo})</span>"
        )
        lbl_info.setWordWrap(True)
        layout.addWidget(lbl_info)

        lbl_note = QLabel(
            "Se copiarán asignatura, curso/grupo y criterios (sin notas de alumnos). "
            "Puedes conservar o cambiar el nombre antes de copiar:"
        )
        lbl_note.setStyleSheet("color:#64748B; font-size:12px;")
        lbl_note.setWordWrap(True)
        layout.addWidget(lbl_note)

        try:
            crits_txt = ", ".join(json.loads(origen.criteriosCodigosJson)) or "—"
        except Exception:
            crits_txt = "—"
        lbl_crits = QLabel(f"Criterios: {crits_txt}")
        lbl_crits.setWordWrap(True)
        lbl_crits.setStyleSheet("color:#475569; font-size:11px;")
        layout.addWidget(lbl_crits)

        layout.addWidget(QLabel(f"<b>Nombre en {sda_dest_lbl}:</b>"))
        self.txt_nombre = QLineEdit(origen.nombre)
        self.txt_nombre.setPlaceholderText("Nombre de la actividad")
        self.txt_nombre.textChanged.connect(self._comprobar_nombre_duplicado)
        layout.addWidget(self.txt_nombre)

        self.lbl_error_nombre = QLabel()
        self.lbl_error_nombre.setStyleSheet("color:#C62828; font-size:12px;")
        self.lbl_error_nombre.setWordWrap(True)
        self.lbl_error_nombre.setVisible(False)
        layout.addWidget(self.lbl_error_nombre)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.btn_ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.btn_ok.setText(f"Copiar a {sda_dest_lbl}")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self._validar)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._comprobar_nombre_duplicado()

    def _es_nombre_duplicado(self) -> bool:
        return _existe_nombre_actividad_en_grupo_y_sda(
            self.actividades_existentes,
            self.txt_nombre.text(),
            self.origen.grupo,
            self.siguiente_sda,
        )

    def _comprobar_nombre_duplicado(self) -> None:
        duplicado = self._es_nombre_duplicado()
        vacio = not self.txt_nombre.text().strip()
        if duplicado:
            sda_dest_lbl = self.siguiente_sda.replace("SA", "SdA ")
            self.lbl_error_nombre.setText(
                f"Ya existe una actividad con ese nombre en {self.origen.grupo} ({sda_dest_lbl})."
            )
        self.lbl_error_nombre.setVisible(duplicado)
        if hasattr(self, "btn_ok") and self.btn_ok is not None:
            self.btn_ok.setEnabled(not duplicado and not vacio)

    def _validar(self) -> None:
        if not self.txt_nombre.text().strip():
            QMessageBox.warning(self, "Faltan datos", "Introduce un nombre para la actividad.")
            return
        if self._es_nombre_duplicado():
            sda_dest_lbl = self.siguiente_sda.replace("SA", "SdA ")
            QMessageBox.warning(
                self,
                "Nombre duplicado",
                f"Ya existe una actividad con ese nombre en {self.origen.grupo} ({sda_dest_lbl}).",
            )
            return
        self.accept()

    def get_nombre(self) -> str:
        return self.txt_nombre.text().strip()


class GestionActividadesDialog(QDialog):
    def __init__(
        self,
        db: DatabaseManager,
        on_deleted: Callable[[str], None],
        on_duplicated: Optional[Callable[[str], None]] = None,
        on_edited: Optional[Callable[[str], None]] = None,
        on_copied_next_sda: Optional[Callable[[str], None]] = None,
        grupo_inicial: str = "",
        area_inicial: str = "",
        sda_inicial: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.on_deleted = on_deleted
        self.on_duplicated = on_duplicated or on_deleted
        self.on_edited = on_edited or on_deleted
        self.on_copied_next_sda = on_copied_next_sda or self.on_duplicated
        self.filtro_grupo = (grupo_inicial or "").strip()
        self.filtro_area = (area_inicial or "").strip()
        self.filtro_sda = (sda_inicial or "").strip()

        self.setWindowTitle("Gestión de Actividades de Evaluación")
        self.setMinimumSize(760, 560)

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel("Filtra por curso, área o SdA; copia a siguiente SdA, edita, duplica grupo o elimina:")
        )

        filter_card = QFrame()
        filter_card.setProperty("class", "card")
        fc_lay = QVBoxLayout(filter_card)
        fc_lay.setContentsMargins(12, 10, 12, 10)
        fc_lay.setSpacing(8)

        row_filters = QHBoxLayout()
        row_filters.addWidget(QLabel("<b>Curso:</b>"))
        self.cmb_filtro_grupo = QComboBox()
        self.cmb_filtro_grupo.setMinimumWidth(140)
        self.cmb_filtro_grupo.currentIndexChanged.connect(self._on_filtro_cambiado)
        row_filters.addWidget(self.cmb_filtro_grupo)

        row_filters.addSpacing(10)
        row_filters.addWidget(QLabel("<b>Área:</b>"))
        self.cmb_filtro_area = QComboBox()
        self.cmb_filtro_area.setMinimumWidth(150)
        self.cmb_filtro_area.currentIndexChanged.connect(self._on_filtro_cambiado)
        row_filters.addWidget(self.cmb_filtro_area)

        row_filters.addSpacing(10)
        row_filters.addWidget(QLabel("<b>SdA:</b>"))
        self.cmb_filtro_sda = QComboBox()
        self.cmb_filtro_sda.setMinimumWidth(115)
        self.cmb_filtro_sda.addItem("Todas", "")
        for i in range(1, 13):
            self.cmb_filtro_sda.addItem(f"SdA {i}", f"SA{i}")
        self.cmb_filtro_sda.currentIndexChanged.connect(self._on_filtro_cambiado)
        row_filters.addWidget(self.cmb_filtro_sda)

        row_filters.addStretch()
        self.btn_ver_todas = QPushButton("Ver todas")
        self.btn_ver_todas.setProperty("class", "outlinedBtn")
        self.btn_ver_todas.clicked.connect(self._limpiar_filtros)
        row_filters.addWidget(self.btn_ver_todas)
        fc_lay.addLayout(row_filters)

        self.lbl_conteo_filtros = QLabel()
        self.lbl_conteo_filtros.setStyleSheet("color:#1565C0; font-size:12px; font-weight:600;")
        fc_lay.addWidget(self.lbl_conteo_filtros)
        layout.addWidget(filter_card)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.cont = QWidget()
        self.list_lay = QVBoxLayout(self.cont)
        self.list_lay.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.cont)
        layout.addWidget(self.scroll, 1)

        btn_close = QPushButton("Cerrar")
        btn_close.setProperty("class", "primaryBtn")
        btn_close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(btn_close)
        layout.addLayout(row)

        self._sincronizar_combos_filtro(self.db.get_todas_actividades_directo())
        self._recargar()

    def _sincronizar_combos_filtro(self, todas: list[ActividadEvaluacion]) -> None:
        grupos_map: dict[str, str] = {}
        for g in (self.db.get_todas_unidades() + [a.grupo for a in todas] + [self.filtro_grupo]):
            gl = (g or "").strip()
            if gl and gl.lower() not in grupos_map:
                grupos_map[gl.lower()] = gl
        grupos = sorted(grupos_map.values(), key=str.lower)

        areas_base = (
            self.db.get_areas_disponibles(self.filtro_grupo)
            + self.db.get_areas_disponibles("")
            + [a.area for a in todas]
            + [self.filtro_area]
        )
        areas_map: dict[str, str] = {}
        for a in areas_base:
            al = (a or "").strip()
            if al and al.lower() not in areas_map:
                areas_map[al.lower()] = al
        areas = sorted(areas_map.values(), key=str.lower)

        self.cmb_filtro_grupo.blockSignals(True)
        self.cmb_filtro_grupo.clear()
        self.cmb_filtro_grupo.addItem("Todos", "")
        for g in grupos:
            self.cmb_filtro_grupo.addItem(g, g)
        idx_g = self._buscar_data_ci(self.cmb_filtro_grupo, self.filtro_grupo)
        self.cmb_filtro_grupo.setCurrentIndex(idx_g if idx_g >= 0 else 0)
        self.cmb_filtro_grupo.blockSignals(False)

        self.cmb_filtro_area.blockSignals(True)
        self.cmb_filtro_area.clear()
        self.cmb_filtro_area.addItem("Todas", "")
        for a in areas:
            self.cmb_filtro_area.addItem(a, a)
        idx_a = self._buscar_data_ci(self.cmb_filtro_area, self.filtro_area)
        self.cmb_filtro_area.setCurrentIndex(idx_a if idx_a >= 0 else 0)
        self.cmb_filtro_area.blockSignals(False)

        self.cmb_filtro_sda.blockSignals(True)
        idx_s = self._buscar_data_ci(self.cmb_filtro_sda, self.filtro_sda)
        self.cmb_filtro_sda.setCurrentIndex(idx_s if idx_s >= 0 else 0)
        self.cmb_filtro_sda.blockSignals(False)

    @staticmethod
    def _buscar_data_ci(combo: QComboBox, valor: str) -> int:
        objetivo = (valor or "").strip().lower()
        for i in range(combo.count()):
            if str(combo.itemData(i) or "").strip().lower() == objetivo:
                return i
        return -1

    def _on_filtro_cambiado(self) -> None:
        self.filtro_grupo = str(self.cmb_filtro_grupo.currentData() or "").strip()
        self.filtro_area = str(self.cmb_filtro_area.currentData() or "").strip()
        self.filtro_sda = str(self.cmb_filtro_sda.currentData() or "").strip()
        self._recargar()

    def _limpiar_filtros(self) -> None:
        self.filtro_grupo = ""
        self.filtro_area = ""
        self.filtro_sda = ""
        self._sincronizar_combos_filtro(self.db.get_todas_actividades_directo())
        self._recargar()

    def _recargar(self):
        while self.list_lay.count():
            it = self.list_lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        todas = self.db.get_todas_actividades_directo()
        self._sincronizar_combos_filtro(todas)
        actividades = self.db.filtrar_actividades(
            todas,
            filtro_grupo=self.filtro_grupo,
            filtro_area=self.filtro_area,
            filtro_sda=self.filtro_sda,
        )
        hay_filtro = bool(self.filtro_grupo or self.filtro_area or self.filtro_sda)
        self.btn_ver_todas.setVisible(hay_filtro)
        if hay_filtro:
            self.lbl_conteo_filtros.setText(f"Mostrando {len(actividades)} de {len(todas)} actividades")
        else:
            self.lbl_conteo_filtros.setText(f"Total: {len(todas)} actividades")

        if not todas:
            lbl = QLabel("No hay actividades creadas todavía. Crea una desde la pestaña 'Por SdAs (Actividades)'.")
            lbl.setStyleSheet("color:#64748B; padding:16px;")
            self.list_lay.addWidget(lbl)
            return

        if not actividades:
            empty_card = QFrame()
            empty_card.setProperty("class", "card")
            empty_lay = QVBoxLayout(empty_card)
            empty_lay.setContentsMargins(18, 18, 18, 18)
            empty_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_empty = QLabel("No hay actividades para los filtros seleccionados.")
            lbl_empty.setStyleSheet("color:#64748B; font-size:13px;")
            btn_reset = QPushButton(f"Mostrar todas ({len(todas)})")
            btn_reset.setProperty("class", "primaryBtn")
            btn_reset.clicked.connect(self._limpiar_filtros)
            empty_lay.addWidget(lbl_empty, 0, Qt.AlignmentFlag.AlignCenter)
            empty_lay.addSpacing(8)
            empty_lay.addWidget(btn_reset, 0, Qt.AlignmentFlag.AlignCenter)
            self.list_lay.addWidget(empty_card)
            return

        for act in actividades:
            try:
                crits = ", ".join(json.loads(act.criteriosCodigosJson))
            except Exception:
                crits = "—"
            siguiente_sda = _calcular_siguiente_sda(act.unidadSda)
            card = QFrame()
            card.setProperty("class", "card")
            card_lay = QVBoxLayout(card)
            card_lay.setContentsMargins(12, 10, 12, 10)
            card_lay.setSpacing(6)

            card_lay.addWidget(QLabel(f"<b>{act.nombre}</b>"))
            sda_lbl = act.unidadSda.replace("SA", "SdA ")
            sub = QLabel(f"{sda_lbl} • {act.area} ({act.grupo})")
            sub.setStyleSheet("color:#1565C0; font-size:12px;")
            card_lay.addWidget(sub)
            c_lbl = QLabel(f"Criterios: {crits or '—'}")
            c_lbl.setWordWrap(True)
            c_lbl.setStyleSheet("color:#64748B; font-size:11px;")
            card_lay.addWidget(c_lbl)

            actions = QHBoxLayout()
            actions.addStretch()

            if siguiente_sda is not None:
                sig_lbl = siguiente_sda.replace("SA", "SdA ")
                btn_next_sda = QPushButton(f"⏭️ Copiar a {sig_lbl}")
                btn_next_sda.setToolTip(f"Copiar estructura de la actividad a {sig_lbl}")
            else:
                btn_next_sda = QPushButton("⏭️ Siguiente SdA (Fin)")
                btn_next_sda.setEnabled(False)
                btn_next_sda.setToolTip("No hay siguiente SdA después de SdA 12")
            btn_next_sda.setProperty("class", "outlinedBtn")
            btn_next_sda.clicked.connect(lambda _=False, a=act: self._copiar_siguiente_sda(a))
            actions.addWidget(btn_next_sda)

            btn_edit = QPushButton("✏️ Editar")
            btn_edit.setProperty("class", "outlinedBtn")
            btn_edit.setToolTip("Editar nombre y criterios asignados")
            btn_edit.clicked.connect(lambda _=False, a=act: self._editar(a))
            actions.addWidget(btn_edit)

            btn_dup = QPushButton("📋 Duplicar grupo")
            btn_dup.setProperty("class", "outlinedBtn")
            btn_dup.setToolTip("Duplicar nombre y criterios a otro curso o grupo")
            btn_dup.clicked.connect(lambda _=False, a=act: self._duplicar(a))
            actions.addWidget(btn_dup)

            btn_del = QPushButton("Eliminar")
            btn_del.setProperty("class", "dangerBtn")
            btn_del.clicked.connect(lambda _=False, a_id=act.id, a_nom=act.nombre: self._eliminar(a_id, a_nom))
            actions.addWidget(btn_del)

            card_lay.addLayout(actions)
            self.list_lay.addWidget(card)

    def _editar(self, act: ActividadEvaluacion):
        criterios = self.db.get_criterios_filtrados(act.area, act.grupo)
        tiene_notas = self.db.actividad_tiene_notas(act.id)
        todas = self.db.get_todas_actividades_directo()
        dlg = EditarActividadDialog(
            actividad=act,
            criterios=criterios,
            criterios_bloqueados_por_notas=tiene_notas,
            actividades_existentes=todas,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nuevo_nombre = dlg.get_nombre()
            nuevos_criterios = dlg.get_criterios_seleccionados()
            try:
                bloqueado = self.db.editar_actividad(act, nuevo_nombre, nuevos_criterios)
            except ValueError as err:
                QMessageBox.warning(self, "Nombre duplicado", str(err))
                return
            self._recargar()
            if bloqueado:
                self.on_edited(f"Nombre actualizado a '{nuevo_nombre}' (criterios conservados por tener notas)")
            else:
                self.on_edited(f"Actividad '{nuevo_nombre}' actualizada")

    def _copiar_siguiente_sda(self, act: ActividadEvaluacion):
        siguiente_sda = _calcular_siguiente_sda(act.unidadSda)
        if not siguiente_sda:
            QMessageBox.information(self, "Aviso", "No hay siguiente SdA después de SdA 12.")
            return
        todas = self.db.get_todas_actividades_directo()
        dlg = CopiarSiguienteSdaDialog(act, siguiente_sda, actividades_existentes=todas, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nuevo_nombre = dlg.get_nombre()
            try:
                self.db.copiar_actividad_a_siguiente_sda(act, nuevo_nombre)
            except ValueError as err:
                QMessageBox.warning(self, "Aviso", str(err))
                return
            self._recargar()
            sig_lbl = siguiente_sda.replace("SA", "SdA ")
            self.on_copied_next_sda(f"Actividad '{nuevo_nombre}' copiada a {sig_lbl} ({act.grupo})")

    def _duplicar(self, act: ActividadEvaluacion):
        unidades = self.db.get_todas_unidades()
        todas = self.db.get_todas_actividades_directo()
        dlg = DuplicarActividadDestinoDialog(act, unidades, actividades_existentes=todas, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            destino = dlg.get_grupo_destino()
            if destino.lower() == act.grupo.lower():
                QMessageBox.information(self, "Aviso", "Elige un grupo distinto al de origen.")
                return
            try:
                self.db.duplicar_actividad(act, destino)
            except ValueError as err:
                QMessageBox.warning(self, "Nombre duplicado", str(err))
                return
            self._recargar()
            self.on_duplicated(f"Actividad '{act.nombre}' duplicada en {destino}")

    def _eliminar(self, act_id: int, nombre: str):
        self.db.eliminar_actividad(act_id)
        self._recargar()
        self.on_deleted(f"Actividad '{nombre}' eliminada")


class SelectorUnidadesAreasDialog(QDialog):
    def __init__(
        self,
        unidades: list[str],
        todas_areas: list[str],
        asignaciones_guardadas: dict[str, set[str]],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.unidades = unidades
        self.todas_areas = todas_areas
        self.setWindowTitle("Selecciona Unidades y Áreas (Séneca)")
        self.setMinimumSize(620, 560)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("<b>Marca los grupos que impartes y selecciona manualmente las áreas de cada uno:</b>"))

        row_top = QHBoxLayout()
        btn_all = QPushButton("Todas las unidades")
        btn_none = QPushButton("Desmarcar todas")
        row_top.addWidget(btn_all)
        row_top.addWidget(btn_none)
        row_top.addStretch()
        layout.addLayout(row_top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        cont = QWidget()
        cont_lay = QVBoxLayout(cont)
        cont_lay.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.unit_checks: dict[str, QCheckBox] = {}
        self.area_checks: dict[str, dict[str, QCheckBox]] = {}

        for u in unidades:
            card = QFrame()
            card.setProperty("class", "card")
            cv = QVBoxLayout(card)
            cv.setContentsMargins(10, 8, 10, 8)

            chk_u = QCheckBox(f"Grupo {u}")
            chk_u.setChecked(True)
            chk_u.setStyleSheet("font-weight:700; font-size:14px;")
            cv.addWidget(chk_u)
            self.unit_checks[u] = chk_u

            # Áreas sin marcar por defecto salvo que ya estuvieran guardadas previamente
            guardadas = asignaciones_guardadas.get(u, set())
            areas_box = QWidget()
            av = QVBoxLayout(areas_box)
            av.setContentsMargins(20, 4, 4, 4)

            row_areas_hdr = QHBoxLayout()
            row_areas_hdr.addWidget(QLabel(f"<span style='color:#1565C0; font-size:12px;'>Áreas impartidas en {u}:</span>"))
            btn_ua_all = QPushButton("Todas")
            btn_ua_none = QPushButton("Ninguna")
            row_areas_hdr.addStretch()
            row_areas_hdr.addWidget(btn_ua_all)
            row_areas_hdr.addWidget(btn_ua_none)
            av.addLayout(row_areas_hdr)

            self.area_checks[u] = {}
            # 3 columnas de checkboxes para pantalla de escritorio
            row_grid = None
            for idx, area in enumerate(todas_areas):
                if idx % 3 == 0:
                    row_grid = QHBoxLayout()
                    av.addLayout(row_grid)
                chk_a = QCheckBox(area)
                chk_a.setChecked(area in guardadas)
                row_grid.addWidget(chk_a)
                self.area_checks[u][area] = chk_a

            btn_ua_all.clicked.connect(lambda _=False, unit=u: self._set_areas(unit, True))
            btn_ua_none.clicked.connect(lambda _=False, unit=u: self._set_areas(unit, False))

            cv.addWidget(areas_box)
            cont_lay.addWidget(card)

        btn_all.clicked.connect(lambda: self._set_all_units(True))
        btn_none.clicked.connect(lambda: self._set_all_units(False))

        scroll.setWidget(cont)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Importar unidades seleccionadas")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self._validar)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _set_all_units(self, checked: bool):
        for chk in self.unit_checks.values():
            chk.setChecked(checked)

    def _set_areas(self, unit: str, checked: bool):
        for chk in self.area_checks[unit].values():
            chk.setChecked(checked)

    def _validar(self):
        if not self.get_unidades_marcadas():
            QMessageBox.warning(self, "Aviso", "Selecciona al menos un grupo para importar.")
            return
        self.accept()

    def get_unidades_marcadas(self) -> set[str]:
        return {u for u, chk in self.unit_checks.items() if chk.isChecked()}

    def get_areas_por_unidad(self) -> dict[str, set[str]]:
        return {
            u: {a for a, chk in checks.items() if chk.isChecked()}
            for u, checks in self.area_checks.items()
            if self.unit_checks[u].isChecked()
        }


class SelectorDocenteFetDialog(QDialog):
    def __init__(self, docentes: list[str], docente_inicial: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("¿Quién eres en este horario FET?")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Selecciona tu nombre de la columna 'Teachers' para extraer tu horario:"))

        self.cmb = QComboBox()
        for d in docentes:
            self.cmb.addItem(d)
        idx = self.cmb.findText(docente_inicial, Qt.MatchFlag.MatchFixedString)
        if idx >= 0:
            self.cmb.setCurrentIndex(idx)
        layout.addWidget(self.cmb)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Importar mi horario")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_docente(self) -> str:
        return self.cmb.currentText().strip()
