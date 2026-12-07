from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import seneca_assistant
from ..models import ActividadEvaluacion, Alumno, CriterioEvaluacion, NotaEvaluacion
from ..seneca_assistant import (
    CRITERIO_TODOS,
    URL_PORTAL_DOCENTE,
    URL_SENECA_PORTAL,
    AlumnoNotaVolcado,
    FormatoNotaSeneca,
    SenecaVolcadoResultado,
)

try:
    from PySide6.QtWebEngineCore import QWebEngineProfile
    from PySide6.QtWebEngineWidgets import QWebEngineView

    HAS_WEBENGINE = True
except Exception:
    QWebEngineProfile = None  # type: ignore[assignment]
    QWebEngineView = None  # type: ignore[assignment]
    HAS_WEBENGINE = False


class SenecaAssistantDialog(QDialog):
    def __init__(
        self,
        unidad_sda: str,
        area: str,
        grupo: str,
        alumnos: list[Alumno],
        actividades: list[ActividadEvaluacion],
        criterios_catalogo: list[CriterioEvaluacion],
        notas: list[NotaEvaluacion],
        on_toast: Callable[[str], None],
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.unidad_sda = unidad_sda
        self.area = area
        self.grupo = grupo
        self.alumnos = alumnos
        self.actividades = actividades
        self.criterios_catalogo = {c.codigo: c for c in criterios_catalogo}
        self.notas = notas
        self.on_toast = on_toast

        self._filas_actuales: list[AlumnoNotaVolcado] = []
        self._criterios_act_actual: list[str] = []
        self._ultimo_resultado: SenecaVolcadoResultado | None = None

        self.setWindowTitle("Asistente Web de Volcado al Cuaderno de Séneca")
        self.resize(1320, 840)

        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(12, 12, 12, 12)
        root_lay.setSpacing(8)

        # Cabecera informativa
        hdr = QFrame()
        hdr.setProperty("class", "cardInfo")
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(12, 8, 12, 8)
        sda_lbl = unidad_sda.replace("SA", "SdA ")
        lbl_title = QLabel(
            f"<b style='font-size:15px;'>Asistente Web de Séneca</b> &nbsp;•&nbsp; "
            f"{sda_lbl} · {area} · {grupo or 'Todos'}"
        )
        lbl_tip = QLabel(
            "Inicia sesión en Séneca, abre tu actividad o calificación criterial y pulsa 'Volcar notas en esta pantalla'."
        )
        lbl_tip.setStyleSheet("color:#475569; font-size:12px;")
        col_hdr = QVBoxLayout()
        col_hdr.addWidget(lbl_title)
        col_hdr.addWidget(lbl_tip)
        hdr_lay.addLayout(col_hdr, 1)

        self.btn_toggle_panel = QPushButton("◧ Ocultar panel")
        self.btn_toggle_panel.setProperty("class", "outlinedBtn")
        self.btn_toggle_panel.clicked.connect(self._toggle_panel)
        hdr_lay.addWidget(self.btn_toggle_panel)
        root_lay.addWidget(hdr)

        # Divisor principal: Panel Izquierdo (Controles + Preview) | Panel Derecho (Navegador)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        self.left_panel = QFrame()
        self.left_panel.setProperty("class", "card")
        self.left_panel.setMinimumWidth(330)
        self.left_panel.setMaximumWidth(460)
        l_lay = QVBoxLayout(self.left_panel)
        l_lay.setContentsMargins(12, 12, 12, 12)
        l_lay.setSpacing(8)

        l_lay.addWidget(QLabel("<b>1. Actividad y Criterio a volcar:</b>"))
        self.cmb_actividad = QComboBox()
        for act in self.actividades:
            self.cmb_actividad.addItem(act.nombre, act.id)
        self.cmb_actividad.currentIndexChanged.connect(self._on_actividad_changed)
        l_lay.addWidget(self.cmb_actividad)

        self.cmb_criterio = QComboBox()
        self.cmb_criterio.currentIndexChanged.connect(self._refrescar_preview)
        l_lay.addWidget(self.cmb_criterio)

        self.lbl_criterio_desc = QLabel()
        self.lbl_criterio_desc.setWordWrap(True)
        self.lbl_criterio_desc.setStyleSheet("color:#64748B; font-size:11px;")
        l_lay.addWidget(self.lbl_criterio_desc)

        row_fmt = QHBoxLayout()
        row_fmt.addWidget(QLabel("<b>Formato:</b>"))
        self.cmb_formato = QComboBox()
        for fmt in FormatoNotaSeneca:
            self.cmb_formato.addItem(fmt.etiqueta, fmt)
        self.cmb_formato.setCurrentIndex(0)  # Coma (8,5) por defecto
        self.cmb_formato.currentIndexChanged.connect(self._refrescar_preview)
        row_fmt.addWidget(self.cmb_formato, 1)
        l_lay.addLayout(row_fmt)

        row_col = QHBoxLayout()
        row_col.addWidget(QLabel("<b>Columna destino:</b>"))
        self.cmb_columna = QComboBox()
        self.cmb_columna.addItem("Auto (cabecera o única)", 0)
        for i in range(1, 9):
            self.cmb_columna.addItem(f"Columna {i}", i)
        row_col.addWidget(self.cmb_columna, 1)
        l_lay.addLayout(row_col)

        self.lbl_resumen_notas = QLabel()
        self.lbl_resumen_notas.setStyleSheet("color:#1565C0; font-weight:700; font-size:12px;")
        l_lay.addWidget(self.lbl_resumen_notas)

        self.preview_table = QTableWidget()
        self.preview_table.setColumnCount(2)
        self.preview_table.setHorizontalHeaderLabels(["Alumnado", "Nota"])
        self.preview_table.verticalHeader().setVisible(False)
        self.preview_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.preview_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.preview_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.preview_table.setColumnWidth(1, 90)
        l_lay.addWidget(self.preview_table, 1)

        self.btn_volcar = QPushButton("🚀 Volcar notas en esta pantalla")
        self.btn_volcar.setProperty("class", "primaryBtn")
        self.btn_volcar.setMinimumHeight(42)
        self.btn_volcar.clicked.connect(self._volcar_en_web)
        l_lay.addWidget(self.btn_volcar)

        self.lbl_estado_volcado = QLabel()
        self.lbl_estado_volcado.setWordWrap(True)
        self.lbl_estado_volcado.hide()
        l_lay.addWidget(self.lbl_estado_volcado)

        # Respaldo para navegador externo (Chrome / Firefox con certificado digital)
        lbl_ext = QLabel("¿Usas certificado digital en Chrome o Firefox?")
        lbl_ext.setStyleSheet("color:#64748B; font-size:11px; margin-top:4px;")
        l_lay.addWidget(lbl_ext)

        row_ext = QHBoxLayout()
        self.btn_copy_col = QPushButton("📋 Copiar columna")
        self.btn_copy_col.setProperty("class", "outlinedBtn")
        self.btn_copy_col.clicked.connect(self._copiar_columna)
        self.btn_copy_js = QPushButton("🧩 Copiar script JS")
        self.btn_copy_js.setProperty("class", "outlinedBtn")
        self.btn_copy_js.setToolTip("Copia el script para pegarlo en la consola F12 de Chrome/Firefox")
        self.btn_copy_js.clicked.connect(self._copiar_script_externo)
        row_ext.addWidget(self.btn_copy_col)
        row_ext.addWidget(self.btn_copy_js)
        l_lay.addLayout(row_ext)

        # Panel Derecho: Navegador QtWebEngine integrado
        right_panel = QFrame()
        right_panel.setProperty("class", "card")
        r_lay = QVBoxLayout(right_panel)
        r_lay.setContentsMargins(8, 8, 8, 8)
        r_lay.setSpacing(6)

        nav_bar = QHBoxLayout()
        self.btn_back = QPushButton("←")
        self.btn_back.setFixedWidth(36)
        self.btn_fwd = QPushButton("→")
        self.btn_fwd.setFixedWidth(36)
        self.btn_reload = QPushButton("↻")
        self.btn_reload.setFixedWidth(36)
        self.btn_home_seneca = QPushButton("🏫 Séneca")
        self.btn_home_docente = QPushButton("Portal Docente")
        self.txt_url = QLineEdit(URL_SENECA_PORTAL)
        self.txt_url.returnPressed.connect(self._navegar_url)
        btn_ir = QPushButton("Ir")
        btn_ir.clicked.connect(self._navegar_url)

        nav_bar.addWidget(self.btn_back)
        nav_bar.addWidget(self.btn_fwd)
        nav_bar.addWidget(self.btn_reload)
        nav_bar.addWidget(self.btn_home_seneca)
        nav_bar.addWidget(self.btn_home_docente)
        nav_bar.addWidget(self.txt_url, 1)
        nav_bar.addWidget(btn_ir)
        r_lay.addLayout(nav_bar)

        self.progress = QProgressBar()
        self.progress.setMaximumHeight(4)
        self.progress.setTextVisible(False)
        self.progress.hide()
        r_lay.addWidget(self.progress)

        if HAS_WEBENGINE:
            profile_dir = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "cuaderno-zambrano" / "web_profile"
            profile_dir.mkdir(parents=True, exist_ok=True)
            self.web_profile = QWebEngineProfile("CuadernoZambranoSeneca", self)
            self.web_profile.setPersistentStoragePath(str(profile_dir))
            self.web_profile.setCachePath(str(profile_dir / "cache"))

            self.web_view = QWebEngineView(self)
            from PySide6.QtWebEngineCore import QWebEnginePage

            self.web_page = QWebEnginePage(self.web_profile, self.web_view)
            self.web_view.setPage(self.web_page)
            self.web_view.urlChanged.connect(self._on_url_changed)
            self.web_view.loadProgress.connect(self._on_load_progress)
            self.web_view.loadFinished.connect(self._on_load_finished)
            self.btn_back.clicked.connect(self.web_view.back)
            self.btn_fwd.clicked.connect(self.web_view.forward)
            self.btn_reload.clicked.connect(self.web_view.reload)
            self.btn_home_seneca.clicked.connect(lambda: self.web_view.setUrl(QUrl(URL_SENECA_PORTAL)))
            self.btn_home_docente.clicked.connect(lambda: self.web_view.setUrl(QUrl(URL_PORTAL_DOCENTE)))
            self.web_view.setUrl(QUrl(URL_SENECA_PORTAL))
            r_lay.addWidget(self.web_view, 1)
        else:
            self.web_view = None
            self.btn_volcar.setEnabled(False)
            lbl_no_web = QLabel(
                "<h3>Motor web QtWebEngine no disponible en este entorno</h3>"
                "<p>Puedes usar igualmente <b>Copiar columna</b> o <b>Copiar script JS</b> "
                "para volcar las notas directamente en Chrome o Firefox.</p>"
            )
            lbl_no_web.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_no_web.setWordWrap(True)
            r_lay.addWidget(lbl_no_web, 1)

        self.splitter.addWidget(self.left_panel)
        self.splitter.addWidget(right_panel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([360, 940])
        root_lay.addWidget(self.splitter, 1)

        self._on_actividad_changed()

    def _toggle_panel(self) -> None:
        visible = not self.left_panel.isVisible()
        self.left_panel.setVisible(visible)
        self.btn_toggle_panel.setText("◧ Ocultar panel" if visible else "◨ Mostrar panel")

    def _actividad_actual(self) -> ActividadEvaluacion | None:
        act_id = self.cmb_actividad.currentData()
        for act in self.actividades:
            if act.id == act_id:
                return act
        return self.actividades[0] if self.actividades else None

    def _on_actividad_changed(self) -> None:
        act = self._actividad_actual()
        self.cmb_criterio.blockSignals(True)
        self.cmb_criterio.clear()
        if act is None:
            self._criterios_act_actual = []
            self.cmb_criterio.blockSignals(False)
            self._refrescar_preview()
            return
        try:
            cods = [str(c) for c in json.loads(act.criteriosCodigosJson)]
        except Exception:
            cods = []
        self._criterios_act_actual = cods
        for cod in cods:
            self.cmb_criterio.addItem(f"Criterio {cod}", cod)
        if len(cods) > 1:
            self.cmb_criterio.addItem(f"Todos los criterios ({len(cods)} columnas)", CRITERIO_TODOS)
        self.cmb_criterio.blockSignals(False)
        self._refrescar_preview()

    def _refrescar_preview(self) -> None:
        act = self._actividad_actual()
        crit_sel = str(self.cmb_criterio.currentData() or "")
        fmt = self.cmb_formato.currentData() or FormatoNotaSeneca.COMA
        self.cmb_columna.setEnabled(crit_sel != CRITERIO_TODOS)

        if crit_sel == CRITERIO_TODOS:
            self.lbl_criterio_desc.setText("Empareja cada código de criterio con la cabecera de su columna en Séneca.")
        elif crit_sel and crit_sel in self.criterios_catalogo:
            self.lbl_criterio_desc.setText(self.criterios_catalogo[crit_sel].descripcion)
        else:
            self.lbl_criterio_desc.setText("")

        if act is None:
            self._filas_actuales = []
            self.preview_table.setRowCount(0)
            self.lbl_resumen_notas.setText("No hay actividades en esta SdA.")
            self.btn_volcar.setEnabled(False)
            self.btn_copy_col.setEnabled(False)
            self.btn_copy_js.setEnabled(False)
            return

        self._filas_actuales = seneca_assistant.construir_filas_volcado(
            alumnos=self.alumnos,
            actividad=act,
            criterios_actividad=self._criterios_act_actual,
            notas=self.notas,
            formato=fmt,
        )

        if crit_sel == CRITERIO_TODOS:
            con_nota = sum(
                1 for f in self._filas_actuales
                if any(f.notas_por_criterio.get(c) for c in self._criterios_act_actual)
            )
        else:
            con_nota = sum(1 for f in self._filas_actuales if f.notas_por_criterio.get(crit_sel))

        self.lbl_resumen_notas.setText(f"{con_nota} / {len(self._filas_actuales)} alumnos con nota lista")
        self.btn_volcar.setEnabled(HAS_WEBENGINE and con_nota > 0)
        self.btn_copy_col.setEnabled(bool(self._filas_actuales))
        self.btn_copy_js.setEnabled(con_nota > 0)

        self.preview_table.setRowCount(len(self._filas_actuales))
        for idx, fila in enumerate(self._filas_actuales):
            self.preview_table.setRowHeight(idx, 30)
            it_nom = QTableWidgetItem(f"{idx + 1}. {fila.nombre_seneca}")
            self.preview_table.setItem(idx, 0, it_nom)

            if crit_sel == CRITERIO_TODOS:
                val_txt = " · ".join(fila.notas_por_criterio.get(c, "—") for c in self._criterios_act_actual)
            else:
                val_txt = fila.notas_por_criterio.get(crit_sel, "—")

            it_val = QTableWidgetItem(val_txt)
            it_val.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if val_txt != "—":
                it_val.setFont(QFont("Sans Serif", 9, QFont.Weight.Bold))
                it_val.setForeground(QBrush(QColor("#1565C0")))
            else:
                it_val.setForeground(QBrush(QColor("#94A3B8")))
            self.preview_table.setItem(idx, 1, it_val)

    def _navegar_url(self) -> None:
        if not self.web_view:
            return
        raw = self.txt_url.text().strip()
        if not raw:
            raw = URL_SENECA_PORTAL
        elif not raw.startswith(("http://", "https://")):
            raw = "https://" + raw
        self.web_view.setUrl(QUrl(raw))

    def _on_url_changed(self, qurl: QUrl) -> None:
        self.txt_url.setText(qurl.toString())

    def _on_load_progress(self, prog: int) -> None:
        if 0 < prog < 100:
            self.progress.show()
            self.progress.setValue(prog)
        else:
            self.progress.hide()

    def _on_load_finished(self, _ok: bool) -> None:
        self.progress.hide()

    def _volcar_en_web(self) -> None:
        act = self._actividad_actual()
        if not act or not self.web_view:
            return
        crit_sel = str(self.cmb_criterio.currentData() or "")
        col_idx = int(self.cmb_columna.currentData() or 0)
        js = seneca_assistant.generar_script_volcado(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
            columna_indice=col_idx,
            mostrar_toast_en_pagina=False,
        )
        self.web_view.page().runJavaScript(js, self._on_js_volcado_result)

    def _on_js_volcado_result(self, raw_result: object) -> None:
        res = seneca_assistant.parsear_resultado_volcado(raw_result)
        self._ultimo_resultado = res
        self.lbl_estado_volcado.show()

        if res.mensaje_error:
            self.lbl_estado_volcado.setStyleSheet("background:#FEE2E2; color:#991B1B; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(res.mensaje_error)
            return

        if res.multiples_columnas:
            self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(
                f"Se detectaron {res.max_columnas_detectadas} columnas en la tabla. "
                "Elige el número de columna destino arriba y vuelve a pulsar 'Volcar notas'."
            )
            return

        if res.filas_tabla_detectadas == 0:
            self.lbl_estado_volcado.setStyleSheet("background:#FEE2E2; color:#991B1B; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(
                "No se detectó una tabla editable en esta página. Abre el Cuaderno de Clase / Calificación Criterial en Séneca."
            )
            return

        if res.no_encontrados:
            faltan = ", ".join(res.no_encontrados[:5])
            extra = f" (+{len(res.no_encontrados) - 5} más)" if len(res.no_encontrados) > 5 else ""
            self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(
                f"Volcadas {res.rellenados}/{res.total_con_nota} notas. "
                f"Sin coincidencia ({len(res.no_encontrados)}): {faltan}{extra}."
            )
            QMessageBox.information(
                self,
                "Resumen del volcado",
                f"Se rellenaron {res.rellenados} de {res.total_con_nota} notas.\n\n"
                "Alumnado sin coincidencia automática:\n• " + "\n• ".join(res.no_encontrados),
            )
            return

        self.lbl_estado_volcado.setStyleSheet("background:#D1FAE5; color:#065F46; padding:8px; border-radius:6px; font-weight:600;")
        self.lbl_estado_volcado.setText(
            f"✅ {res.rellenados}/{res.total_con_nota} notas volcadas en verde. Revisa y pulsa Guardar en Séneca."
        )
        self.on_toast(f"{res.rellenados} notas volcadas en Séneca")

    def _copiar_columna(self) -> None:
        crit_sel = str(self.cmb_criterio.currentData() or "")
        txt = seneca_assistant.construir_texto_columna_criterio(
            filas=self._filas_actuales,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
        )
        QGuiApplication.clipboard().setText(txt)
        self.on_toast("Columna de notas copiada al portapapeles")

    def _copiar_script_externo(self) -> None:
        act = self._actividad_actual()
        if not act:
            return
        crit_sel = str(self.cmb_criterio.currentData() or "")
        col_idx = int(self.cmb_columna.currentData() or 0)
        js = seneca_assistant.generar_script_volcado(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
            columna_indice=col_idx,
            mostrar_toast_en_pagina=True,
        )
        QGuiApplication.clipboard().setText(js)
        self.on_toast("Script JS copiado: pégalo en la consola (F12) de Chrome/Firefox en Séneca")
