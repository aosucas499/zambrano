from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..database import DatabaseManager, get_asset_path
from .alumnos_view import AlumnosView
from .claustro_import_view import ClaustroView, ImportarBackupView
from .diario_view import DiarioView
from .dialogs import AjustesHorarioDialog
from .evaluacion_view import EvaluacionView


class MainWindow(QMainWindow):
    def __init__(self, db: DatabaseManager, initial_backup_path: str | None = None):
        super().__init__()
        self.db = db
        self.dark_mode = self.db.get_config("tema_oscuro") == "true"

        self.setWindowTitle("Cuaderno de Zambrano — Edición Linux")
        self.resize(1240, 820)
        icon_path = get_asset_path("cuaderno_zambrano.png")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        central = QWidget()
        self.setCentralWidget(central)
        root_lay = QHBoxLayout(central)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 1. Navigation Rail izquierda
        nav_rail = QFrame()
        nav_rail.setObjectName("NavRail")
        nav_rail.setFixedWidth(230)
        nav_lay = QVBoxLayout(nav_rail)
        nav_lay.setContentsMargins(14, 18, 14, 18)
        nav_lay.setSpacing(8)

        brand_row = QHBoxLayout()
        if icon_path.exists():
            lbl_ico = QLabel()
            lbl_ico.setPixmap(QPixmap(str(icon_path)).scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            brand_row.addWidget(lbl_ico)
        brand_col = QVBoxLayout()
        lbl_brand = QLabel("Cuaderno de\nZambrano")
        lbl_brand.setObjectName("NavBrandTitle")
        lbl_sub = QLabel("Edición Linux 100% Local")
        lbl_sub.setObjectName("NavBrandSub")
        brand_col.addWidget(lbl_brand)
        brand_col.addWidget(lbl_sub)
        brand_row.addLayout(brand_col)
        nav_lay.addLayout(brand_row)
        nav_lay.addSpacing(16)

        self.nav_buttons: list[QPushButton] = []
        nav_defs = [
            ("📅  Diario de Clases", 0),
            ("👥  Alumnado y Conducta", 1),
            ("📊  Evaluación y Centro", 2),
        ]
        for label, idx in nav_defs:
            btn = QPushButton(label)
            btn.setProperty("class", "navButton")
            btn.clicked.connect(lambda _=False, i=idx: self._cambiar_seccion(i))
            nav_lay.addWidget(btn)
            self.nav_buttons.append(btn)

        nav_lay.addStretch()

        # Accesos rápidos en barra lateral para Android <-> Linux
        lbl_sync = QLabel("INTERCAMBIO ANDROID")
        lbl_sync.setStyleSheet("font-size:10px; font-weight:800; color:#64748B; letter-spacing:0.6px;")
        nav_lay.addWidget(lbl_sync)

        btn_side_open = QPushButton("📂 Abrir Copia (.json)")
        btn_side_open.setProperty("class", "tealBtn")
        btn_side_open.clicked.connect(lambda: self.import_view.restaurar_copia_json())
        nav_lay.addWidget(btn_side_open)

        btn_side_save = QPushButton("💾 Exportar Copia (.json)")
        btn_side_save.setProperty("class", "primaryBtn")
        btn_side_save.clicked.connect(lambda: self.import_view.exportar_copia_json())
        nav_lay.addWidget(btn_side_save)

        root_lay.addWidget(nav_rail)

        # 2. Área principal derecha (TopBar + Contenido)
        right_col = QWidget()
        right_lay = QVBoxLayout(right_col)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(0)

        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(60)
        tb_lay = QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(20, 8, 20, 8)

        self.lbl_top_title = QLabel("Diario de Clases")
        self.lbl_top_title.setObjectName("TopTitle")

        self.lbl_docente_badge = QLabel()
        self.lbl_docente_badge.setObjectName("DocenteBadge")

        self.btn_theme = QPushButton("🌙 Oscuro")
        self.btn_theme.clicked.connect(self._toggle_theme)

        self.btn_gear = QPushButton("⚙ Ajustes Horario")
        self.btn_gear.setProperty("class", "outlinedBtn")
        self.btn_gear.clicked.connect(self._on_gear_clicked)

        tb_lay.addWidget(self.lbl_top_title)
        tb_lay.addStretch()
        tb_lay.addWidget(self.lbl_docente_badge)
        tb_lay.addSpacing(8)
        tb_lay.addWidget(self.btn_theme)
        tb_lay.addWidget(self.btn_gear)
        right_lay.addWidget(top_bar)

        # Stack de vistas principales
        self.stack = QStackedWidget()
        self.diario_view = DiarioView(
            db=self.db,
            on_toast=self._mostrar_toast,
            on_ir_a_alumnos_unidad=self._ir_a_alumnos_de_clase,
            on_abrir_ajustes_horario=self._abrir_ajustes_horario,
        )
        self.alumnos_view = AlumnosView(
            db=self.db,
            on_toast=self._mostrar_toast,
            get_fecha_activa=lambda: self.diario_view.fecha_actual,
        )

        # Sección 2 (como ResumenScreen en Android: Evaluación | Claustro | Importar Archivos)
        self.resumen_tabs = QTabWidget()
        self.evaluacion_view = EvaluacionView(
            db=self.db,
            on_toast=self._mostrar_toast,
            on_ir_a_importar=lambda: self.resumen_tabs.setCurrentIndex(2),
        )
        self.claustro_view = ClaustroView(
            db=self.db,
            on_toast=self._mostrar_toast,
        )
        self.import_view = ImportarBackupView(
            db=self.db,
            on_toast=self._mostrar_toast,
            on_data_reloaded=self._recargar_todo,
        )

        self.resumen_tabs.addTab(self.evaluacion_view, "📊 Evaluación")
        self.resumen_tabs.addTab(self.claustro_view, "👨‍🏫 Claustro")
        self.resumen_tabs.addTab(self.import_view, "📁 Importar y Copia de Seguridad")

        self.stack.addWidget(self.diario_view)
        self.stack.addWidget(self.alumnos_view)
        self.stack.addWidget(self.resumen_tabs)
        right_lay.addWidget(self.stack, 1)

        root_lay.addWidget(right_col, 1)

        self._aplicar_tema()
        self._actualizar_cabecera_docente()
        self._cambiar_seccion(0)

        if initial_backup_path:
            self.import_view.restaurar_copia_json(initial_backup_path)

    def _aplicar_tema(self):
        qss = theme.DARK_STYLESHEET if self.dark_mode else theme.LIGHT_STYLESHEET
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(qss)
        self.setStyleSheet(qss)
        self.btn_theme.setText("☀ Claro" if self.dark_mode else "🌙 Oscuro")

    def _toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self.db.set_config("tema_oscuro", "true" if self.dark_mode else "false")
        self._aplicar_tema()

    def _actualizar_cabecera_docente(self):
        doc = self.db.get_docente_activo().strip() or "Sin docente"
        self.lbl_docente_badge.setText(f"👤 {doc}")
        n_comp = len(self.db.get_companeros())
        self.resumen_tabs.setTabText(1, f"👨‍🏫 Claustro ({n_comp})")

    def _cambiar_seccion(self, idx: int):
        self.stack.setCurrentIndex(idx)
        titulos = ["Diario de Clases", "Alumnado y Conducta", "Evaluación"]
        self.lbl_top_title.setText(titulos[idx])

        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == idx else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        if idx == 2:
            self.btn_gear.setText("⚙ Gestión Actividades")
        else:
            self.btn_gear.setText("⚙ Ajustes Horario")

        self._recargar_vista_actual(idx)

    def _recargar_vista_actual(self, idx: int):
        if idx == 0:
            self.diario_view.refresh()
        elif idx == 1:
            self.alumnos_view.refresh()
        elif idx == 2:
            self.evaluacion_view.refresh()
            self.claustro_view.refresh()

    def _recargar_todo(self):
        self._actualizar_cabecera_docente()
        self.diario_view.refresh()
        self.alumnos_view.refresh()
        self.evaluacion_view.refresh()
        self.claustro_view.refresh()

    def _ir_a_alumnos_de_clase(self, grupo: str):
        self.alumnos_view.navegar_a_grupo(grupo)
        self._cambiar_seccion(1)

    def _on_gear_clicked(self):
        if self.stack.currentIndex() == 2:
            self.evaluacion_view.abrir_gestion_actividades()
        else:
            self._abrir_ajustes_horario()

    def _abrir_ajustes_horario(self):
        dlg = AjustesHorarioDialog(
            db=self.db,
            docente_activo=self.db.get_docente_activo(),
            on_changed=lambda msg: (self._recargar_todo(), self._mostrar_toast(msg)),
            parent=self,
        )
        dlg.exec()

    def _mostrar_toast(self, mensaje: str):
        self.statusBar().showMessage(mensaje, 4500)
