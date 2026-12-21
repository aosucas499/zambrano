from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from . import csv_parser, fictional_seeder
from .models import (
    ActividadEvaluacion,
    Alumno,
    CompaneroCen,
    ConfiguracionApp,
    CriterioEvaluacion,
    DiarioClase,
    FilaAlumnoGlobal,
    HorarioSlot,
    NotaEvaluacion,
    RegistroConducta,
)


def default_db_path() -> Path:
    data_home = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    app_dir = data_home / "cuaderno-zambrano"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir / "cuaderno.db"


def get_asset_path(filename: str) -> Path:
    # Soporta ejecución empaquetada con PyInstaller (_MEIPASS) o directa desde código fuente
    base = getattr(sys, "_MEIPASS", None)
    if base:
        candidate = Path(base) / "assets" / filename
        if candidate.exists():
            return candidate
    return Path(__file__).resolve().parent / "assets" / filename


class DatabaseManager:
    def __init__(self, db_path: Optional[Path | str] = None):
        self.db_path = Path(db_path) if db_path else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._crear_tablas()

    def close(self) -> None:
        self.conn.close()

    def _crear_tablas(self) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS alumnos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nie TEXT NOT NULL DEFAULT '',
                nombreCompleto TEXT NOT NULL,
                primerApellido TEXT NOT NULL DEFAULT '',
                segundoApellido TEXT NOT NULL DEFAULT '',
                nombre TEXT NOT NULL DEFAULT '',
                curso TEXT NOT NULL DEFAULT '',
                unidad TEXT NOT NULL DEFAULT '',
                unidadNormalizada TEXT NOT NULL DEFAULT '',
                telefonoUrgencia TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS companeros_cen (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                email TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS horario_semanal (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                docente TEXT NOT NULL DEFAULT '',
                diaSemana INTEGER NOT NULL,
                horaInicio TEXT NOT NULL,
                horaFin TEXT NOT NULL,
                grupo TEXT NOT NULL DEFAULT '',
                asignatura TEXT NOT NULL DEFAULT '',
                aula TEXT NOT NULL DEFAULT '',
                colorHex TEXT NOT NULL DEFAULT '#1E88E5'
            );

            CREATE TABLE IF NOT EXISTS diario_clases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                fechaVisible TEXT NOT NULL,
                hora TEXT NOT NULL,
                grupo TEXT NOT NULL DEFAULT '',
                actividad TEXT NOT NULL DEFAULT '',
                observaciones TEXT NOT NULL DEFAULT '',
                completada INTEGER NOT NULL DEFAULT 0,
                llaveUnica TEXT NOT NULL DEFAULT '',
                orden INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS registro_conducta (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alumnoId INTEGER NOT NULL,
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                tipo TEXT NOT NULL,
                observacion TEXT NOT NULL DEFAULT '',
                timestamp INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS criterios_evaluacion (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                area TEXT NOT NULL,
                ciclo TEXT NOT NULL DEFAULT '',
                curso TEXT NOT NULL,
                ceNumero TEXT NOT NULL DEFAULT '',
                codigo TEXT NOT NULL,
                descripcion TEXT NOT NULL DEFAULT '',
                saberesBasicos TEXT NOT NULL DEFAULT '',
                competencia TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS actividades_evaluacion (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                area TEXT NOT NULL,
                curso TEXT NOT NULL,
                grupo TEXT NOT NULL,
                unidadSda TEXT NOT NULL DEFAULT 'SA1',
                criteriosCodigosJson TEXT NOT NULL DEFAULT '[]',
                fechaCreacion INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS notas_evaluacion (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alumnoNombre TEXT NOT NULL,
                actividadId INTEGER NOT NULL,
                area TEXT NOT NULL,
                curso TEXT NOT NULL,
                grupo TEXT NOT NULL,
                unidadSda TEXT NOT NULL DEFAULT 'SA1',
                criterioCodigo TEXT NOT NULL,
                valor REAL
            );

            CREATE TABLE IF NOT EXISTS configuracion_app (
                clave TEXT PRIMARY KEY,
                valor TEXT NOT NULL DEFAULT ''
            );
            """
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # INICIALIZACIÓN Y CRITERIOS OFICIALES
    # ------------------------------------------------------------------

    def inicializar_si_vacio(self) -> None:
        if self.get_config("bd_inicializada") != "true":
            with self.conn:
                if self.conn.execute("SELECT COUNT(*) FROM horario_semanal").fetchone()[0] == 0:
                    slots = []
                    for doc in fictional_seeder.get_docentes_ejemplo():
                        slots.extend(fictional_seeder.get_horario_ejemplo(doc))
                    self._insert_slots(slots)
                    self.set_config("docente_activo", fictional_seeder.DOCENTE_DEFECTO)
                if self.conn.execute("SELECT COUNT(*) FROM alumnos").fetchone()[0] == 0:
                    self._insert_alumnos(fictional_seeder.get_alumnos_ejemplo())
                if self.conn.execute("SELECT COUNT(*) FROM companeros_cen").fetchone()[0] == 0:
                    self._insert_companeros(fictional_seeder.get_claustro_ejemplo())
                self.set_config("bd_inicializada", "true")
        self.asegurar_criterios_precargados()
        self.deduplicar_notas()
        self._reparar_criterios_actividades()

    def asegurar_criterios_precargados(self) -> int:
        count = self.conn.execute("SELECT COUNT(*) FROM criterios_evaluacion").fetchone()[0]
        if count > 0:
            return count
        asset_file = get_asset_path("ce_primaria.csv")
        if not asset_file.exists():
            return 0
        raw = asset_file.read_bytes()
        criterios = csv_parser.parse_criterios_evaluacion(raw)
        if criterios:
            with self.conn:
                self.conn.executemany(
                    """
                    INSERT INTO criterios_evaluacion
                    (area, ciclo, curso, ceNumero, codigo, descripcion, saberesBasicos, competencia)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (c.area, c.ciclo, c.curso, c.ceNumero, c.codigo, c.descripcion, c.saberesBasicos, c.competencia)
                        for c in criterios
                    ],
                )
        return len(criterios)

    def cargar_muestra_literatura(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM horario_semanal")
            self.conn.execute("DELETE FROM diario_clases")
            self.conn.execute("DELETE FROM alumnos")
            self.conn.execute("DELETE FROM companeros_cen")
            self.conn.execute("DELETE FROM registro_conducta")
            slots = []
            for doc in fictional_seeder.get_docentes_ejemplo():
                slots.extend(fictional_seeder.get_horario_ejemplo(doc))
            self._insert_slots(slots)
            self._insert_alumnos(fictional_seeder.get_alumnos_ejemplo())
            self._insert_companeros(fictional_seeder.get_claustro_ejemplo())
            self.set_config("docente_activo", fictional_seeder.DOCENTE_DEFECTO)
            self.set_config("bd_inicializada", "true")

    def limpiar_todos_los_datos(self) -> None:
        with self.conn:
            for tbl in (
                "horario_semanal",
                "diario_clases",
                "alumnos",
                "companeros_cen",
                "registro_conducta",
                "actividades_evaluacion",
                "notas_evaluacion",
                "configuracion_app",
            ):
                self.conn.execute(f"DELETE FROM {tbl}")
            self.set_config("docente_activo", "")
            self.set_config("bd_inicializada", "true")

    # ------------------------------------------------------------------
    # CONFIGURACIÓN
    # ------------------------------------------------------------------

    def get_config(self, clave: str, default: Optional[str] = None) -> Optional[str]:
        row = self.conn.execute(
            "SELECT valor FROM configuracion_app WHERE clave = ?", (clave,)
        ).fetchone()
        return row["valor"] if row else default

    def set_config(self, clave: str, valor: str) -> None:
        self.conn.execute(
            """
            INSERT INTO configuracion_app (clave, valor) VALUES (?, ?)
            ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor
            """,
            (clave, valor),
        )
        self.conn.commit()

    def get_docente_activo(self) -> str:
        val = self.get_config("docente_activo")
        return val if val is not None else fictional_seeder.DOCENTE_DEFECTO

    def set_docente_activo(self, docente: str) -> None:
        self.set_config("docente_activo", docente)

    def get_asignaciones_unidades_areas(self) -> dict[str, set[str]]:
        raw = self.get_config("unidades_areas_asignadas")
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            return {k: set(v) for k, v in data.items() if isinstance(v, list)}
        except Exception:
            return {}

    def guardar_asignaciones_unidades_areas(self, asignaciones: dict[str, set[str]]) -> None:
        serializable = {k: sorted(v) for k, v in asignaciones.items()}
        self.set_config("unidades_areas_asignadas", json.dumps(serializable, ensure_ascii=False))

    def get_todas_configs(self) -> list[ConfiguracionApp]:
        rows = self.conn.execute("SELECT clave, valor FROM configuracion_app ORDER BY clave").fetchall()
        return [ConfiguracionApp(clave=r["clave"], valor=r["valor"]) for r in rows]

    # ------------------------------------------------------------------
    # HORARIO Y DIARIO
    # ------------------------------------------------------------------

    def get_todos_docentes(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT docente FROM horario_semanal WHERE TRIM(docente) != '' ORDER BY docente"
        ).fetchall()
        return [r["docente"] for r in rows]

    def get_slots_por_docente(self, docente: str) -> list[HorarioSlot]:
        rows = self.conn.execute(
            "SELECT * FROM horario_semanal WHERE docente = ? ORDER BY diaSemana, horaInicio",
            (docente,),
        ).fetchall()
        return [self._row_to_slot(r) for r in rows]

    def get_todos_slots_directo(self) -> list[HorarioSlot]:
        rows = self.conn.execute("SELECT * FROM horario_semanal ORDER BY id").fetchall()
        return [self._row_to_slot(r) for r in rows]

    def guardar_slot(self, slot: HorarioSlot) -> int:
        with self.conn:
            if slot.id == 0:
                cur = self.conn.execute(
                    """
                    INSERT INTO horario_semanal (docente, diaSemana, horaInicio, horaFin, grupo, asignatura, aula, colorHex)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (slot.docente, slot.diaSemana, slot.horaInicio, slot.horaFin, slot.grupo, slot.asignatura, slot.aula, slot.colorHex),
                )
                return int(cur.lastrowid)
            else:
                self.conn.execute(
                    """
                    UPDATE horario_semanal
                    SET docente=?, diaSemana=?, horaInicio=?, horaFin=?, grupo=?, asignatura=?, aula=?, colorHex=?
                    WHERE id=?
                    """,
                    (slot.docente, slot.diaSemana, slot.horaInicio, slot.horaFin, slot.grupo, slot.asignatura, slot.aula, slot.colorHex, slot.id),
                )
                return slot.id

    def eliminar_slot(self, slot_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM horario_semanal WHERE id = ?", (slot_id,))

    def sincronizar_dia_lectivo(self, fecha: date, docente: str) -> bool:
        dia_num = fecha.isoweekday()  # 1=Lun .. 7=Dom
        if dia_num in (6, 7):
            return False

        fecha_iso = fecha.isoformat()
        fecha_visible = fecha.strftime("%d/%m/%Y")
        id_fecha = fecha.strftime("%Y%m%d")

        slots_dia = self.conn.execute(
            "SELECT * FROM horario_semanal WHERE docente = ? AND diaSemana = ? ORDER BY horaInicio",
            (docente, dia_num),
        ).fetchall()

        llaves_existentes = {
            r["llaveUnica"]
            for r in self.conn.execute(
                "SELECT llaveUnica FROM diario_clases WHERE fecha = ?", (fecha_iso,)
            ).fetchall()
        }

        nuevas: list[DiarioClase] = []
        for idx, r in enumerate(slots_dia):
            slot = self._row_to_slot(r)
            hora_limpia = slot.horaInicio.replace(":", "")
            llave = f"{id_fecha}_{hora_limpia}"
            if llave not in llaves_existentes:
                nuevas.append(
                    DiarioClase(
                        fecha=fecha_iso,
                        fechaVisible=fecha_visible,
                        hora=slot.tramo_horario,
                        grupo=slot.etiqueta_completa,
                        actividad="",
                        observaciones=f"Aula: {slot.aula}" if slot.aula.strip() else "",
                        completada=False,
                        llaveUnica=llave,
                        orden=idx,
                    )
                )

        if nuevas:
            with self.conn:
                self._insert_diarios(nuevas)
        return True

    def get_clases_por_fecha(self, fecha_iso: str) -> list[DiarioClase]:
        rows = self.conn.execute(
            "SELECT * FROM diario_clases WHERE fecha = ? ORDER BY orden, hora, id",
            (fecha_iso,),
        ).fetchall()
        return [self._row_to_diario(r) for r in rows]

    def get_todos_diarios_directo(self) -> list[DiarioClase]:
        rows = self.conn.execute("SELECT * FROM diario_clases ORDER BY id").fetchall()
        return [self._row_to_diario(r) for r in rows]

    def actualizar_actividad_y_observaciones(self, clase_id: int, actividad: str, observaciones: str) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE diario_clases SET actividad = ?, observaciones = ? WHERE id = ?",
                (actividad.strip(), observaciones.strip(), clase_id),
            )

    def toggle_completada(self, clase_id: int, completada: bool) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE diario_clases SET completada = ? WHERE id = ?",
                (1 if completada else 0, clase_id),
            )

    # ------------------------------------------------------------------
    # ALUMNOS Y CONDUCTA
    # ------------------------------------------------------------------

    def get_todas_unidades(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT DISTINCT unidad FROM alumnos WHERE TRIM(unidad) != '' ORDER BY unidad"
        ).fetchall()
        return [r["unidad"] for r in rows]

    def get_alumnos(self, unidad: str = "", busqueda: str = "") -> list[Alumno]:
        if unidad.strip():
            rows = self.conn.execute(
                "SELECT * FROM alumnos WHERE unidad = ? ORDER BY primerApellido COLLATE NOCASE, segundoApellido COLLATE NOCASE, nombre COLLATE NOCASE",
                (unidad,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM alumnos ORDER BY primerApellido COLLATE NOCASE, segundoApellido COLLATE NOCASE, nombre COLLATE NOCASE"
            ).fetchall()
        lista = [self._row_to_alumno(r) for r in rows]
        q = busqueda.strip().lower()
        if q:
            lista = [
                a for a in lista
                if q in a.nombreCompleto.lower() or q in a.unidad.lower()
            ]
        return lista

    def get_todos_alumnos_directo(self) -> list[Alumno]:
        rows = self.conn.execute("SELECT * FROM alumnos ORDER BY id").fetchall()
        return [self._row_to_alumno(r) for r in rows]

    def get_conteo_conductas_hoy_por_alumno(self, fecha_iso: str) -> dict[int, tuple[int, int, int]]:
        """Devuelve dict[alumnoId] -> (positivos_hoy, negativos_hoy, observaciones_hoy)."""
        rows = self.conn.execute(
            """
            SELECT alumnoId, tipo, COUNT(*) as cnt
            FROM registro_conducta
            WHERE fecha = ?
            GROUP BY alumnoId, tipo
            """,
            (fecha_iso,),
        ).fetchall()
        res: dict[int, list[int]] = {}
        for r in rows:
            aid = int(r["alumnoId"])
            bucket = res.setdefault(aid, [0, 0, 0])
            t = r["tipo"]
            if t == "POSITIVO":
                bucket[0] = int(r["cnt"])
            elif t == "NEGATIVO":
                bucket[1] = int(r["cnt"])
            elif t == "OBSERVACION":
                bucket[2] = int(r["cnt"])
        return {k: (v[0], v[1], v[2]) for k, v in res.items()}

    def agregar_registro_conducta(self, alumno_id: int, fecha_iso: str, hora: str, tipo: str, observacion: str) -> int:
        ts = int(time.time() * 1000)
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO registro_conducta (alumnoId, fecha, hora, tipo, observacion, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (alumno_id, fecha_iso, hora, tipo, observacion.strip(), ts),
            )
            return int(cur.lastrowid)

    def quitar_ultimo_registro(self, alumno_id: int, fecha_iso: str, tipo: str) -> None:
        row = self.conn.execute(
            """
            SELECT id FROM registro_conducta
            WHERE alumnoId = ? AND fecha = ? AND tipo = ?
            ORDER BY id DESC LIMIT 1
            """,
            (alumno_id, fecha_iso, tipo),
        ).fetchone()
        if row:
            with self.conn:
                self.conn.execute("DELETE FROM registro_conducta WHERE id = ?", (row["id"],))

    def get_registros_por_alumno(self, alumno_id: int) -> list[RegistroConducta]:
        rows = self.conn.execute(
            "SELECT * FROM registro_conducta WHERE alumnoId = ? ORDER BY fecha DESC, timestamp DESC, id DESC",
            (alumno_id,),
        ).fetchall()
        return [self._row_to_conducta(r) for r in rows]

    def get_totales_conducta_alumno(self, alumno_id: int) -> tuple[int, int]:
        pos = self.conn.execute(
            "SELECT COUNT(*) FROM registro_conducta WHERE alumnoId = ? AND tipo = 'POSITIVO'",
            (alumno_id,),
        ).fetchone()[0]
        neg = self.conn.execute(
            "SELECT COUNT(*) FROM registro_conducta WHERE alumnoId = ? AND tipo = 'NEGATIVO'",
            (alumno_id,),
        ).fetchone()[0]
        return int(pos), int(neg)

    def eliminar_registro_conducta(self, registro_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM registro_conducta WHERE id = ?", (registro_id,))

    def get_todas_conductas_directo(self) -> list[RegistroConducta]:
        rows = self.conn.execute("SELECT * FROM registro_conducta ORDER BY id").fetchall()
        return [self._row_to_conducta(r) for r in rows]

    # ------------------------------------------------------------------
    # CLAUSTRO
    # ------------------------------------------------------------------

    def get_companeros(self, busqueda: str = "") -> list[CompaneroCen]:
        rows = self.conn.execute("SELECT * FROM companeros_cen ORDER BY id").fetchall()
        lista = [self._row_to_companero(r) for r in rows]
        q = busqueda.strip().lower()
        if q:
            lista = [c for c in lista if q in c.nombre.lower() or q in c.email.lower()]
        return lista

    def get_todos_companeros_directo(self) -> list[CompaneroCen]:
        rows = self.conn.execute("SELECT * FROM companeros_cen ORDER BY id").fetchall()
        return [self._row_to_companero(r) for r in rows]

    # ------------------------------------------------------------------
    # IMPORTACIONES CSV
    # ------------------------------------------------------------------

    def importar_horario_desde_bytes(self, raw: bytes, docente: str) -> int:
        slots = csv_parser.parse_fet_horario(raw, docente)
        if slots:
            with self.conn:
                self.conn.execute("DELETE FROM horario_semanal")
                self.conn.execute("DELETE FROM diario_clases")
                self._insert_slots(slots)
                self.set_config("docente_activo", docente)
                self.set_config("bd_inicializada", "true")
        return len(slots)

    def importar_alumnos_desde_bytes(self, raw: bytes, unidades_filtro: set[str] | None = None) -> int:
        alumnos = csv_parser.parse_seneca_alumnos(raw, unidades_filtro or set())
        if alumnos:
            with self.conn:
                self.conn.execute("DELETE FROM alumnos")
                self._insert_alumnos(alumnos)
                self.set_config("bd_inicializada", "true")
        return len(alumnos)

    def importar_companeros_desde_bytes(self, raw: bytes) -> int:
        lista = csv_parser.parse_rel_per_cen(raw)
        if lista:
            with self.conn:
                self.conn.execute("DELETE FROM companeros_cen")
                self._insert_companeros(lista)
                self.set_config("bd_inicializada", "true")
        return len(lista)

    # ------------------------------------------------------------------
    # EVALUACIÓN LOMLOE
    # ------------------------------------------------------------------

    def get_todos_criterios(self) -> list[CriterioEvaluacion]:
        rows = self.conn.execute("SELECT * FROM criterios_evaluacion ORDER BY area, curso, codigo").fetchall()
        return [self._row_to_criterio(r) for r in rows]

    def get_criterios_filtrados(self, area: str, grupo_o_curso: str) -> list[CriterioEvaluacion]:
        criterios = self.get_todos_criterios()
        num_curso = csv_parser.extraer_curso_numero(grupo_o_curso)
        m = re.search(r"(\d+)", num_curso)
        num_buscado = m.group(1) if m else ""

        area_norm = csv_parser.casar_area_con_catalogo(area).lower()
        filtrados = []
        for crit in criterios:
            coincide_area = (not area.strip()) or (
                crit.area.lower() == area.strip().lower()
                or csv_parser.casar_area_con_catalogo(crit.area).lower() == area_norm
            )
            m_crit = re.search(r"(\d+)", crit.curso)
            num_crit = m_crit.group(1) if m_crit else ""
            if coincide_area and (not num_buscado or num_crit == num_buscado):
                filtrados.append(crit)

        if filtrados:
            return sorted(filtrados, key=lambda c: c.codigo)

        # Fallback por área si el nombre del grupo no contiene número de curso
        return sorted(
            [
                crit for crit in criterios
                if (not area.strip())
                or crit.area.lower() == area.strip().lower()
                or csv_parser.casar_area_con_catalogo(crit.area).lower() == area_norm
            ],
            key=lambda c: c.codigo,
        )

    def get_areas_disponibles(self, grupo: str) -> list[str]:
        asignaciones = self.get_asignaciones_unidades_areas()
        if grupo.strip() and asignaciones.get(grupo.strip()):
            return sorted(asignaciones[grupo.strip()])
        rows = self.conn.execute(
            "SELECT DISTINCT area FROM criterios_evaluacion WHERE TRIM(area) != '' ORDER BY area"
        ).fetchall()
        areas = [r["area"] for r in rows]
        return areas if areas else ["Cono", "Ed. Artística", "Ed. Física", "Francés", "Inglés", "Lengua", "Matemáticas"]

    def get_alumnos_evaluacion(self, grupo: str) -> list[Alumno]:
        todos = self.get_alumnos()
        g = grupo.strip().lower()
        if g:
            filtrados = [
                a for a in todos
                if a.unidad.strip().lower() == g or a.unidadNormalizada.strip().lower() == g
            ]
        else:
            filtrados = todos
        return sorted(
            filtrados,
            key=lambda a: (a.primerApellido.lower(), a.segundoApellido.lower(), a.nombre.lower()),
        )

    def get_todas_actividades_directo(self) -> list[ActividadEvaluacion]:
        rows = self.conn.execute("SELECT * FROM actividades_evaluacion ORDER BY id").fetchall()
        return [self._row_to_actividad(r) for r in rows]

    def get_actividades_sda(self, unidad_sda: str, grupo: str, area: str) -> list[ActividadEvaluacion]:
        todas = self.get_todas_actividades_directo()
        return [
            act for act in todas
            if act.unidadSda == unidad_sda
            and (not grupo.strip() or act.grupo.lower() == grupo.strip().lower())
            and (not area.strip() or act.area.lower() == area.strip().lower())
        ]

    def get_todas_notas_directo(self) -> list[NotaEvaluacion]:
        rows = self.conn.execute("SELECT * FROM notas_evaluacion ORDER BY id").fetchall()
        return [self._row_to_nota(r) for r in rows]

    def _reparar_criterios_actividades(self) -> None:
        rows = self.conn.execute(
            "SELECT id, criteriosCodigosJson FROM actividades_evaluacion"
        ).fetchall()
        updates: list[tuple[str, int]] = []
        for r in rows:
            raw_json = (r["criteriosCodigosJson"] or "").strip()
            try:
                parsed = json.loads(raw_json) if raw_json else []
            except Exception:
                parsed = []
            if not parsed:
                cod_rows = self.conn.execute(
                    """
                    SELECT DISTINCT criterioCodigo FROM notas_evaluacion
                    WHERE actividadId = ? AND TRIM(criterioCodigo) != ''
                    ORDER BY id
                    """,
                    (int(r["id"]),),
                ).fetchall()
                cods = [cr["criterioCodigo"] for cr in cod_rows]
                if cods:
                    updates.append((json.dumps(cods, ensure_ascii=False), int(r["id"])))
        if updates:
            with self.conn:
                self.conn.executemany(
                    "UPDATE actividades_evaluacion SET criteriosCodigosJson = ? WHERE id = ?",
                    updates,
                )

    @staticmethod
    def normalizar_nombre_actividad(nombre: str) -> str:
        return " ".join(nombre.strip().split()).lower()

    def existe_nombre_actividad_en_grupo_y_sda(
        self,
        nombre: str,
        grupo: str,
        unidad_sda: str,
        excluir_id: int | None = None,
    ) -> bool:
        norm_nombre = self.normalizar_nombre_actividad(nombre)
        if not norm_nombre:
            return False
        norm_grupo = grupo.strip().lower()
        norm_sda = unidad_sda.strip().lower()
        rows = self.conn.execute(
            "SELECT id, nombre, grupo, unidadSda FROM actividades_evaluacion"
        ).fetchall()
        for r in rows:
            if excluir_id is not None and int(r["id"]) == excluir_id:
                continue
            if (
                (r["grupo"] or "").strip().lower() == norm_grupo
                and (r["unidadSda"] or "").strip().lower() == norm_sda
                and self.normalizar_nombre_actividad(r["nombre"] or "") == norm_nombre
            ):
                return True
        return False

    def crear_actividad(self, actividad: ActividadEvaluacion, criterios_codigos: list[str], alumnos: list[Alumno]) -> int:
        nombre_limpio = actividad.nombre.strip()
        if not nombre_limpio:
            raise ValueError("El nombre de la actividad no puede estar vacío.")
        if self.existe_nombre_actividad_en_grupo_y_sda(nombre_limpio, actividad.grupo, actividad.unidadSda):
            sda_lbl = actividad.unidadSda.replace("SA", "SdA ")
            raise ValueError(f"Ya existe una actividad llamada '{nombre_limpio}' en {actividad.grupo} ({sda_lbl}).")

        ts = actividad.fechaCreacion or int(time.time() * 1000)
        if criterios_codigos:
            json_codigos = json.dumps(criterios_codigos, ensure_ascii=False)
        elif actividad.criteriosCodigosJson and actividad.criteriosCodigosJson.strip() not in ("", "[]"):
            json_codigos = actividad.criteriosCodigosJson
        else:
            json_codigos = "[]"
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO actividades_evaluacion (nombre, area, curso, grupo, unidadSda, criteriosCodigosJson, fechaCreacion)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (nombre_limpio, actividad.area, actividad.curso, actividad.grupo, actividad.unidadSda, json_codigos, ts),
            )
            act_id = int(cur.lastrowid)
            notas_iniciales = []
            for al in alumnos:
                for cod in criterios_codigos:
                    notas_iniciales.append(
                        (al.nombreCompleto, act_id, actividad.area, actividad.curso, actividad.grupo, actividad.unidadSda, cod, None)
                    )
            if notas_iniciales:
                self.conn.executemany(
                    """
                    INSERT INTO notas_evaluacion (alumnoNombre, actividadId, area, curso, grupo, unidadSda, criterioCodigo, valor)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    notas_iniciales,
                )
            return act_id

    def duplicar_actividad(self, origen: ActividadEvaluacion, grupo_destino: str) -> int:
        destino = grupo_destino.strip()
        if not destino:
            raise ValueError("El grupo de destino no puede estar vacío.")
        if self.existe_nombre_actividad_en_grupo_y_sda(origen.nombre, destino, origen.unidadSda):
            sda_lbl = origen.unidadSda.replace("SA", "SdA ")
            raise ValueError(f"Ya existe una actividad llamada '{origen.nombre.strip()}' en {destino} ({sda_lbl}).")
        curso_dest = csv_parser.extraer_curso_numero(destino)
        try:
            codigos = [str(c) for c in json.loads(origen.criteriosCodigosJson or "[]")]
        except Exception:
            codigos = []

        alumnos_dest = self.get_alumnos_evaluacion(destino)
        asignaciones = self.get_asignaciones_unidades_areas()
        if destino in asignaciones and asignaciones[destino] and origen.area not in asignaciones[destino]:
            asignaciones[destino].add(origen.area)
            self.guardar_asignaciones_unidades_areas(asignaciones)

        copia = ActividadEvaluacion(
            nombre=origen.nombre,
            area=origen.area,
            curso=curso_dest,
            grupo=destino,
            unidadSda=origen.unidadSda,
            criteriosCodigosJson=origen.criteriosCodigosJson,
        )
        return self.crear_actividad(copia, codigos, alumnos_dest)

    @staticmethod
    def calcular_siguiente_sda(unidad_sda_actual: str) -> Optional[str]:
        m = re.search(r"(\d+)", (unidad_sda_actual or "").strip())
        if not m:
            return None
        num = int(m.group(1))
        if num < 1 or num >= 12:
            return None
        return f"SA{num + 1}"

    @staticmethod
    def _es_comodin_filtro(valor: Optional[str]) -> bool:
        norm = (valor or "").strip().lower()
        return norm in ("", "todos", "todas")

    @classmethod
    def filtrar_actividades(
        cls,
        actividades: list[ActividadEvaluacion],
        filtro_grupo: Optional[str] = None,
        filtro_area: Optional[str] = None,
        filtro_sda: Optional[str] = None,
    ) -> list[ActividadEvaluacion]:
        g_norm = None if cls._es_comodin_filtro(filtro_grupo) else (filtro_grupo or "").strip().lower()
        a_norm = None if cls._es_comodin_filtro(filtro_area) else (filtro_area or "").strip().lower()
        s_norm = None if cls._es_comodin_filtro(filtro_sda) else (filtro_sda or "").strip().lower()

        return [
            act
            for act in actividades
            if (g_norm is None or (act.grupo or "").strip().lower() == g_norm)
            and (a_norm is None or (act.area or "").strip().lower() == a_norm)
            and (s_norm is None or (act.unidadSda or "").strip().lower() == s_norm)
        ]

    def copiar_actividad_a_siguiente_sda(
        self, origen: ActividadEvaluacion, nuevo_nombre: Optional[str] = None
    ) -> int:
        siguiente_sda = self.calcular_siguiente_sda(origen.unidadSda)
        if not siguiente_sda:
            raise ValueError("La actividad ya está en la última SdA (SdA 12).")
        nombre_final = (nuevo_nombre if nuevo_nombre is not None else origen.nombre).strip()
        if not nombre_final:
            raise ValueError("El nombre de la actividad no puede estar vacío.")
        try:
            codigos = [str(c) for c in json.loads(origen.criteriosCodigosJson or "[]")]
        except Exception:
            codigos = []
        alumnos_grupo = self.get_alumnos_evaluacion(origen.grupo)
        copia = ActividadEvaluacion(
            nombre=nombre_final,
            area=origen.area,
            curso=origen.curso or csv_parser.extraer_curso_numero(origen.grupo),
            grupo=origen.grupo,
            unidadSda=siguiente_sda,
            criteriosCodigosJson=json.dumps(codigos, ensure_ascii=False),
        )
        return self.crear_actividad(copia, codigos, alumnos_grupo)

    def actividad_tiene_notas(self, actividad_id: int) -> bool:
        row = self.conn.execute(
            "SELECT COUNT(*) FROM notas_evaluacion WHERE actividadId = ? AND valor IS NOT NULL",
            (actividad_id,),
        ).fetchone()
        return bool(row and int(row[0]) > 0)

    def get_actividades_con_notas_ids(self) -> set[int]:
        rows = self.conn.execute(
            "SELECT DISTINCT actividadId FROM notas_evaluacion WHERE valor IS NOT NULL"
        ).fetchall()
        return {int(r["actividadId"]) for r in rows}

    def editar_actividad(
        self,
        actividad: ActividadEvaluacion,
        nuevo_nombre: str,
        nuevos_criterios: list[str],
    ) -> bool:
        """Edita nombre y, si no hay notas numéricas, también criterios asignados.

        Devuelve True si los criterios quedaron bloqueados por existir notas guardadas.
        """
        nombre = nuevo_nombre.strip()
        if not nombre:
            raise ValueError("El nombre de la actividad no puede estar vacío.")
        if self.existe_nombre_actividad_en_grupo_y_sda(
            nombre, actividad.grupo, actividad.unidadSda, excluir_id=actividad.id
        ):
            sda_lbl = actividad.unidadSda.replace("SA", "SdA ")
            raise ValueError(f"Ya existe otra actividad llamada '{nombre}' en {actividad.grupo} ({sda_lbl}).")

        tiene_notas = self.actividad_tiene_notas(actividad.id)
        if tiene_notas:
            with self.conn:
                self.conn.execute(
                    "UPDATE actividades_evaluacion SET nombre = ? WHERE id = ?",
                    (nombre, actividad.id),
                )
            return True

        criterios_limpios = list(dict.fromkeys(c.strip() for c in nuevos_criterios if c and c.strip()))
        if not criterios_limpios:
            raise ValueError("Marca al menos un criterio de evaluación.")

        try:
            actuales = [str(c) for c in json.loads(actividad.criteriosCodigosJson or "[]")]
        except Exception:
            actuales = []

        json_codigos = json.dumps(criterios_limpios, ensure_ascii=False)
        descartados = [c for c in actuales if c not in set(criterios_limpios)]
        alumnos_grupo = self.get_alumnos_evaluacion(actividad.grupo)

        with self.conn:
            self.conn.execute(
                "UPDATE actividades_evaluacion SET nombre = ?, criteriosCodigosJson = ? WHERE id = ?",
                (nombre, json_codigos, actividad.id),
            )
            for cod_elim in descartados:
                self.conn.execute(
                    "DELETE FROM notas_evaluacion WHERE actividadId = ? AND criterioCodigo = ? AND valor IS NULL",
                    (actividad.id, cod_elim),
                )
            existentes_rows = self.conn.execute(
                "SELECT LOWER(alumnoNombre) AS al_low, criterioCodigo FROM notas_evaluacion WHERE actividadId = ?",
                (actividad.id,),
            ).fetchall()
            existentes = {(r["al_low"], r["criterioCodigo"]) for r in existentes_rows}
            nuevas_vacias = []
            for al in alumnos_grupo:
                for cod in criterios_limpios:
                    if (al.nombreCompleto.lower(), cod) not in existentes:
                        nuevas_vacias.append(
                            (
                                al.nombreCompleto,
                                actividad.id,
                                actividad.area,
                                actividad.curso,
                                actividad.grupo,
                                actividad.unidadSda,
                                cod,
                                None,
                            )
                        )
            if nuevas_vacias:
                self.conn.executemany(
                    """
                    INSERT INTO notas_evaluacion (alumnoNombre, actividadId, area, curso, grupo, unidadSda, criterioCodigo, valor)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    nuevas_vacias,
                )
        return False

    def eliminar_actividad(self, actividad_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM notas_evaluacion WHERE actividadId = ?", (actividad_id,))
            self.conn.execute("DELETE FROM actividades_evaluacion WHERE id = ?", (actividad_id,))

    def deduplicar_notas(self) -> None:
        with self.conn:
            self._deduplicar_notas_en_conexion()

    def _deduplicar_notas_en_conexion(self) -> None:
        self.conn.execute(
            """
            DELETE FROM notas_evaluacion
            WHERE id NOT IN (
                SELECT MAX(id)
                FROM notas_evaluacion
                GROUP BY LOWER(alumnoNombre), actividadId, criterioCodigo
            )
            """
        )

    def guardar_calificaciones_alumno(
        self, alumno_nombre: str, actividad: ActividadEvaluacion, nuevas_notas: dict[str, Optional[float]]
    ) -> None:
        with self.conn:
            self._guardar_calificaciones_alumno_en_conexion(alumno_nombre, actividad, nuevas_notas)

    def importar_notas_actividad_batch(
        self, actividad: ActividadEvaluacion, notas_por_alumno: dict[str, dict[str, Optional[float]]]
    ) -> None:
        with self.conn:
            for alumno_nombre, mapa_notas in notas_por_alumno.items():
                self._guardar_calificaciones_alumno_en_conexion(alumno_nombre, actividad, mapa_notas)

    def _guardar_calificaciones_alumno_en_conexion(
        self, alumno_nombre: str, actividad: ActividadEvaluacion, nuevas_notas: dict[str, Optional[float]]
    ) -> None:
        for criterio, valor in nuevas_notas.items():
            self.conn.execute(
                """
                DELETE FROM notas_evaluacion
                WHERE LOWER(alumnoNombre) = LOWER(?) AND actividadId = ? AND criterioCodigo = ?
                """,
                (alumno_nombre, actividad.id, criterio),
            )
            if valor is not None:
                self.conn.execute(
                    """
                    INSERT INTO notas_evaluacion (alumnoNombre, actividadId, area, curso, grupo, unidadSda, criterioCodigo, valor)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (alumno_nombre, actividad.id, actividad.area, actividad.curso, actividad.grupo, actividad.unidadSda, criterio, valor),
                )

    @staticmethod
    def _clave_competencia(criterio: CriterioEvaluacion) -> str:
        comp = (criterio.competencia or "").strip()
        if comp:
            return comp
        ce = (criterio.ceNumero or "").strip()
        if ce:
            return ce
        cod = (criterio.codigo or "").strip()
        if "." in cod:
            pref = cod.split(".", 1)[0].strip()
            if pref:
                return pref
        return cod

    def calcular_filas_globales(
        self, alumnos: list[Alumno], criterios: list[CriterioEvaluacion], notas: list[NotaEvaluacion]
    ) -> list[FilaAlumnoGlobal]:
        filas: list[FilaAlumnoGlobal] = []
        for al in alumnos:
            al_low = al.nombreCompleto.lower()
            medias_crit: dict[str, float] = {}
            grupos_comp: dict[str, list[float]] = {}
            for c in criterios:
                c_area_low = (c.area or "").strip().lower()
                vals = [
                    float(n.valor)
                    for n in notas
                    if n.alumnoNombre.lower() == al_low
                    and n.criterioCodigo == c.codigo
                    and n.valor is not None
                    and (not c_area_low or not (n.area or "").strip() or (n.area or "").strip().lower() == c_area_low)
                ]
                if vals:
                    media_c = sum(vals) / len(vals)
                    medias_crit[c.codigo] = media_c
                    clave_comp = self._clave_competencia(c)
                    grupos_comp.setdefault(clave_comp, []).append(media_c)
            if grupos_comp:
                medias_comp = [sum(vs) / len(vs) for vs in grupos_comp.values() if vs]
                media_global = (sum(medias_comp) / len(medias_comp)) if medias_comp else None
            else:
                media_global = None
            filas.append(FilaAlumnoGlobal(alumno=al, mediasCriterios=medias_crit, mediaGlobal=media_global))
        return filas

    # ------------------------------------------------------------------
    # RESTAURACIÓN COMPLETA DESDE COPIA JSON
    # ------------------------------------------------------------------

    def restaurar_base_de_datos_completa(
        self,
        alumnos: list[Alumno],
        companeros: list[CompaneroCen],
        slots: list[HorarioSlot],
        diarios: list[DiarioClase],
        conductas: list[RegistroConducta],
        actividades: list[ActividadEvaluacion],
        notas: list[NotaEvaluacion],
        configs: list[ConfiguracionApp],
    ) -> None:
        with self.conn:
            for tbl in (
                "horario_semanal",
                "diario_clases",
                "alumnos",
                "companeros_cen",
                "registro_conducta",
                "actividades_evaluacion",
                "notas_evaluacion",
                "configuracion_app",
            ):
                self.conn.execute(f"DELETE FROM {tbl}")

            if configs:
                self.conn.executemany(
                    "INSERT OR REPLACE INTO configuracion_app (clave, valor) VALUES (?, ?)",
                    [(c.clave, c.valor) for c in configs],
                )
            if alumnos:
                self._insert_alumnos(alumnos, preserve_ids=True)
            if companeros:
                self._insert_companeros(companeros, preserve_ids=True)
            if slots:
                self._insert_slots(slots, preserve_ids=True)
            if diarios:
                self._insert_diarios(diarios, preserve_ids=True)
            if conductas:
                self._insert_conductas(conductas, preserve_ids=True)
            if actividades:
                self._insert_actividades(actividades, preserve_ids=True)
            if notas:
                self._insert_notas(notas, preserve_ids=True)
                self._deduplicar_notas_en_conexion()

        self.asegurar_criterios_precargados()

    # ------------------------------------------------------------------
    # HELPERS PRIVADOS
    # ------------------------------------------------------------------

    def _insert_alumnos(self, alumnos: list[Alumno], preserve_ids: bool = False) -> None:
        if preserve_ids:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO alumnos
                (id, nie, nombreCompleto, primerApellido, segundoApellido, nombre, curso, unidad, unidadNormalizada, telefonoUrgencia, email)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        a.id if a.id > 0 else None,
                        a.nie, a.nombreCompleto, a.primerApellido, a.segundoApellido,
                        a.nombre, a.curso, a.unidad, a.unidadNormalizada, a.telefonoUrgencia, a.email,
                    )
                    for a in alumnos
                ],
            )
        else:
            self.conn.executemany(
                """
                INSERT INTO alumnos
                (nie, nombreCompleto, primerApellido, segundoApellido, nombre, curso, unidad, unidadNormalizada, telefonoUrgencia, email)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        a.nie, a.nombreCompleto, a.primerApellido, a.segundoApellido,
                        a.nombre, a.curso, a.unidad, a.unidadNormalizada, a.telefonoUrgencia, a.email,
                    )
                    for a in alumnos
                ],
            )

    def _insert_companeros(self, companeros: list[CompaneroCen], preserve_ids: bool = False) -> None:
        if preserve_ids:
            self.conn.executemany(
                "INSERT OR REPLACE INTO companeros_cen (id, nombre, email) VALUES (?, ?, ?)",
                [(c.id if c.id > 0 else None, c.nombre, c.email) for c in companeros],
            )
        else:
            self.conn.executemany(
                "INSERT INTO companeros_cen (nombre, email) VALUES (?, ?)",
                [(c.nombre, c.email) for c in companeros],
            )

    def _insert_slots(self, slots: list[HorarioSlot], preserve_ids: bool = False) -> None:
        if preserve_ids:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO horario_semanal
                (id, docente, diaSemana, horaInicio, horaFin, grupo, asignatura, aula, colorHex)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (s.id if s.id > 0 else None, s.docente, s.diaSemana, s.horaInicio, s.horaFin, s.grupo, s.asignatura, s.aula, s.colorHex)
                    for s in slots
                ],
            )
        else:
            self.conn.executemany(
                """
                INSERT INTO horario_semanal
                (docente, diaSemana, horaInicio, horaFin, grupo, asignatura, aula, colorHex)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (s.docente, s.diaSemana, s.horaInicio, s.horaFin, s.grupo, s.asignatura, s.aula, s.colorHex)
                    for s in slots
                ],
            )

    def _insert_diarios(self, diarios: list[DiarioClase], preserve_ids: bool = False) -> None:
        if preserve_ids:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO diario_clases
                (id, fecha, fechaVisible, hora, grupo, actividad, observaciones, completada, llaveUnica, orden)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (d.id if d.id > 0 else None, d.fecha, d.fechaVisible, d.hora, d.grupo, d.actividad, d.observaciones, 1 if d.completada else 0, d.llaveUnica, d.orden)
                    for d in diarios
                ],
            )
        else:
            self.conn.executemany(
                """
                INSERT INTO diario_clases
                (fecha, fechaVisible, hora, grupo, actividad, observaciones, completada, llaveUnica, orden)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (d.fecha, d.fechaVisible, d.hora, d.grupo, d.actividad, d.observaciones, 1 if d.completada else 0, d.llaveUnica, d.orden)
                    for d in diarios
                ],
            )

    def _insert_conductas(self, conductas: list[RegistroConducta], preserve_ids: bool = False) -> None:
        if preserve_ids:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO registro_conducta
                (id, alumnoId, fecha, hora, tipo, observacion, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (c.id if c.id > 0 else None, c.alumnoId, c.fecha, c.hora, c.tipo, c.observacion, c.timestamp)
                    for c in conductas
                ],
            )
        else:
            self.conn.executemany(
                """
                INSERT INTO registro_conducta
                (alumnoId, fecha, hora, tipo, observacion, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [(c.alumnoId, c.fecha, c.hora, c.tipo, c.observacion, c.timestamp) for c in conductas],
            )

    def _insert_actividades(self, actividades: list[ActividadEvaluacion], preserve_ids: bool = False) -> None:
        if preserve_ids:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO actividades_evaluacion
                (id, nombre, area, curso, grupo, unidadSda, criteriosCodigosJson, fechaCreacion)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (a.id if a.id > 0 else None, a.nombre, a.area, a.curso, a.grupo, a.unidadSda, a.criteriosCodigosJson, a.fechaCreacion)
                    for a in actividades
                ],
            )
        else:
            self.conn.executemany(
                """
                INSERT INTO actividades_evaluacion
                (nombre, area, curso, grupo, unidadSda, criteriosCodigosJson, fechaCreacion)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [(a.nombre, a.area, a.curso, a.grupo, a.unidadSda, a.criteriosCodigosJson, a.fechaCreacion) for a in actividades],
            )

    def _insert_notas(self, notas: list[NotaEvaluacion], preserve_ids: bool = False) -> None:
        if preserve_ids:
            self.conn.executemany(
                """
                INSERT OR REPLACE INTO notas_evaluacion
                (id, alumnoNombre, actividadId, area, curso, grupo, unidadSda, criterioCodigo, valor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (n.id if n.id > 0 else None, n.alumnoNombre, n.actividadId, n.area, n.curso, n.grupo, n.unidadSda, n.criterioCodigo, n.valor)
                    for n in notas
                ],
            )
        else:
            self.conn.executemany(
                """
                INSERT INTO notas_evaluacion
                (alumnoNombre, actividadId, area, curso, grupo, unidadSda, criterioCodigo, valor)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [(n.alumnoNombre, n.actividadId, n.area, n.curso, n.grupo, n.unidadSda, n.criterioCodigo, n.valor) for n in notas],
            )

    @staticmethod
    def _row_to_alumno(r: sqlite3.Row) -> Alumno:
        return Alumno(
            id=int(r["id"]),
            nie=r["nie"],
            nombreCompleto=r["nombreCompleto"],
            primerApellido=r["primerApellido"],
            segundoApellido=r["segundoApellido"],
            nombre=r["nombre"],
            curso=r["curso"],
            unidad=r["unidad"],
            unidadNormalizada=r["unidadNormalizada"],
            telefonoUrgencia=r["telefonoUrgencia"],
            email=r["email"],
        )

    @staticmethod
    def _row_to_companero(r: sqlite3.Row) -> CompaneroCen:
        return CompaneroCen(id=int(r["id"]), nombre=r["nombre"], email=r["email"])

    @staticmethod
    def _row_to_slot(r: sqlite3.Row) -> HorarioSlot:
        return HorarioSlot(
            id=int(r["id"]),
            docente=r["docente"],
            diaSemana=int(r["diaSemana"]),
            horaInicio=r["horaInicio"],
            horaFin=r["horaFin"],
            grupo=r["grupo"],
            asignatura=r["asignatura"],
            aula=r["aula"],
            colorHex=r["colorHex"],
        )

    @staticmethod
    def _row_to_diario(r: sqlite3.Row) -> DiarioClase:
        return DiarioClase(
            id=int(r["id"]),
            fecha=r["fecha"],
            fechaVisible=r["fechaVisible"],
            hora=r["hora"],
            grupo=r["grupo"],
            actividad=r["actividad"],
            observaciones=r["observaciones"],
            completada=bool(r["completada"]),
            llaveUnica=r["llaveUnica"],
            orden=int(r["orden"]),
        )

    @staticmethod
    def _row_to_conducta(r: sqlite3.Row) -> RegistroConducta:
        return RegistroConducta(
            id=int(r["id"]),
            alumnoId=int(r["alumnoId"]),
            fecha=r["fecha"],
            hora=r["hora"],
            tipo=r["tipo"],
            observacion=r["observacion"],
            timestamp=int(r["timestamp"]),
        )

    @staticmethod
    def _row_to_criterio(r: sqlite3.Row) -> CriterioEvaluacion:
        return CriterioEvaluacion(
            id=int(r["id"]),
            area=r["area"],
            ciclo=r["ciclo"],
            curso=r["curso"],
            ceNumero=r["ceNumero"],
            codigo=r["codigo"],
            descripcion=r["descripcion"],
            saberesBasicos=r["saberesBasicos"],
            competencia=r["competencia"],
        )

    @staticmethod
    def _row_to_actividad(r: sqlite3.Row) -> ActividadEvaluacion:
        return ActividadEvaluacion(
            id=int(r["id"]),
            nombre=r["nombre"],
            area=r["area"],
            curso=r["curso"],
            grupo=r["grupo"],
            unidadSda=r["unidadSda"],
            criteriosCodigosJson=r["criteriosCodigosJson"],
            fechaCreacion=int(r["fechaCreacion"]),
        )

    @staticmethod
    def _row_to_nota(r: sqlite3.Row) -> NotaEvaluacion:
        return NotaEvaluacion(
            id=int(r["id"]),
            alumnoNombre=r["alumnoNombre"],
            actividadId=int(r["actividadId"]),
            area=r["area"],
            curso=r["curso"],
            grupo=r["grupo"],
            unidadSda=r["unidadSda"],
            criterioCodigo=r["criterioCodigo"],
            valor=float(r["valor"]) if r["valor"] is not None else None,
        )
