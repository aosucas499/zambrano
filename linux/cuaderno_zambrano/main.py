from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

# Permite ejecutar QtWebEngine de forma portable dentro de AppImage en cualquier distro Linux
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox")
os.environ.setdefault("QTWEBENGINE_DISABLE_SANDBOX", "1")

# Permite ejecutar tanto como paquete (-m cuaderno_zambrano.main) como script directo
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication

from cuaderno_zambrano.database import DatabaseManager
from cuaderno_zambrano.ui.main_window import MainWindow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cuaderno de Zambrano — Edición Linux")
    parser.add_argument("backup", nargs="?", help="Ruta opcional a un archivo .json de copia de seguridad para abrir directamente")
    parser.add_argument("--db", help="Ruta opcional a la base de datos SQLite local")
    args = parser.parse_args(argv)

    app = QApplication(sys.argv)
    app.setApplicationName("Cuaderno de Zambrano")
    app.setOrganizationName("CuadernoZambrano")

    db = DatabaseManager(db_path=args.db)
    db.inicializar_si_vacio()

    window = MainWindow(db=db, initial_backup_path=args.backup)
    window.show()

    exit_code = app.exec()
    db.close()
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
