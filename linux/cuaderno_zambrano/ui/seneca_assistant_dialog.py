from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QTimer, Qt, QUrl
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QFont, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import csv_parser, seneca_assistant, seneca_bridge
from ..models import ActividadEvaluacion, Alumno, CriterioEvaluacion, NotaEvaluacion
from ..seneca_assistant import (
    CRITERIO_TODOS,
    MODO_FICHA_ALUMNO,
    MODO_MULTI_ALUMNO,
    MODO_NAVEGACION_ALUMNO,
    MODO_NO_DETECTADO,
    URL_PORTAL_DOCENTE,
    URL_SENECA_PORTAL,
    AlumnoNotaVolcado,
    FormatoNotaSeneca,
    SenecaColumnaDetectada,
    SenecaDiagnosticoResultado,
    SenecaEscaneoPantalla,
    SenecaVolcadoResultado,
)
from ..seneca_bridge import SenecaBridgeServer

CHROME_LINUX_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

try:
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView

    HAS_WEBENGINE = True
except Exception:
    QWebEnginePage = None  # type: ignore[assignment]
    QWebEngineProfile = None  # type: ignore[assignment]
    QWebEngineSettings = None  # type: ignore[assignment]
    QWebEngineView = None  # type: ignore[assignment]
    HAS_WEBENGINE = False


