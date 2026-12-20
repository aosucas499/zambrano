from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import csv_parser, exporters, seneca_assistant, seneca_csv_importer
from ..database import DatabaseManager
from ..models import ActividadEvaluacion, Alumno
from .dialogs import CalificarAlumnoDialog, CrearActividadDialog, GestionActividadesDialog
from .seneca_assistant_dialog import SenecaAssistantDialog


class EvaluacionView(QWidget):
    def __init__(
        self,
        db: DatabaseManager,
        on_toast: Callable[[str], None],
        on_ir_a_importar: Callable[[], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.db = db
        self.on_toast = on_toast
        self.on_ir_a_importar = on_ir_a_importar

        self.modo = "GLOBAL"  # GLOBAL o SDA
        self.unidad_sda = "SA1"
        self.grupo_seleccionado = ""
        self.area_seleccionada = ""
        self._alumnos_cache: list[Alumno] = []
        self._actividades_cache: list[ActividadEvaluacion] = []

        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(16, 12, 16, 12)
        main_lay.setSpacing(10)

        # Pestañas internas: Registro Global vs Por SdAs
        self.mode_tabs = QTabWidget()
        self.mode_tabs.setMaximumHeight(42)
        self.mode_tabs.addTab(QWidget(), "📊 Registro Global (Criterios y Medias)")
        self.mode_tabs.addTab(QWidget(), "📂 Por SdAs (Actividades)")
        self.mode_tabs.currentChanged.connect(self._on_mode_tab_changed)
        main_lay.addWidget(self.mode_tabs)

        # Barra de filtros + acciones
        filter_card = QFrame()
        filter_card.setProperty("class", "card")
        f_lay = QVBoxLayout(filter_card)
        f_lay.setContentsMargins(14, 10, 14, 10)
        f_lay.setSpacing(8)

        row_filters = QHBoxLayout()
        row_filters.addWidget(QLabel("<b>Grupo:</b>"))
        self.cmb_grupo = QComboBox()
        self.cmb_grupo.setMinimumWidth(160)
        self.cmb_grupo.currentTextChanged.connect(self._on_grupo_changed)
        row_filters.addWidget(self.cmb_grupo)

        row_filters.addSpacing(12)
        row_filters.addWidget(QLabel("<b>Área:</b>"))
        self.cmb_area = QComboBox()
        self.cmb_area.setMinimumWidth(160)
        self.cmb_area.currentTextChanged.connect(self._on_area_changed)
        row_filters.addWidget(self.cmb_area)

        self.lbl_sda = QLabel("<b>SdA:</b>")
        self.cmb_sda = QComboBox()
        for i in range(1, 13):
            self.cmb_sda.addItem(f"SdA {i}", f"SA{i}")
        self.cmb_sda.currentIndexChanged.connect(self._on_sda_changed)
        row_filters.addSpacing(12)
        row_filters.addWidget(self.lbl_sda)
        row_filters.addWidget(self.cmb_sda)

        row_filters.addStretch()
        btn_gear = QPushButton("⚙ Gestión de Actividades")
        btn_gear.setProperty("class", "outlinedBtn")
        btn_gear.clicked.connect(self.abrir_gestion_actividades)
        row_filters.addWidget(btn_gear)
        f_lay.addLayout(row_filters)

        # Barra dedicada de acciones según modo
        self.bar_global = QFrame()
        self.bar_global.setProperty("class", "cardInfo")
        bg_lay = QHBoxLayout(self.bar_global)
        bg_lay.setContentsMargins(12, 8, 12, 8)
        bg_lay.setSpacing(8)
        self.lbl_global_info = QLabel()
        btn_seneca_web_global = QPushButton("🌐 Volcar en Séneca")
        btn_seneca_web_global.setProperty("class", "tealBtn")
        btn_seneca_web_global.clicked.connect(self._abrir_asistente_seneca_global)
        btn_seneca_global = QPushButton("📋 Copiar Séneca / Exportar CSV")
        btn_seneca_global.setProperty("class", "amberBtn")
        btn_seneca_global.clicked.connect(self._exportar_seneca_global)
        btn_pdf_global = QPushButton("📄 Informe PDF Global")
        btn_pdf_global.setProperty("class", "primaryBtn")
        btn_pdf_global.clicked.connect(self._exportar_pdf_global)
        bg_lay.addWidget(self.lbl_global_info, 1)
        bg_lay.addWidget(btn_seneca_web_global)
        bg_lay.addWidget(btn_seneca_global)
        bg_lay.addWidget(btn_pdf_global)
        f_lay.addWidget(self.bar_global)

        self.bar_sda = QWidget()
        bs_lay = QHBoxLayout(self.bar_sda)
        bs_lay.setContentsMargins(0, 0, 0, 0)
        self.btn_nueva_act = QPushButton("+ Nueva Actividad")
        self.btn_nueva_act.setProperty("class", "primaryBtn")
        self.btn_nueva_act.clicked.connect(self._abrir_nueva_actividad)
        btn_seneca_web = QPushButton("🌐 Volcar en Séneca")
        btn_seneca_web.setProperty("class", "tealBtn")
        btn_seneca_web.clicked.connect(self._abrir_asistente_seneca)
        btn_seneca = QPushButton("📋 Copiar Séneca / Exportar CSV")
        btn_seneca.setProperty("class", "amberBtn")
        btn_seneca.clicked.connect(self._exportar_seneca)
        btn_importar_csv = QPushButton("📥 Importar CSV notas")
        btn_importar_csv.setProperty("class", "outlinedBtn")
        btn_importar_csv.setToolTip("Importar notas desde un CSV con columnas 'Apellidos, Nombre' y el nombre de la actividad")
        btn_importar_csv.clicked.connect(self._importar_seneca_csv)
        bs_lay.addWidget(self.btn_nueva_act)
        bs_lay.addWidget(btn_seneca_web)
        bs_lay.addWidget(btn_seneca)
        bs_lay.addWidget(btn_importar_csv)
        bs_lay.addStretch()
        f_lay.addWidget(self.bar_sda)

        main_lay.addWidget(filter_card)

        # Estado vacío o tabla matricial
        self.empty_card = QFrame()
        self.empty_card.setProperty("class", "card")
        ev = QVBoxLayout(self.empty_card)
        ev.setContentsMargins(30, 30, 30, 30)
        ev.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_empty_title = QLabel()
        self.lbl_empty_title.setStyleSheet("font-size:16px; font-weight:700;")
        self.lbl_empty_desc = QLabel()
        self.lbl_empty_desc.setStyleSheet("color:#64748B;")
        self.btn_empty_action = QPushButton()
        self.btn_empty_action.setProperty("class", "primaryBtn")
        self.btn_empty_action.clicked.connect(self._on_empty_action)
        ev.addWidget(self.lbl_empty_title, 0, Qt.AlignmentFlag.AlignCenter)
        ev.addWidget(self.lbl_empty_desc, 0, Qt.AlignmentFlag.AlignCenter)
        ev.addSpacing(8)
        ev.addWidget(self.btn_empty_action, 0, Qt.AlignmentFlag.AlignCenter)
        main_lay.addWidget(self.empty_card)

        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(False)
        self.table.cellClicked.connect(self._on_cell_clicked)
        main_lay.addWidget(self.table, 1)

        self.refresh()

    def _on_mode_tab_changed(self, idx: int):
        self.modo = "GLOBAL" if idx == 0 else "SDA"
        self._render_contenido()

    def _on_grupo_changed(self, texto: str):
        if not texto:
            return
        self.grupo_seleccionado = texto
        self._poblar_areas()
        self._render_contenido()

    def _on_area_changed(self, texto: str):
        if not texto:
            return
        self.area_seleccionada = texto
        self._render_contenido()

    def _on_sda_changed(self, idx: int):
        code = self.cmb_sda.itemData(idx)
        if code:
            self.unidad_sda = str(code)
            self._render_contenido()

    def refresh(self):
        grupos = self.db.get_todas_unidades()
        self.cmb_grupo.blockSignals(True)
        self.cmb_grupo.clear()
        for g in grupos:
            self.cmb_grupo.addItem(g)
        if grupos:
            if self.grupo_seleccionado not in grupos:
                self.grupo_seleccionado = grupos[0]
            self.cmb_grupo.setCurrentText(self.grupo_seleccionado)
        else:
            self.grupo_seleccionado = ""
        self.cmb_grupo.blockSignals(False)

        self._poblar_areas()
        self._render_contenido()

    def _poblar_areas(self):
        areas = self.db.get_areas_disponibles(self.grupo_seleccionado)
        self.cmb_area.blockSignals(True)
        self.cmb_area.clear()
        for a in areas:
            self.cmb_area.addItem(a)
        if areas:
            if self.area_seleccionada not in areas:
                self.area_seleccionada = areas[0]
            self.cmb_area.setCurrentText(self.area_seleccionada)
        else:
            self.area_seleccionada = ""
        self.cmb_area.blockSignals(False)

    def _render_contenido(self):
        es_sda = self.modo == "SDA"
        self.lbl_sda.setVisible(es_sda)
        self.cmb_sda.setVisible(es_sda)
        self.bar_sda.setVisible(es_sda)
        self.bar_global.setVisible(not es_sda)

        sda_lbl = self.unidad_sda.replace("SA", "SdA ")
        self.btn_nueva_act.setText(f"+ Nueva Actividad en {sda_lbl}")

        grupos = self.db.get_todas_unidades()
        alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
        self._alumnos_cache = alumnos

        if not grupos and not alumnos:
            self.table.hide()
            self.empty_card.show()
            self.lbl_empty_title.setText("Importar Alumnado")
            self.lbl_empty_desc.setText(
                "Para evaluar criterios y generar informes, importa primero tu alumnado de Séneca (RegAlum.csv o RegMisAlu.csv) o abre una Copia de Seguridad (.json)."
            )
            self.btn_empty_action.setText("Ir a Importar Archivos")
            self._empty_mode = "IMPORTAR"
            return

        criterios = self.db.get_criterios_filtrados(self.area_seleccionada, self.grupo_seleccionado)
        notas = self.db.get_todas_notas_directo()

        if self.modo == "GLOBAL":
            self.lbl_global_info.setText(
                f"<b>Registro Global de Criterios y Medias</b><br>"
                f"<span style='font-size:12px;'>Grupo: {self.grupo_seleccionado or 'Todos'} · Área: {self.area_seleccionada} ({len(alumnos)} alumnos)</span>"
            )
            if not alumnos or not criterios:
                self.table.hide()
                self.empty_card.show()
                self.lbl_empty_title.setText("Sin datos suficientes para la tabla global")
                self.lbl_empty_desc.setText(
                    f"No hay alumnado o criterios registrados para {self.area_seleccionada} en {self.grupo_seleccionado}."
                )
                self.btn_empty_action.setText("Ir a Importar Archivos")
                self._empty_mode = "IMPORTAR"
                return

            self.empty_card.hide()
            self.table.show()
            self._poblar_tabla_global(alumnos, criterios, notas)
        else:
            actividades = self.db.get_actividades_sda(self.unidad_sda, self.grupo_seleccionado, self.area_seleccionada)
            self._actividades_cache = actividades
            if not actividades:
                self.table.hide()
                self.empty_card.show()
                self.lbl_empty_title.setText(f"Sin actividades creadas en {sda_lbl}")
                self.lbl_empty_desc.setText("Pulsa '+ Nueva Actividad' para crear una actividad evaluable y asignarle criterios oficiales.")
                self.btn_empty_action.setText(f"+ Crear Actividad en {sda_lbl}")
                self._empty_mode = "NUEVA_ACT"
                return

            self.empty_card.hide()
            self.table.show()
            self._poblar_tabla_sda(alumnos, actividades, notas)

    def _on_empty_action(self):
        if getattr(self, "_empty_mode", "") == "NUEVA_ACT":
            self._abrir_nueva_actividad()
        else:
            self.on_ir_a_importar()

    def _poblar_tabla_global(self, alumnos: list[Alumno], criterios, notas):
        self.table.clear()
        self.table.setRowCount(len(alumnos))
        self.table.setColumnCount(2 + len(criterios))

        headers = [f"Alumnado ({len(alumnos)})", "MEDIA"] + [f"{c.codigo}\nCE {c.ceNumero}" for c in criterios]
        self.table.setHorizontalHeaderLabels(headers)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(0, 230)
        self.table.setColumnWidth(1, 86)
        for col in range(2, 2 + len(criterios)):
            self.table.setColumnWidth(col, 72)

        filas = self.db.calcular_filas_globales(alumnos, criterios, notas)

        for r_idx, fila in enumerate(filas):
            self.table.setRowHeight(r_idx, 38)
            item_nom = QTableWidgetItem(f"{r_idx + 1}. {fila.alumno.nombre_seneca}")
            item_nom.setFont(QFont("Sans Serif", 10, QFont.Weight.Bold))
            self.table.setItem(r_idx, 0, item_nom)

            # Columna Media Global inmediatamente al lado del alumno
            if fila.mediaGlobal is not None:
                it_m = QTableWidgetItem(f"{fila.mediaGlobal:.2f}")
                it_m.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it_m.setFont(QFont("Sans Serif", 10, QFont.Weight.Bold))
                if fila.mediaGlobal >= 5.0:
                    it_m.setBackground(QBrush(QColor("#D1FAE5")))
                    it_m.setForeground(QBrush(QColor("#065F46")))
                else:
                    it_m.setBackground(QBrush(QColor("#FEE2E2")))
                    it_m.setForeground(QBrush(QColor("#991B1B")))
            else:
                it_m = QTableWidgetItem("—")
                it_m.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                it_m.setForeground(QBrush(QColor("#94A3B8")))
            self.table.setItem(r_idx, 1, it_m)

            # Columnas de criterios hacia la derecha
            for c_idx, crit in enumerate(criterios):
                media_c = fila.mediasCriterios.get(crit.codigo)
                if media_c is not None:
                    it_c = QTableWidgetItem(f"{media_c:.1f}")
                    it_c.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    it_c.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
                    if media_c >= 5.0:
                        it_c.setBackground(QBrush(QColor("#E8F5E9")))
                        it_c.setForeground(QBrush(QColor("#1B5E20")))
                    else:
                        it_c.setBackground(QBrush(QColor("#FFEBEE")))
                        it_c.setForeground(QBrush(QColor("#B71C1C")))
                else:
                    it_c = QTableWidgetItem("—")
                    it_c.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    it_c.setForeground(QBrush(QColor("#94A3B8")))
                it_c.setToolTip(f"{crit.codigo}: {crit.descripcion}")
                self.table.setItem(r_idx, 2 + c_idx, it_c)

    def _poblar_tabla_sda(self, alumnos: list[Alumno], actividades: list[ActividadEvaluacion], notas):
        self.table.clear()
        self.table.setRowCount(len(alumnos))
        self.table.setColumnCount(1 + len(actividades))

        headers = [f"Alumnado ({len(alumnos)})"] + [act.nombre for act in actividades]
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setColumnWidth(0, 230)
        for col in range(1, 1 + len(actividades)):
            self.table.setColumnWidth(col, 150)

        for r_idx, al in enumerate(alumnos):
            self.table.setRowHeight(r_idx, 40)
            item_nom = QTableWidgetItem(f"{r_idx + 1}. {al.nombre_seneca}")
            item_nom.setFont(QFont("Sans Serif", 10, QFont.Weight.Bold))
            self.table.setItem(r_idx, 0, item_nom)

            al_low = al.nombreCompleto.lower()
            for a_idx, act in enumerate(actividades):
                notas_act = [
                    n for n in notas
                    if n.alumnoNombre.lower() == al_low and n.actividadId == act.id
                ]
                valores = [float(n.valor) for n in notas_act if n.valor is not None]
                if valores:
                    media_act = sum(valores) / len(valores)
                    texto = " · ".join(f"{v:.1f}" for v in valores)
                    it = QTableWidgetItem(texto)
                    it.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
                    if media_act >= 5.0:
                        it.setBackground(QBrush(QColor("#E8F5E9")))
                        it.setForeground(QBrush(QColor("#1B5E20")))
                    else:
                        it.setBackground(QBrush(QColor("#FFEBEE")))
                        it.setForeground(QBrush(QColor("#B71C1C")))
                else:
                    it = QTableWidgetItem("— (clic para calificar)")
                    it.setForeground(QBrush(QColor("#94A3B8")))
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(r_idx, 1 + a_idx, it)

    def _on_cell_clicked(self, row: int, col: int):
        if self.modo != "SDA":
            self.on_toast("Para poner o editar notas, cambia a la pestaña 'Por SdAs (Actividades)'")
            return
        act_idx = 0 if col == 0 else (col - 1)
        if row < len(self._alumnos_cache) and 0 <= act_idx < len(self._actividades_cache):
            al = self._alumnos_cache[row]
            act = self._actividades_cache[act_idx]
            criterios = self.db.get_criterios_filtrados(
                act.area or self.area_seleccionada,
                act.grupo or self.grupo_seleccionado,
            )
            notas = self.db.get_todas_notas_directo()

            def _guardar_y_navegar(alumno_previo: Alumno, mapa_notas, _nuevo: Alumno):
                self.db.guardar_calificaciones_alumno(alumno_previo.nombreCompleto, act, mapa_notas)
                self._render_contenido()
                self.on_toast(f"Notas de {alumno_previo.nombre_seneca} guardadas")
                return self.db.get_todas_notas_directo()

            dlg = CalificarAlumnoDialog(
                al,
                act,
                criterios,
                notas,
                alumnos_lista=self._alumnos_cache,
                on_guardar_y_navegar=_guardar_y_navegar,
                parent=self,
            )
            if dlg.exec() == QDialog.DialogCode.Accepted:
                al_final = dlg.get_alumno()
                self.db.guardar_calificaciones_alumno(al_final.nombreCompleto, act, dlg.get_notas())
                self._render_contenido()
                self.on_toast(f"Notas de {al_final.nombre_seneca} guardadas")

    def _abrir_nueva_actividad(self):
        criterios = self.db.get_criterios_filtrados(self.area_seleccionada, self.grupo_seleccionado)
        curso_num = csv_parser.extraer_curso_numero(self.grupo_seleccionado)
        existentes = self.db.get_todas_actividades_directo()
        dlg = CrearActividadDialog(
            unidad_sda=self.unidad_sda,
            area=self.area_seleccionada,
            curso=curso_num,
            grupo=self.grupo_seleccionado,
            criterios=criterios,
            actividades_existentes=existentes,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            cods = dlg.get_criterios_seleccionados()
            nueva = ActividadEvaluacion(
                nombre=dlg.get_nombre(),
                area=self.area_seleccionada,
                curso=curso_num,
                grupo=self.grupo_seleccionado,
                unidadSda=self.unidad_sda,
                criteriosCodigosJson=json.dumps(cods, ensure_ascii=False),
            )
            alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
            try:
                self.db.crear_actividad(nueva, cods, alumnos)
            except ValueError as err:
                QMessageBox.warning(self, "Nombre duplicado", str(err))
                return
            self._render_contenido()
            sda_lbl = self.unidad_sda.replace("SA", "SdA ")
            self.on_toast(f"Actividad '{nueva.nombre}' creada en {sda_lbl}")

    def abrir_gestion_actividades(self):
        dlg = GestionActividadesDialog(
            self.db,
            on_deleted=lambda msg: (self._render_contenido(), self.on_toast(msg)),
            on_duplicated=lambda msg: (self._render_contenido(), self.on_toast(msg)),
            on_edited=lambda msg: (self._render_contenido(), self.on_toast(msg)),
            on_copied_next_sda=lambda msg: (self._render_contenido(), self.on_toast(msg)),
            grupo_inicial=self.grupo_seleccionado,
            area_inicial=self.area_seleccionada,
            sda_inicial=self.unidad_sda,
            parent=self,
        )
        dlg.exec()

    def _abrir_asistente_seneca(self):
        alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
        actividades = self.db.get_actividades_sda(self.unidad_sda, self.grupo_seleccionado, self.area_seleccionada)
        criterios = self.db.get_criterios_filtrados(self.area_seleccionada, self.grupo_seleccionado)
        notas = self.db.get_todas_notas_directo()
        dlg = SenecaAssistantDialog(
            unidad_sda=self.unidad_sda,
            area=self.area_seleccionada,
            grupo=self.grupo_seleccionado,
            alumnos=alumnos,
            actividades=actividades,
            criterios_catalogo=criterios,
            notas=notas,
            on_toast=self.on_toast,
            parent=self,
        )
        dlg.exec()

    def _exportar_seneca(self):
        alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
        actividades = self.db.get_actividades_sda(self.unidad_sda, self.grupo_seleccionado, self.area_seleccionada)
        notas = self.db.get_todas_notas_directo()
        tsv_str, _ = exporters.construir_datos_seneca_sda(alumnos, actividades, notas)
        QGuiApplication.clipboard().setText(tsv_str)

        sugerido = exporters.nombre_sugerido_seneca_csv(self.area_seleccionada, self.grupo_seleccionado, self.unidad_sda)
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar CSV para Séneca / LibreOffice", str(Path.home() / sugerido), "Archivos CSV (*.csv)"
        )
        if ruta:
            exporters.exportar_seneca_csv(ruta, alumnos, actividades, notas)
            self.on_toast("Tabla copiada al portapapeles y CSV guardado para Séneca")
        else:
            self.on_toast("Tabla tabulada copiada al portapapeles para pegar en Séneca / Calc")

    def _importar_seneca_csv(self):
        actividades = self.db.get_actividades_sda(self.unidad_sda, self.grupo_seleccionado, self.area_seleccionada)
        if not actividades:
            QMessageBox.information(
                self,
                "Sin actividades",
                "Crea primero la actividad en esta SdA antes de importar notas desde CSV.",
            )
            return

        act_objetivo = self._seleccionar_actividad_destino_csv(actividades)
        if act_objetivo is None:
            return

        ruta, _ = QFileDialog.getOpenFileName(
            self,
            f"Importar notas CSV para '{act_objetivo.nombre}'",
            str(Path.home()),
            "Archivos CSV (*.csv *.tsv *.txt);;Todos los archivos (*)",
        )
        if not ruta:
            return

        try:
            raw_bytes = Path(ruta).read_bytes()
        except Exception as exc:
            QMessageBox.critical(self, "Error leyendo archivo", f"No se pudo leer el archivo CSV:\n{exc}")
            return

        alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
        resultado = seneca_csv_importer.importar_notas_actividad_csv(raw_bytes, act_objetivo, alumnos)
        if not resultado.ok:
            QMessageBox.warning(self, "CSV no compatible", resultado.mensaje_error)
            return

        if resultado.alumnos_actualizados == 0:
            QMessageBox.information(
                self,
                "Sin notas importadas",
                "Las columnas coincidieron, pero no se encontraron notas numéricas válidas para el alumnado del grupo.",
            )
            return

        self.db.importar_notas_actividad_batch(act_objetivo, resultado.notas_por_alumno)
        self._render_contenido()
        aviso_extra = (
            f" ({len(resultado.no_encontrados)} alumno/s no encontrados)"
            if resultado.no_encontrados
            else ""
        )
        self.on_toast(
            f"Notas importadas en '{act_objetivo.nombre}': {resultado.alumnos_actualizados} alumnos{aviso_extra}"
        )
        if resultado.no_encontrados:
            muestra = "\n".join(f"• {n}" for n in resultado.no_encontrados[:10])
            QMessageBox.information(
                self,
                "Importación completada con avisos",
                f"Se importaron notas para {resultado.alumnos_actualizados} alumnos.\n\n"
                f"Alumnado del CSV no encontrado en {self.grupo_seleccionado}:\n{muestra}",
            )

    def _seleccionar_actividad_destino_csv(
        self, actividades: list[ActividadEvaluacion]
    ) -> ActividadEvaluacion | None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Importar notas desde CSV")
        dlg.setMinimumWidth(440)
        lay = QVBoxLayout(dlg)
        lay.addWidget(
            QLabel(
                "Selecciona la actividad creada donde deseas importar las notas.\n"
                "El CSV debe tener las columnas exactas 'Apellidos, Nombre' y el nombre de la actividad:"
            )
        )
        cmb = QComboBox()
        for act in actividades:
            try:
                num_crit = len(json.loads(act.criteriosCodigosJson or "[]"))
            except Exception:
                num_crit = 0
            cmb.addItem(f"{act.nombre} ({num_crit} criterios)", act)
        lay.addWidget(cmb)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Elegir archivo CSV...")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay.addWidget(buttons)

        if dlg.exec() == QDialog.DialogCode.Accepted:
            return cmb.currentData()
        return None

    def _abrir_asistente_seneca_global(self):
        alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
        if not alumnos:
            QMessageBox.information(self, "Sin alumnado", "No hay alumnado en el grupo seleccionado para volcar notas.")
            return
        criterios = self.db.get_criterios_filtrados(self.area_seleccionada, self.grupo_seleccionado)
        if not criterios:
            QMessageBox.information(self, "Sin criterios", "No hay criterios disponibles para el área seleccionada.")
            return
        notas = self.db.get_todas_notas_directo()
        filas = self.db.calcular_filas_globales(alumnos, criterios, notas)
        curso_num = csv_parser.extraer_curso_numero(self.grupo_seleccionado)
        acts_globales, notas_globales = seneca_assistant.preparar_datos_asistente_global(
            area=self.area_seleccionada,
            curso=curso_num,
            grupo=self.grupo_seleccionado,
            criterios=criterios,
            filas_globales=filas,
        )
        dlg = SenecaAssistantDialog(
            unidad_sda="GLOBAL",
            area=self.area_seleccionada,
            grupo=self.grupo_seleccionado,
            alumnos=alumnos,
            actividades=acts_globales,
            criterios_catalogo=criterios,
            notas=notas_globales,
            on_toast=self.on_toast,
            parent=self,
        )
        dlg.exec()

    def _exportar_seneca_global(self):
        alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
        if not alumnos:
            QMessageBox.information(self, "Sin alumnado", "No hay alumnado en el grupo seleccionado para exportar.")
            return
        criterios = self.db.get_criterios_filtrados(self.area_seleccionada, self.grupo_seleccionado)
        if not criterios:
            QMessageBox.information(self, "Sin criterios", "No hay criterios disponibles para el área seleccionada.")
            return
        notas = self.db.get_todas_notas_directo()
        filas = self.db.calcular_filas_globales(alumnos, criterios, notas)
        tsv_str, _ = exporters.construir_datos_seneca_global(criterios, filas)
        QGuiApplication.clipboard().setText(tsv_str)

        sugerido = exporters.nombre_sugerido_seneca_global_csv(self.area_seleccionada, self.grupo_seleccionado)
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar CSV Global para Séneca / LibreOffice", str(Path.home() / sugerido), "Archivos CSV (*.csv)"
        )
        if ruta:
            exporters.exportar_seneca_global_csv(ruta, criterios, filas)
            self.on_toast("Registro Global copiado al portapapeles y CSV guardado para Séneca")
        else:
            self.on_toast("Registro Global tabulado copiado al portapapeles para pegar en Séneca / Calc")

    def _exportar_pdf_global(self):
        alumnos = self.db.get_alumnos_evaluacion(self.grupo_seleccionado)
        if not alumnos:
            QMessageBox.information(self, "Sin alumnado", "No hay alumnado en el grupo seleccionado para generar el informe.")
            return
        criterios = self.db.get_criterios_filtrados(self.area_seleccionada, self.grupo_seleccionado)
        notas = self.db.get_todas_notas_directo()
        filas = self.db.calcular_filas_globales(alumnos, criterios, notas)
        curso_num = csv_parser.extraer_curso_numero(self.grupo_seleccionado)

        clean_area = self.area_seleccionada.replace(" ", "_")
        clean_grupo = self.grupo_seleccionado.replace(" ", "_")
        sugerido = f"Informe_Global_{clean_area}_{clean_grupo}.pdf"
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar Informe Global PDF", str(Path.home() / sugerido), "Archivos PDF (*.pdf)"
        )
        if not ruta:
            return
        out = exporters.generar_pdf_global(
            ruta, self.area_seleccionada, curso_num, self.grupo_seleccionado, criterios, filas
        )
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        self.on_toast(f"Informe PDF Global generado: {out.name}")