if HAS_WEBENGINE:

    class SenecaWebEnginePage(QWebEnginePage):
        """QWebEnginePage con soporte completo de ventanas emergentes 2FA y diálogos JS."""

        def __init__(self, profile: QWebEngineProfile, parent: QObject | None = None, owner_dialog: "SenecaAssistantDialog | None" = None):
            super().__init__(profile, parent)
            self._owner_dialog = owner_dialog

        def createWindow(self, _win_type: QWebEnginePage.WebWindowType) -> QWebEnginePage:  # type: ignore[override]
            if self._owner_dialog is not None:
                return self._owner_dialog.abrir_popup_web(self.profile())
            return super().createWindow(_win_type)

        def javaScriptAlert(self, _security_origin: QUrl, msg: str) -> None:
            parent_w = self._owner_dialog if self._owner_dialog is not None else None
            QMessageBox.information(parent_w, "Aviso de Séneca", msg)

        def javaScriptConfirm(self, _security_origin: QUrl, msg: str) -> bool:
            parent_w = self._owner_dialog if self._owner_dialog is not None else None
            resp = QMessageBox.question(
                parent_w,
                "Confirmación de Séneca",
                msg,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            return resp == QMessageBox.StandardButton.Yes

        def javaScriptPrompt(self, _security_origin: QUrl, msg: str, default_value: str) -> tuple[bool, str]:
            parent_w = self._owner_dialog if self._owner_dialog is not None else None
            text, ok = QInputDialog.getText(
                parent_w,
                "Entrada requerida por Séneca",
                msg,
                text=default_value,
            )
            return bool(ok), text


    _SENECA_WEB_SESSION: dict[str, object] | None = None
    _SENECA_QUIT_HOOK_INSTALLED = False

    def _limpiar_sesion_web_seneca() -> None:
        global _SENECA_WEB_SESSION
        sess = _SENECA_WEB_SESSION
        _SENECA_WEB_SESSION = None
        if not sess:
            return
        view = sess.get("view")
        page = sess.get("page")
        profile = sess.get("profile")
        if page is not None:
            try:
                page._owner_dialog = None  # type: ignore[attr-defined]
            except Exception:
                pass
        if view is not None:
            try:
                view.setParent(None)
            except Exception:
                pass
        if page is not None:
            try:
                page.deleteLater()
            except Exception:
                pass
        if view is not None:
            try:
                view.deleteLater()
            except Exception:
                pass
        if profile is not None:
            try:
                profile.deleteLater()
            except Exception:
                pass

    def _obtener_sesion_web_seneca() -> tuple[QWebEngineProfile, SenecaWebEnginePage, QWebEngineView, bool]:
        global _SENECA_WEB_SESSION, _SENECA_QUIT_HOOK_INSTALLED
        app = QApplication.instance()
        if app is not None and not _SENECA_QUIT_HOOK_INSTALLED:
            try:
                app.aboutToQuit.connect(_limpiar_sesion_web_seneca)
                _SENECA_QUIT_HOOK_INSTALLED = True
            except Exception:
                pass
        if _SENECA_WEB_SESSION is not None:
            profile = _SENECA_WEB_SESSION["profile"]
            page = _SENECA_WEB_SESSION["page"]
            view = _SENECA_WEB_SESSION["view"]
            return profile, page, view, True  # type: ignore[return-value]

        profile_dir = (
            Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
            / "cuaderno-zambrano"
            / "web_profile"
        )
        profile_dir.mkdir(parents=True, exist_ok=True)
        profile = QWebEngineProfile("CuadernoZambranoSeneca")
        profile.setPersistentStoragePath(str(profile_dir))
        profile.setCachePath(str(profile_dir / "cache"))
        profile.setPersistentCookiesPolicy(
            QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
        )
        profile.setHttpUserAgent(CHROME_LINUX_UA)

        view = QWebEngineView()
        page = SenecaWebEnginePage(profile, view, owner_dialog=None)
        settings = page.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        view.setPage(page)

        _SENECA_WEB_SESSION = {"profile": profile, "page": page, "view": view}
        return profile, page, view, False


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
        self.criterios_catalogo_lista = list(criterios_catalogo)
        self.criterios_catalogo = {c.codigo: c for c in criterios_catalogo}
        self.notas = notas
        self.on_toast = on_toast

        self._filas_actuales: list[AlumnoNotaVolcado] = []
        self._criterios_act_actual: list[str] = []
        self._ultimo_resultado: SenecaVolcadoResultado | None = None
        self._columnas_detectadas: list[SenecaColumnaDetectada] = []
        self._escaneo_pantalla: SenecaEscaneoPantalla | None = None
        self._alumno_guia_idx: int = 0
        self._popup_dialogs: list[QDialog] = []
        self._job_activo = False
        self._poll_en_vuelo = False
        self._scan_en_vuelo = False
        self._poll_ticks = 0
        self._poll_null_ticks = 0
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(450)
        self._poll_timer.timeout.connect(self._poll_estado_volcado)

        self.bridge = SenecaBridgeServer()
        self._bridge_ok = self.bridge.start()

        self.setWindowTitle("Asistente Web de Volcado al Cuaderno de Séneca")
        self.resize(1340, 860)

        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(12, 12, 12, 12)
        root_lay.setSpacing(8)

        # Cabecera informativa
        hdr = QFrame()
        hdr.setProperty("class", "cardInfo")
        hdr_lay = QHBoxLayout(hdr)
        hdr_lay.setContentsMargins(12, 8, 12, 8)
        sda_lbl = "Registro Global (Criterios)" if unidad_sda == "GLOBAL" else unidad_sda.replace("SA", "SdA ")
        lbl_title = QLabel(
            f"<b style='font-size:15px;'>Asistente Web de Séneca</b> &nbsp;•&nbsp; "
            f"{sda_lbl} · {area} · {grupo or 'Todos'}"
        )
        lbl_tip = QLabel(
            "Usa el visor integrado o tu navegador habitual (Chrome / Firefox) mediante el puente local."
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

        # Divisor principal: Panel Izquierdo (Controles + Preview + Puente) | Panel Derecho (Navegador)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        self.left_panel = QFrame()
        self.left_panel.setProperty("class", "card")
        self.left_panel.setMinimumWidth(345)
        self.left_panel.setMaximumWidth(470)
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
            self.cmb_formato.addItem(fmt.etiqueta, fmt.value)
        self.cmb_formato.setCurrentIndex(0)
        self.cmb_formato.currentIndexChanged.connect(self._refrescar_preview)
        row_fmt.addWidget(self.cmb_formato, 1)
        l_lay.addLayout(row_fmt)

        row_col = QHBoxLayout()
        row_col.addWidget(QLabel("<b>Columna destino:</b>"))
        self.cmb_columna = QComboBox()
        self.cmb_columna.addItem("Auto (cabecera o única)", 0)
        for i in range(1, 13):
            self.cmb_columna.addItem(f"Columna {i}", i)
        self.cmb_columna.currentIndexChanged.connect(self._sincronizar_bridge)
        self.btn_detectar_cols = QPushButton("🔄")
        self.btn_detectar_cols.setProperty("class", "outlinedBtn")
        self.btn_detectar_cols.setFixedWidth(36)
        self.btn_detectar_cols.setToolTip("Detectar columnas reales de esta pantalla de Séneca")
        self.btn_detectar_cols.clicked.connect(self._escanear_columnas_en_web)
        row_col.addWidget(self.cmb_columna, 1)
        row_col.addWidget(self.btn_detectar_cols)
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

        # Barra guiada para tablas donde cada celda abre la ficha individual del alumno
        self.nav_guia_bar = QFrame()
        self.nav_guia_bar.setStyleSheet(
            "QFrame { background:#EFF6FF; border:1px solid #BFDBFE; border-radius:8px; }"
        )
        ng_lay = QVBoxLayout(self.nav_guia_bar)
        ng_lay.setContentsMargins(8, 6, 8, 6)
        ng_lay.setSpacing(4)
        self.lbl_guia_alumno = QLabel()
        self.lbl_guia_alumno.setWordWrap(True)
        self.lbl_guia_alumno.setStyleSheet("color:#1E3A8A; font-size:11px; border:none;")
        ng_lay.addWidget(self.lbl_guia_alumno)
        ng_btns = QHBoxLayout()
        ng_btns.setSpacing(4)
        self.btn_guia_prev = QPushButton("◀")
        self.btn_guia_prev.setProperty("class", "outlinedBtn")
        self.btn_guia_prev.setFixedWidth(34)
        self.btn_guia_prev.setToolTip("Alumno anterior")
        self.btn_guia_prev.clicked.connect(self._guia_anterior)
        self.btn_guia_next = QPushButton("▶")
        self.btn_guia_next.setProperty("class", "outlinedBtn")
        self.btn_guia_next.setFixedWidth(34)
        self.btn_guia_next.setToolTip("Siguiente alumno")
        self.btn_guia_next.clicked.connect(self._guia_siguiente)
        self.btn_guia_abrir = QPushButton("Abrir ficha en Séneca")
        self.btn_guia_abrir.setProperty("class", "primaryBtn")
        self.btn_guia_abrir.clicked.connect(self._abrir_alumno_guia)
        self.btn_guia_siguiente_modal = QPushButton("Siguiente ▶ y volcar")
        self.btn_guia_siguiente_modal.setProperty("class", "primaryBtn")
        self.btn_guia_siguiente_modal.clicked.connect(self._siguiente_y_volcar_en_modal)
        self.btn_guia_siguiente_modal.hide()
        self.btn_guia_autovolcar = QPushButton("⚡ Auto-volcar todos")
        self.btn_guia_autovolcar.setProperty("class", "primaryBtn")
        self.btn_guia_autovolcar.setToolTip(
            "Recorre automáticamente todos los alumnos desde esta ficha, pulsa «Guardar y continuar» y «Salir» en el último, y recuerda pulsar el tick (✓) superior derecho"
        )
        self.btn_guia_autovolcar.clicked.connect(self._autovolcar_en_modal)
        self.btn_guia_autovolcar.hide()
        ng_btns.addWidget(self.btn_guia_prev)
        ng_btns.addWidget(self.btn_guia_next)
        ng_btns.addWidget(self.btn_guia_abrir, 1)
        ng_btns.addWidget(self.btn_guia_siguiente_modal, 1)
        ng_btns.addWidget(self.btn_guia_autovolcar, 1)
        ng_lay.addLayout(ng_btns)
        self.nav_guia_bar.hide()
        l_lay.addWidget(self.nav_guia_bar)

        row_volcar = QHBoxLayout()
        row_volcar.setSpacing(6)
        self.btn_volcar = QPushButton("🚀 Volcar notas en esta pantalla")
        self.btn_volcar.setProperty("class", "primaryBtn")
        self.btn_volcar.setMinimumHeight(40)
        self.btn_volcar.clicked.connect(self._volcar_en_web)
        self.btn_cancelar_volcado = QPushButton("✖ Cancelar volcado")
        self.btn_cancelar_volcado.setStyleSheet(
            "QPushButton { background:#DC2626; color:#FFFFFF; font-weight:700; border:none; border-radius:8px; padding:6px 12px; }"
            "QPushButton:hover { background:#B91C1C; }"
        )
        self.btn_cancelar_volcado.setMinimumHeight(40)
        self.btn_cancelar_volcado.clicked.connect(self._cancelar_volcado)
        self.btn_cancelar_volcado.hide()
        self.btn_diagnostico = QPushButton("🩺 Diagnóstico")
        self.btn_diagnostico.setProperty("class", "outlinedBtn")
        self.btn_diagnostico.setMinimumHeight(40)
        self.btn_diagnostico.setToolTip("Comprobar qué filas, casillas y celdas clicables detecta esta página de Séneca")
        self.btn_diagnostico.clicked.connect(self._diagnosticar_en_web)
        row_volcar.addWidget(self.btn_volcar, 1)
        row_volcar.addWidget(self.btn_cancelar_volcado, 1)
        row_volcar.addWidget(self.btn_diagnostico)
        l_lay.addLayout(row_volcar)

        self.lbl_estado_volcado = QLabel()
        self.lbl_estado_volcado.setWordWrap(True)
        self.lbl_estado_volcado.hide()
        l_lay.addWidget(self.lbl_estado_volcado)

        # Sección Puente Chrome / Firefox
        bridge_box = QFrame()
        bridge_box.setStyleSheet(
            "QFrame { background:#F8FAFC; border:1px solid #E2E8F0; border-radius:8px; }"
        )
        b_lay = QVBoxLayout(bridge_box)
        b_lay.setContentsMargins(10, 8, 10, 8)
        b_lay.setSpacing(6)

        self.lbl_bridge_status = QLabel()
        self.lbl_bridge_status.setWordWrap(True)
        if self._bridge_ok:
            self.lbl_bridge_status.setText(
                f"<span style='color:#166534; font-weight:600;'>🟢 Puente Chrome / Firefox activo</span> "
                f"<span style='color:#475569; font-size:11px;'>(127.0.0.1:{self.bridge.actual_port})</span>"
            )
        else:
            self.lbl_bridge_status.setText(
                f"<span style='color:#92400E; font-weight:600;'>🟠 Puerto {self.bridge.port} ocupado</span> "
                "<span style='color:#475569; font-size:11px;'>Puedes usar Copiar columna / script JS.</span>"
            )
        b_lay.addWidget(self.lbl_bridge_status)

        row_browser = QHBoxLayout()
        self.btn_open_external = QPushButton("🌐 Abrir Séneca fuera")
        self.btn_open_external.setProperty("class", "outlinedBtn")
        self.btn_open_external.clicked.connect(self._abrir_en_navegador_externo)
        self.btn_export_ext = QPushButton("🧩 Extensión Chrome/Firefox")
        self.btn_export_ext.setProperty("class", "outlinedBtn")
        self.btn_export_ext.clicked.connect(self._guardar_extension_zip)
        row_browser.addWidget(self.btn_open_external)
        row_browser.addWidget(self.btn_export_ext)
        b_lay.addLayout(row_browser)

        row_ext = QHBoxLayout()
        self.btn_copy_col = QPushButton("📋 Copiar columna")
        self.btn_copy_col.setProperty("class", "outlinedBtn")
        self.btn_copy_col.clicked.connect(self._copiar_columna)
        row_ext.addWidget(self.btn_copy_col)
        b_lay.addLayout(row_ext)

        l_lay.addWidget(bridge_box)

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

        self.error_banner = QFrame()
        self.error_banner.setStyleSheet(
            "QFrame { background:#FEE2E2; border:1px solid #FECACA; border-radius:6px; }"
        )
        eb_lay = QHBoxLayout(self.error_banner)
        eb_lay.setContentsMargins(10, 6, 10, 6)
        self.lbl_web_error = QLabel("No se pudo cargar esta página de Séneca.")
        self.lbl_web_error.setStyleSheet("color:#991B1B; font-size:12px; border:none;")
        self.lbl_web_error.setWordWrap(True)
        btn_retry_web = QPushButton("Reintentar")
        btn_retry_web.setProperty("class", "outlinedBtn")
        btn_retry_web.clicked.connect(self._reintentar_carga)
        btn_open_ext_banner = QPushButton("Abrir en navegador")
        btn_open_ext_banner.setProperty("class", "outlinedBtn")
        btn_open_ext_banner.clicked.connect(self._abrir_en_navegador_externo)
        eb_lay.addWidget(self.lbl_web_error, 1)
        eb_lay.addWidget(btn_retry_web)
        eb_lay.addWidget(btn_open_ext_banner)
        self.error_banner.hide()
        r_lay.addWidget(self.error_banner)

        self.web_view = None
        self.web_page = None
        self.web_profile = None
        self._servicios_detenidos = False
        web_init_error: str | None = None
        if HAS_WEBENGINE:
            try:
                self.web_profile, self.web_page, self.web_view, reutilizada = _obtener_sesion_web_seneca()
                self.web_page._owner_dialog = self
                self.web_view.urlChanged.connect(self._on_url_changed)
                self.web_view.loadProgress.connect(self._on_load_progress)
                self.web_view.loadFinished.connect(self._on_load_finished)
                self.web_page.renderProcessTerminated.connect(self._on_render_process_terminated)
                self.btn_back.clicked.connect(self.web_view.back)
                self.btn_fwd.clicked.connect(self.web_view.forward)
                self.btn_reload.clicked.connect(self.web_view.reload)
                self.btn_home_seneca.clicked.connect(lambda: self.web_view.setUrl(QUrl(URL_SENECA_PORTAL)))
                self.btn_home_docente.clicked.connect(lambda: self.web_view.setUrl(QUrl(URL_PORTAL_DOCENTE)))
                url_actual = self.web_view.url().toString() if reutilizada else ""
                if not reutilizada or not url_actual or url_actual == "about:blank":
                    self.web_view.setUrl(QUrl(URL_SENECA_PORTAL))
                else:
                    self.txt_url.setText(url_actual)
                r_lay.addWidget(self.web_view, 1)
                self.web_view.show()
            except Exception as exc:
                self.web_view = None
                self.web_page = None
                self.web_profile = None
                web_init_error = str(exc)

        if self.web_view is None:
            self.btn_volcar.setEnabled(False)
            self.btn_diagnostico.setEnabled(False)
            self.btn_detectar_cols.setEnabled(False)
            detalle = f"<p style='color:#64748B; font-size:12px;'>Detalle: {web_init_error}</p>" if web_init_error else ""
            lbl_no_web = QLabel(
                "<h3>Motor web QtWebEngine no disponible en este entorno</h3>"
                "<p>Pulsa <b>Abrir Séneca fuera</b> e instala <b>Extensión Chrome/Firefox</b> "
                "para volcar tus notas en tu navegador habitual.</p>" + detalle
            )
            lbl_no_web.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_no_web.setWordWrap(True)
            r_lay.addWidget(lbl_no_web, 1)

        self.splitter.addWidget(self.left_panel)
        self.splitter.addWidget(right_panel)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([370, 950])
        root_lay.addWidget(self.splitter, 1)

        self._on_actividad_changed()

    def abrir_popup_web(self, profile: QWebEngineProfile) -> QWebEnginePage:
        popup = QDialog(self)
        popup.setWindowTitle("Verificación / Ventana emergente de Séneca")
        popup.resize(620, 740)
        lay = QVBoxLayout(popup)
        lay.setContentsMargins(6, 6, 6, 6)

        popup_view = QWebEngineView(popup)
        popup_page = SenecaWebEnginePage(profile, popup_view, owner_dialog=self)
        s = popup_page.settings()
        s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        s.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, True)
        s.setAttribute(QWebEngineSettings.WebAttribute.LocalStorageEnabled, True)
        popup_view.setPage(popup_page)
        popup_page.windowCloseRequested.connect(popup.close)
        lay.addWidget(popup_view, 1)

        self._popup_dialogs.append(popup)
        popup.finished.connect(lambda _r, d=popup: self._popup_dialogs.remove(d) if d in self._popup_dialogs else None)
        popup.show()
        return popup_page

    def closeEvent(self, event) -> None:  # noqa: ANN001
        self._detener_servicios()
        super().closeEvent(event)

    def done(self, r: int) -> None:
        self._detener_servicios()
        super().done(r)

    def _detener_servicios(self) -> None:
        if getattr(self, "_servicios_detenidos", False):
            return
        self._servicios_detenidos = True
        self._detener_poll_job()
        for popup in list(self._popup_dialogs):
            try:
                popup.close()
            except Exception:
                pass
        self._popup_dialogs.clear()
        if self.web_page is not None:
            try:
                self.web_page.renderProcessTerminated.disconnect(self._on_render_process_terminated)
            except Exception:
                pass
            try:
                self.web_page._owner_dialog = None
            except Exception:
                pass
        if self.web_view is not None:
            for sig, slot in (
                (self.web_view.urlChanged, self._on_url_changed),
                (self.web_view.loadProgress, self._on_load_progress),
                (self.web_view.loadFinished, self._on_load_finished),
            ):
                try:
                    sig.disconnect(slot)
                except Exception:
                    pass
            try:
                self.web_view.hide()
                self.web_view.setParent(None)
            except Exception:
                pass
        self.bridge.stop()

    def _detener_poll_job(self) -> None:
        self._job_activo = False
        self._poll_en_vuelo = False
        self._poll_ticks = 0
        self._poll_null_ticks = 0
        if self._poll_timer.isActive():
            self._poll_timer.stop()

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

    def _formato_actual(self) -> FormatoNotaSeneca:
        return FormatoNotaSeneca.desde_valor(self.cmb_formato.currentData())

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
        conteos_por_crit: dict[str, int] = {}
        for cod in cods:
            cnt = sum(
                1 for n in self.notas
                if n.actividadId == act.id and n.criterioCodigo == cod and n.valor is not None
            )
            conteos_por_crit[cod] = cnt
            etiqueta = f"Criterio {cod} ({cnt} notas)" if self.unidad_sda == "GLOBAL" else f"Criterio {cod}"
            self.cmb_criterio.addItem(etiqueta, cod)
        if len(cods) > 1:
            self.cmb_criterio.addItem(f"Todos los criterios ({len(cods)} columnas)", CRITERIO_TODOS)
        if self.unidad_sda == "GLOBAL" and cods:
            idx_con_notas = next((i for i, cod in enumerate(cods) if conteos_por_crit.get(cod, 0) > 0), 0)
            self.cmb_criterio.setCurrentIndex(idx_con_notas)
        self.cmb_criterio.blockSignals(False)
        self._refrescar_preview()

    def _descripcion_criterio_para_actividad(self, codigo: str, actividad: ActividadEvaluacion | None) -> str:
        import re

        candidatos = [c for c in self.criterios_catalogo_lista if c.codigo == codigo]
        crit: CriterioEvaluacion | None = None
        if len(candidatos) == 1:
            crit = candidatos[0]
        elif candidatos:
            area_act = ((actividad.area if actividad else "") or self.area or "").strip()
            area_norm = csv_parser.casar_area_con_catalogo(area_act).lower() if area_act else ""
            curso_raw = (
                ((actividad.curso if actividad else "") or "").strip()
                or csv_parser.extraer_curso_numero((actividad.grupo if actividad else "") or self.grupo or "")
            )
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
                            crit = c
                            break
                if crit is None:
                    crit = por_area[0]
            else:
                crit = candidatos[0]
        if crit is None:
            crit = self.criterios_catalogo.get(codigo)
        return crit.descripcion if crit else ""

    def _refrescar_preview(self) -> None:
        act = self._actividad_actual()
        crit_sel = str(self.cmb_criterio.currentData() or "")
        fmt = self._formato_actual()
        self.cmb_columna.setEnabled(True)

        if crit_sel == CRITERIO_TODOS:
            self.lbl_criterio_desc.setText("En tabla elige la columna de la actividad; en la ficha empareja cada criterio automáticamente.")
        elif crit_sel:
            self.lbl_criterio_desc.setText(self._descripcion_criterio_para_actividad(crit_sel, act))
        else:
            self.lbl_criterio_desc.setText("")

        if act is None:
            self._filas_actuales = []
            self.preview_table.setRowCount(0)
            self.lbl_resumen_notas.setText(
                "No hay criterios evaluables cargados para esta área."
                if self.unidad_sda == "GLOBAL"
                else "No hay actividades en esta SdA."
            )
            self.btn_volcar.setEnabled(False)
            self.btn_diagnostico.setEnabled(False)
            self.btn_copy_col.setEnabled(False)
            self._sincronizar_bridge()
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
        self.btn_volcar.setEnabled((self.web_view is not None) and con_nota > 0 and not self._job_activo)
        self.btn_diagnostico.setEnabled((self.web_view is not None) and not self._job_activo)
        self.btn_copy_col.setEnabled(bool(self._filas_actuales))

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

        self._sincronizar_bridge()
        self._actualizar_guia_bar()
        if self.web_view is not None and act is not None:
            self._escanear_columnas_en_web()

    def _filas_con_nota(self) -> list[AlumnoNotaVolcado]:
        crit_sel = str(self.cmb_criterio.currentData() or "")
        if crit_sel == CRITERIO_TODOS:
            return [
                f for f in self._filas_actuales
                if any(f.notas_por_criterio.get(c) for c in self._criterios_act_actual)
            ]
        return [f for f in self._filas_actuales if f.notas_por_criterio.get(crit_sel)]

    def _actualizar_combo_columnas(self, cols: list[SenecaColumnaDetectada]) -> None:
        self._columnas_detectadas = cols
        prev_idx = int(self.cmb_columna.currentData() or 0)
        self.cmb_columna.blockSignals(True)
        self.cmb_columna.clear()
        sugerida = next((c for c in cols if c.coincide_sugerido), None)
        auto_label = (
            f"Auto (★ {sugerida.indice}. {sugerida.titulo})"
            if sugerida is not None
            else "Auto (cabecera o única)"
        )
        self.cmb_columna.addItem(auto_label, 0)
        if cols:
            for col in cols:
                tipo_tag = (
                    "Abierta" if col.tipo == "EDITABLE_ABIERTA"
                    else ("Ficha" if col.tipo == "NAVEGACION" else "Clic")
                )
                sug_tag = " ★" if col.coincide_sugerido else ""
                self.cmb_columna.addItem(
                    f"{col.indice}. {col.titulo} [{tipo_tag}]{sug_tag}",
                    col.indice,
                )
        else:
            for i in range(1, 13):
                self.cmb_columna.addItem(f"Columna {i}", i)

        restored = 0
        for pos in range(self.cmb_columna.count()):
            if int(self.cmb_columna.itemData(pos) or 0) == prev_idx:
                restored = pos
                break
        self.cmb_columna.setCurrentIndex(restored)
        self.cmb_columna.blockSignals(False)
        self._sincronizar_bridge()

    def _actualizar_guia_bar(self) -> None:
        modo = (
            self._escaneo_pantalla.modo_pantalla
            if self._escaneo_pantalla is not None
            else (self._ultimo_resultado.modo_pantalla if self._ultimo_resultado is not None else MODO_NO_DETECTADO)
        )
        filas_ok = self._filas_con_nota()
        if self.web_view is None:
            self.nav_guia_bar.hide()
            return
        if modo == MODO_FICHA_ALUMNO:
            alumno_ficha = (
                self._escaneo_pantalla.alumno_detectado_en_ficha
                if self._escaneo_pantalla is not None and self._escaneo_pantalla.alumno_detectado_en_ficha
                else (self._ultimo_resultado.alumno_detectado_en_ficha if self._ultimo_resultado is not None else None)
            )
            puede_avanzar = bool(
                self._escaneo_pantalla.puede_avanzar_en_ficha
                if self._escaneo_pantalla is not None
                else (self._ultimo_resultado.puede_avanzar_en_ficha if self._ultimo_resultado is not None else False)
            )
            self.btn_guia_prev.hide()
            self.btn_guia_next.hide()
            self.btn_guia_abrir.hide()
            self.btn_guia_siguiente_modal.show()
            self.btn_guia_siguiente_modal.setEnabled(puede_avanzar and not self._job_activo and bool(filas_ok))
            self.btn_guia_siguiente_modal.setToolTip(
                "Pulsa > dentro del modal de Séneca y vuelca la nota del siguiente alumno"
                if puede_avanzar
                else "No hay botón siguiente (>) activo en esta ficha"
            )
            self.btn_guia_autovolcar.show()
            self.btn_guia_autovolcar.setEnabled(not self._job_activo and bool(filas_ok))
            self.lbl_guia_alumno.setText(f"<b>Ficha abierta:</b> {alumno_ficha or 'Alumno actual'}")
            self.nav_guia_bar.show()
            return
        if modo != MODO_NAVEGACION_ALUMNO or not filas_ok:
            self.btn_guia_autovolcar.hide()
            self.nav_guia_bar.hide()
            return
        if self._alumno_guia_idx >= len(filas_ok):
            self._alumno_guia_idx = 0
        fila = filas_ok[self._alumno_guia_idx]
        crit_sel = str(self.cmb_criterio.currentData() or "")
        if crit_sel == CRITERIO_TODOS:
            nota_txt = next(
                (fila.notas_por_criterio[c] for c in self._criterios_act_actual if fila.notas_por_criterio.get(c)),
                "—",
            )
        else:
            nota_txt = fila.notas_por_criterio.get(crit_sel, "—")
        self.btn_guia_prev.show()
        self.btn_guia_next.show()
        self.btn_guia_abrir.show()
        self.btn_guia_abrir.setEnabled(not self._job_activo)
        self.btn_guia_siguiente_modal.hide()
        self.btn_guia_autovolcar.hide()
        self.lbl_guia_alumno.setText(
            f"<b>Modo ficha · {self._alumno_guia_idx + 1}/{len(filas_ok)}:</b> "
            f"{fila.nombre_seneca} (Nota: <b>{nota_txt}</b>)"
        )
        self.nav_guia_bar.show()

    def _guia_anterior(self) -> None:
        filas_ok = self._filas_con_nota()
        if not filas_ok:
            return
        self._alumno_guia_idx = (self._alumno_guia_idx - 1) % len(filas_ok)
        self._actualizar_guia_bar()

    def _guia_siguiente(self) -> None:
        filas_ok = self._filas_con_nota()
        if not filas_ok:
            return
        self._alumno_guia_idx = (self._alumno_guia_idx + 1) % len(filas_ok)
        self._actualizar_guia_bar()

    def _abrir_alumno_guia(self) -> None:
        act = self._actividad_actual()
        filas_ok = self._filas_con_nota()
        if not act or not self.web_view or not filas_ok or self._job_activo:
            return
        if self._alumno_guia_idx >= len(filas_ok):
            self._alumno_guia_idx = 0
        fila = filas_ok[self._alumno_guia_idx]
        crit_sel = str(self.cmb_criterio.currentData() or "")
        col_idx = int(self.cmb_columna.currentData() or 0)
        js = seneca_assistant.generar_script_abrir_alumno(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
            columna_indice=col_idx,
            nombre_alumno_objetivo=fila.nombre_seneca,
        )

        def _on_open(raw: object) -> None:
            try:
                data = json.loads(raw) if isinstance(raw, str) else raw
            except Exception:
                data = None
            if isinstance(data, dict) and data.get("ok"):
                if self._alumno_guia_idx + 1 < len(filas_ok):
                    self._alumno_guia_idx += 1
                self._actualizar_guia_bar()
                self.on_toast(f"Abriendo ficha de {fila.nombre_seneca}")
                QTimer.singleShot(700, self._escanear_columnas_en_web)
            else:
                msg = (data.get("mensajeError") if isinstance(data, dict) else None) or (
                    "Elige arriba la columna concreta antes de abrir la ficha."
                )
                self.lbl_estado_volcado.show()
                self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
                self.lbl_estado_volcado.setText(str(msg))

        self.web_view.page().runJavaScript(js, _on_open)

    def _siguiente_y_volcar_en_modal(self) -> None:
        act = self._actividad_actual()
        if not act or not self.web_view or self._job_activo:
            return
        crit_sel = str(self.cmb_criterio.currentData() or "")
        col_idx = int(self.cmb_columna.currentData() or 0)
        js = seneca_assistant.generar_script_siguiente_y_volcar(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
            columna_indice=col_idx,
            mostrar_toast_en_pagina=False,
        )
        self.web_view.page().runJavaScript(js, self._on_js_volcado_inicio)

    def _autovolcar_en_modal(self) -> None:
        act = self._actividad_actual()
        if not act or not self.web_view or self._job_activo:
            return
        crit_sel = str(self.cmb_criterio.currentData() or "")
        col_idx = int(self.cmb_columna.currentData() or 0)
        js = seneca_assistant.generar_script_auto_modal(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
            columna_indice=col_idx,
            mostrar_toast_en_pagina=True,
        )
        self.web_view.page().runJavaScript(js, self._on_js_volcado_inicio)

    def _cancelar_volcado(self) -> None:
        if self.web_view:
            try:
                self.web_view.page().runJavaScript(seneca_assistant.generar_script_cancelar_volcado())
            except Exception:
                pass
        self._detener_poll_job()
        self._restaurar_botones_volcado()
        self.lbl_estado_volcado.show()
        self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
        self.lbl_estado_volcado.setText("Volcado cancelado. Ya puedes volver a volcar.")

    def _escanear_columnas_en_web(self) -> None:
        act = self._actividad_actual()
        if not act or not self.web_view or self._job_activo or self._scan_en_vuelo:
            return
        self._scan_en_vuelo = True
        crit_sel = str(self.cmb_criterio.currentData() or "")
        js = seneca_assistant.generar_script_escaneo_columnas(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
        )
        self.web_view.page().runJavaScript(js, self._on_js_scan_result)

    def _on_js_scan_result(self, raw_result: object) -> None:
        self._scan_en_vuelo = False
        scan = seneca_assistant.parsear_escaneo_pantalla(raw_result)
        if scan is None:
            return
        self._escaneo_pantalla = scan
        if scan.columnas or scan.modo_pantalla != MODO_MULTI_ALUMNO:
            self._actualizar_combo_columnas(scan.columnas)
        self._actualizar_guia_bar()

    def _sincronizar_bridge(self) -> None:
        act = self._actividad_actual()
        crit_sel = str(self.cmb_criterio.currentData() or "")
        fmt = self._formato_actual()
        col_idx = int(self.cmb_columna.currentData() or 0)
        if act is None:
            self.bridge.update_payload({}, {"conNota": 0, "formato": fmt.etiqueta})
            return

        if crit_sel == CRITERIO_TODOS:
            con_nota = sum(
                1 for f in self._filas_actuales
                if any(f.notas_por_criterio.get(c) for c in self._criterios_act_actual)
            )
        else:
            con_nota = sum(1 for f in self._filas_actuales if f.notas_por_criterio.get(crit_sel))

        payload = seneca_assistant.construir_payload_dict(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
            columna_indice=col_idx,
            mostrar_toast_en_pagina=True,
        )
        self.bridge.update_payload(
            payload,
            {
                "conNota": con_nota,
                "formato": fmt.etiqueta,
                "unidadSda": self.unidad_sda,
                "area": self.area,
                "grupo": self.grupo,
            },
        )

    def _navegar_url(self) -> None:
        if not self.web_view:
            return
        self._detener_poll_job()
        self._restaurar_botones_volcado()
        self.error_banner.hide()
        raw = self.txt_url.text().strip()
        if not raw:
            raw = URL_SENECA_PORTAL
        elif not raw.startswith(("http://", "https://")):
            raw = "https://" + raw
        self.web_view.setUrl(QUrl(raw))

    def _reintentar_carga(self) -> None:
        if not self.web_view:
            return
        self._detener_poll_job()
        self._restaurar_botones_volcado()
        self.error_banner.hide()
        self.web_view.reload()

    def _on_url_changed(self, qurl: QUrl) -> None:
        self.txt_url.setText(qurl.toString())

    def _on_load_progress(self, prog: int) -> None:
        if 0 < prog < 100:
            self.progress.show()
            self.progress.setValue(prog)
        else:
            self.progress.hide()

    def _on_load_finished(self, ok: bool) -> None:
        self.progress.hide()
        if ok:
            self.error_banner.hide()
            self._escanear_columnas_en_web()
        else:
            self.lbl_web_error.setText(
                f"No se pudo cargar {self.txt_url.text()}. Puedes reintentar o abrir Séneca en tu navegador externo."
            )
            self.error_banner.show()

    def _on_render_process_terminated(self, _status, exit_code: int) -> None:  # noqa: ANN001
        self._detener_poll_job()
        self._restaurar_botones_volcado()
        self.progress.hide()
        self.lbl_web_error.setText(
            f"El visor integrado se detuvo (código {exit_code}). Pulsa Reintentar o usa Abrir en navegador."
        )
        self.error_banner.show()

    def _abrir_en_navegador_externo(self) -> None:
        url = self.txt_url.text().strip() or URL_SENECA_PORTAL
        if not url.startswith(("http://", "https://")):
            url = URL_SENECA_PORTAL
        QDesktopServices.openUrl(QUrl(url))
        self.on_toast("Abriendo Séneca en tu navegador habitual")

    def _guardar_extension_zip(self) -> None:
        sugerido = str(Path.home() / "cuaderno-zambrano-puente-seneca.zip")
        dest_str, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar extensión para Chrome / Firefox",
            sugerido,
            "Archivo ZIP (*.zip)",
        )
        if not dest_str:
            return
        try:
            dest = seneca_bridge.exportar_extension_zip(dest_str)
        except Exception as exc:
            QMessageBox.critical(self, "Error al exportar extensión", f"No se pudo generar el ZIP:\n{exc}")
            return

        QMessageBox.information(
            self,
            "Extensión Puente Séneca exportada",
            f"Extensión guardada en:\n{dest}\n\n"
            "• En Chrome / Chromium / Brave:\n"
            "  1. Descomprime el ZIP en una carpeta.\n"
            "  2. Abre chrome://extensions y activa 'Modo de desarrollador'.\n"
            "  3. Pulsa 'Cargar descomprimida' y elige la carpeta.\n\n"
            "• En Mozilla Firefox:\n"
            "  1. Abre about:debugging#/runtime/this-firefox\n"
            "  2. Pulsa 'Cargar complemento temporal...' y selecciona directamente este archivo .zip.\n\n"
            "Después entra en Séneca con tu navegador, abre la actividad y pulsa el icono de la extensión mientras esta ventana esté abierta.",
        )

    def _volcar_en_web(self) -> None:
        act = self._actividad_actual()
        if not act or not self.web_view or self._job_activo:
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
        self.web_view.page().runJavaScript(js, self._on_js_volcado_inicio)

    def _on_js_volcado_inicio(self, raw_result: object) -> None:
        job = seneca_assistant.parsear_estado_job_volcado(raw_result)
        if job is not None and not job.done:
            self._job_activo = True
            self._poll_ticks = 0
            self._poll_null_ticks = 0
            self.btn_volcar.hide()
            self.btn_cancelar_volcado.show()
            self.btn_diagnostico.setEnabled(False)
            self._actualizar_guia_bar()
            self.lbl_estado_volcado.show()
            self.lbl_estado_volcado.setStyleSheet("background:#EFF6FF; color:#1D4ED8; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(job.progress_text or "Activando celdas y rellenando notas...")
            self._poll_timer.start()
            return
        if job is not None and job.result is not None:
            self._mostrar_resultado_volcado(job.result)
            return
        self._on_js_volcado_result(raw_result)

    def _poll_estado_volcado(self) -> None:
        if not self._job_activo or not self.web_view:
            self._detener_poll_job()
            return
        if self._poll_en_vuelo:
            return
        self._poll_ticks += 1
        if self._poll_ticks > 400:
            self._detener_poll_job()
            self._restaurar_botones_volcado()
            self._mostrar_resultado_volcado(
                SenecaVolcadoResultado(
                    ok=False,
                    mensaje_error="Tiempo de espera agotado al activar las celdas en Séneca.",
                )
            )
            return
        self._poll_en_vuelo = True
        js_poll = seneca_assistant.generar_script_estado_volcado()
        self.web_view.page().runJavaScript(js_poll, self._on_js_poll_estado)

    def _on_js_poll_estado(self, raw_result: object) -> None:
        self._poll_en_vuelo = False
        if not self._job_activo:
            return
        job = seneca_assistant.parsear_estado_job_volcado(raw_result)
        if job is None:
            self._poll_null_ticks += 1
            if self._poll_null_ticks >= 12:
                self._detener_poll_job()
                self._restaurar_botones_volcado()
                self.lbl_estado_volcado.show()
                self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
                self.lbl_estado_volcado.setText(
                    "La pantalla de Séneca se recargó o cerró. Revisa las notas, pulsa el tick (✓) si procede y ya puedes volver a volcar."
                )
            return
        self._poll_null_ticks = 0
        if job.progress_text:
            self.lbl_estado_volcado.setText(job.progress_text)
        if job.done:
            self._detener_poll_job()
            self._restaurar_botones_volcado()
            res = job.result if job.result is not None else seneca_assistant.parsear_resultado_volcado(raw_result)
            self._mostrar_resultado_volcado(res)

    def _restaurar_botones_volcado(self) -> None:
        self.btn_cancelar_volcado.hide()
        self.btn_volcar.show()
        self.btn_volcar.setText("🚀 Volcar notas en esta pantalla")
        act = self._actividad_actual()
        crit_sel = str(self.cmb_criterio.currentData() or "")
        if crit_sel == CRITERIO_TODOS:
            con_nota = sum(1 for f in self._filas_actuales if any(f.notas_por_criterio.get(c) for c in self._criterios_act_actual))
        else:
            con_nota = sum(1 for f in self._filas_actuales if f.notas_por_criterio.get(crit_sel))
        self.btn_volcar.setEnabled(self.web_view is not None and act is not None and con_nota > 0)
        self.btn_diagnostico.setEnabled(self.web_view is not None and act is not None)
        self._actualizar_guia_bar()

    def _on_js_volcado_result(self, raw_result: object) -> None:
        self._restaurar_botones_volcado()
        res = seneca_assistant.parsear_resultado_volcado(raw_result)
        self._mostrar_resultado_volcado(res)

    def _mostrar_resultado_volcado(self, res: SenecaVolcadoResultado) -> None:
        self._ultimo_resultado = res
        if res.columnas_detectadas:
            self._actualizar_combo_columnas(res.columnas_detectadas)
        if res.guardado_modal_pulsado or res.modo_pantalla != MODO_NO_DETECTADO:
            self._escaneo_pantalla = SenecaEscaneoPantalla(
                modo_pantalla=res.modo_pantalla,
                columnas=res.columnas_detectadas or self._columnas_detectadas,
                alumnos_en_tabla=res.filas_tabla_detectadas,
                alumno_detectado_en_ficha=res.alumno_detectado_en_ficha,
                puede_avanzar_en_ficha=res.puede_avanzar_en_ficha,
            )
        self._actualizar_guia_bar()
        self.lbl_estado_volcado.show()

        if res.mensaje_error:
            self.lbl_estado_volcado.setStyleSheet("background:#FEE2E2; color:#991B1B; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(res.mensaje_error)
            return

        if res.es_lote_fichas and res.ok:
            omit_txt = f" ({res.sin_nota_local} sin nota local)" if res.sin_nota_local > 0 else ""
            if res.requiere_confirmacion_tick:
                self.lbl_estado_volcado.setStyleSheet(
                    "background:#FEF3C7; color:#92400E; border:1px solid #F59E0B; padding:9px; border-radius:6px; font-weight:700;"
                )
                if res.guardado_modal_pulsado and res.salir_modal_pulsado:
                    detalle = (
                        "Se pulsó «Guardar y continuar» y «Salir» en el último alumno. "
                        "IMPORTANTE: pulsa el botón del tick (✓) arriba a la derecha en la pantalla de alumnos y actividades o no se guardarán las notas."
                    )
                    toast = "¡Pulsa el tick (✓) arriba a la derecha en Séneca para guardar!"
                elif res.guardado_modal_pulsado:
                    detalle = (
                        "Se pulsó «Guardar y continuar» en el último alumno. "
                        "IMPORTANTE: sal de la ficha si sigue abierta y pulsa el botón del tick (✓) arriba a la derecha o no se guardarán las notas."
                    )
                    toast = "¡Sal de la ficha si sigue abierta y pulsa el tick (✓) arriba a la derecha para guardar!"
                else:
                    detalle = (
                        "IMPORTANTE: pulsa «Guardar y continuar» y «Salir» en el último alumno, y después el tick (✓) arriba a la derecha o no se guardarán las notas."
                    )
                    toast = "¡Pulsa «Guardar y continuar», «Salir» y el tick (✓) arriba a la derecha para guardar!"
                self.lbl_estado_volcado.setText(
                    f"⚠️ {res.rellenados}/{res.filas_tabla_detectadas} fichas volcadas{omit_txt}. {detalle}"
                )
                self.on_toast(toast)
                return
            self.lbl_estado_volcado.setStyleSheet(
                "background:#D1FAE5; color:#065F46; padding:8px; border-radius:6px; font-weight:600;"
            )
            self.lbl_estado_volcado.setText(
                f"✅ {res.rellenados}/{res.filas_tabla_detectadas} fichas rellenadas{omit_txt}. "
                "Sal de la ficha y pulsa el tick (✓) arriba a la derecha para guardar."
            )
            return

        if res.modo_pantalla == MODO_FICHA_ALUMNO and res.ok:
            self.lbl_estado_volcado.setStyleSheet("background:#D1FAE5; color:#065F46; padding:8px; border-radius:6px; font-weight:600;")
            accion_ficha = (
                "Pulsa 'Siguiente ▶ y volcar' o '⚡ Auto-volcar todos'."
                if res.puede_avanzar_en_ficha
                else "Sal de la ficha y pulsa el tick (✓) arriba a la derecha en Séneca para guardar."
            )
            self.lbl_estado_volcado.setText(
                f"✅ Ficha de {res.alumno_detectado_en_ficha or 'alumno'} rellenada ({res.nota_en_ficha or ''}). {accion_ficha}"
            )
            self.on_toast(f"Nota volcada en ficha de {res.alumno_detectado_en_ficha or 'alumno'}")
            return

        if res.modo_pantalla == MODO_NAVEGACION_ALUMNO:
            self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(
                "Esta tabla abre la ficha de cada alumno al pulsar. Elige la columna arriba y usa 'Abrir ficha en Séneca', "
                "o entra manualmente en una ficha y pulsa 'Volcar notas'."
            )
            return

        if res.multiples_columnas:
            self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(
                f"Se detectaron {res.max_columnas_detectadas} columnas en la tabla. "
                "Elige el nombre de la columna destino arriba y vuelve a pulsar 'Volcar notas'."
            )
            return

        if res.filas_tabla_detectadas == 0:
            self.lbl_estado_volcado.setStyleSheet("background:#FEE2E2; color:#991B1B; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(
                "No se detectó tabla editable ni celdas clicables en esta pantalla. Pulsa '🩺 Diagnóstico' para ver qué detecta."
            )
            return

        clicadas_txt = f" ({res.celdas_activadas} clicadas)" if res.celdas_activadas > 0 else ""

        if res.no_encontrados:
            faltan = ", ".join(res.no_encontrados[:5])
            extra = f" (+{len(res.no_encontrados) - 5} más)" if len(res.no_encontrados) > 5 else ""
            self.lbl_estado_volcado.setStyleSheet("background:#FEF3C7; color:#92400E; padding:8px; border-radius:6px;")
            self.lbl_estado_volcado.setText(
                f"Volcadas {res.rellenados}/{res.total_con_nota} notas{clicadas_txt}. "
                f"Sin coincidencia ({len(res.no_encontrados)}): {faltan}{extra}."
            )
            QMessageBox.information(
                self,
                "Resumen del volcado",
                f"Se rellenaron {res.rellenados} de {res.total_con_nota} notas{clicadas_txt}.\n\n"
                "Alumnado sin coincidencia automática:\n• " + "\n• ".join(res.no_encontrados),
            )
            return

        self.lbl_estado_volcado.setStyleSheet("background:#D1FAE5; color:#065F46; padding:8px; border-radius:6px; font-weight:600;")
        self.lbl_estado_volcado.setText(
            f"✅ {res.rellenados}/{res.total_con_nota} notas volcadas en verde{clicadas_txt}. Revisa y pulsa Guardar en Séneca."
        )
        self.on_toast(f"{res.rellenados} notas volcadas en Séneca")

    def _diagnosticar_en_web(self) -> None:
        act = self._actividad_actual()
        if not act or not self.web_view or self._job_activo:
            return
        crit_sel = str(self.cmb_criterio.currentData() or "")
        col_idx = int(self.cmb_columna.currentData() or 0)
        js = seneca_assistant.generar_script_diagnostico(
            filas=self._filas_actuales,
            actividad_nombre=act.nombre,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
            columna_indice=col_idx,
        )
        self.web_view.page().runJavaScript(js, self._on_js_diagnostico_result)

    def _on_js_diagnostico_result(self, raw_result: object) -> None:
        diag: SenecaDiagnosticoResultado = seneca_assistant.parsear_diagnostico(raw_result)
        if diag.columnas_detectadas:
            self._actualizar_combo_columnas(diag.columnas_detectadas)
        if diag.modo_pantalla != MODO_NO_DETECTADO:
            self._escaneo_pantalla = SenecaEscaneoPantalla(
                modo_pantalla=diag.modo_pantalla,
                columnas=diag.columnas_detectadas or self._columnas_detectadas,
                alumnos_en_tabla=diag.rows_matched_students,
                alumno_detectado_en_ficha=diag.alumno_detectado_en_ficha,
                puede_avanzar_en_ficha=diag.puede_avanzar_en_ficha,
            )
            self._actualizar_guia_bar()
        dlg = QDialog(self)
        dlg.setWindowTitle("Diagnóstico rápido de pantalla Séneca")
        dlg.resize(620, 380)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        txt = QPlainTextEdit()
        txt.setReadOnly(True)
        txt.setFont(QFont("Monospace", 9))
        txt.setPlainText(diag.summary_text or "Sin datos de diagnóstico.")
        lay.addWidget(txt, 1)

        btns = QHBoxLayout()
        btn_copy = QPushButton("📋 Copiar diagnóstico")
        btn_copy.setProperty("class", "outlinedBtn")
        btn_copy.clicked.connect(lambda: (
            QGuiApplication.clipboard().setText(diag.summary_text),
            self.on_toast("Diagnóstico copiado al portapapeles"),
        ))
        btn_close = QPushButton("Cerrar")
        btn_close.setProperty("class", "primaryBtn")
        btn_close.clicked.connect(dlg.accept)
        btns.addStretch(1)
        btns.addWidget(btn_copy)
        btns.addWidget(btn_close)
        lay.addLayout(btns)
        dlg.exec()

    def _copiar_columna(self) -> None:
        crit_sel = str(self.cmb_criterio.currentData() or "")
        txt = seneca_assistant.construir_texto_columna_criterio(
            filas=self._filas_actuales,
            criterio_seleccionado=crit_sel,
            criterios_actividad=self._criterios_act_actual,
        )
        QGuiApplication.clipboard().setText(txt)
        self.on_toast("Columna de notas copiada al portapapeles")
