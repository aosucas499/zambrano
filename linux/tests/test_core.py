from __future__ import annotations

import json
import sys
import tempfile
import unittest
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

LINUX_ROOT = Path(__file__).resolve().parent.parent
if str(LINUX_ROOT) not in sys.path:
    sys.path.insert(0, str(LINUX_ROOT))

from cuaderno_zambrano import backup_manager, csv_parser, exporters, seneca_assistant, seneca_bridge, seneca_csv_importer
from cuaderno_zambrano.database import DatabaseManager
from cuaderno_zambrano.models import ActividadEvaluacion, Alumno, CriterioEvaluacion, NotaEvaluacion
from cuaderno_zambrano.seneca_assistant import FormatoNotaSeneca
from cuaderno_zambrano.seneca_bridge import SenecaBridgeServer


class CoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test.db"
        self.db = DatabaseManager(self.db_path)

    def tearDown(self) -> None:
        self.db.close()
        self.tmp_dir.cleanup()

    def test_criterios_oficiales_precargados(self) -> None:
        count = self.db.asegurar_criterios_precargados()
        self.assertGreater(count, 500)
        areas = self.db.get_areas_disponibles("")
        self.assertIn("Lengua", areas)
        self.assertIn("Matemáticas", areas)
        criterios_mate_3 = self.db.get_criterios_filtrados("Matemáticas", "3ºA")
        self.assertTrue(len(criterios_mate_3) > 0)
        self.assertTrue(all(c.area == "Matemáticas" and "3" in c.curso for c in criterios_mate_3))

    def test_android_json_backup_roundtrip_exacto(self) -> None:
        android_backup = {
            "version": 1,
            "app": "Cuaderno de Zambrano",
            "fechaExportacion": "2026-11-10T18:30:00",
            "alumnos": [
                {
                    "id": 42,
                    "nie": "998877",
                    "nombreCompleto": "García López, Lucía",
                    "primerApellido": "García",
                    "segundoApellido": "López",
                    "nombre": "Lucía",
                    "curso": "3º Educación Primaria",
                    "unidad": "3ºA",
                    "unidadNormalizada": "3A",
                    "telefonoUrgencia": "611223344",
                    "email": "lucia@g.educaand.es",
                }
            ],
            "companeros": [
                {"id": 7, "nombre": "Pérez Ruiz, Ana", "email": "aperez@g.educaand.es"}
            ],
            "horario": [
                {
                    "id": 15,
                    "docente": "Ana Pérez",
                    "diaSemana": 1,
                    "horaInicio": "09:00",
                    "horaFin": "10:00",
                    "grupo": "3ºA",
                    "asignatura": "Matemáticas",
                    "aula": "Aula 3A",
                    "colorHex": "#1E88E5",
                }
            ],
            "diario": [
                {
                    "id": 90,
                    "fecha": "2026-11-09",
                    "fechaVisible": "09/11/2026",
                    "hora": "09:00 - 10:00",
                    "grupo": "3ºA - Matemáticas",
                    "actividad": "Multiplicaciones",
                    "observaciones": "Repasar tabla del 7",
                    "completada": True,
                    "llaveUnica": "20261109_0900",
                    "orden": 0,
                }
            ],
            "conducta": [
                {
                    "id": 31,
                    "alumnoId": 42,
                    "fecha": "2026-11-09",
                    "hora": "09:30",
                    "tipo": "POSITIVO",
                    "observacion": "Ayuda a compañeros",
                    "timestamp": 1762700000000,
                }
            ],
            "actividades": [
                {
                    "id": 12,
                    "nombre": "Control Cálculo",
                    "area": "Matemáticas",
                    "curso": "3º",
                    "grupo": "3ºA",
                    "unidadSda": "SA1",
                    "criteriosCodigosJson": '["1.1.a","2.1.a"]',
                    "fechaCreacion": 1762700000000,
                }
            ],
            "notas": [
                {
                    "id": 501,
                    "alumnoNombre": "García López, Lucía",
                    "actividadId": 12,
                    "area": "Matemáticas",
                    "curso": "3º",
                    "grupo": "3ºA",
                    "unidadSda": "SA1",
                    "criterioCodigo": "1.1.a",
                    "valor": 8.5,
                },
                {
                    "id": 502,
                    "alumnoNombre": "García López, Lucía",
                    "actividadId": 12,
                    "area": "Matemáticas",
                    "curso": "3º",
                    "grupo": "3ºA",
                    "unidadSda": "SA1",
                    "criterioCodigo": "2.1.a",
                },
            ],
            "configuracion": [
                {"clave": "docente_activo", "valor": "Ana Pérez"},
                {"clave": "unidades_areas_asignadas", "valor": '{"3ºA":["Matemáticas","Lengua"]}'},
                {"clave": "bd_inicializada", "valor": "true"},
            ],
        }

        in_file = Path(self.tmp_dir.name) / "android_in.json"
        in_file.write_text(json.dumps(android_backup, ensure_ascii=False), encoding="utf-8")

        res_in = backup_manager.restaurar_copia_seguridad(self.db, in_file)
        self.assertEqual(res_in.alumnos, 1)
        self.assertEqual(res_in.actividades, 1)
        self.assertEqual(res_in.notas, 2)
        self.assertEqual(self.db.get_docente_activo(), "Ana Pérez")
        self.assertEqual(self.db.get_areas_disponibles("3ºA"), ["Lengua", "Matemáticas"])

        # Modificar una nota y añadir una carita en Linux
        act = self.db.get_todas_actividades_directo()[0]
        self.db.guardar_calificaciones_alumno("García López, Lucía", act, {"1.1.a": 9.0, "2.1.a": 7.0})
        self.db.agregar_registro_conducta(42, "2026-11-10", "10:15", "OBSERVACION", "Excelente progreso")

        out_file = Path(self.tmp_dir.name) / "linux_out.json"
        res_out = backup_manager.exportar_copia_seguridad(self.db, out_file)
        self.assertEqual(res_out.conductas, 2)

        exported = json.loads(out_file.read_text(encoding="utf-8"))
        self.assertEqual(exported["version"], 1)
        self.assertEqual(exported["app"], "Cuaderno de Zambrano")
        self.assertEqual(exported["alumnos"][0]["id"], 42)
        self.assertEqual(exported["actividades"][0]["id"], 12)
        notas_map = {n["criterioCodigo"]: n.get("valor") for n in exported["notas"]}
        self.assertEqual(notas_map["1.1.a"], 9.0)
        self.assertEqual(notas_map["2.1.a"], 7.0)

    def test_fet_merging_y_seneca_iso8859_15(self) -> None:
        fet_csv = (
            "Activity Id,Day,Hour,Students Sets,Subject,Teachers,Room\n"
            "1,D1,09:00-09:30,3ºA,Matemáticas,Profe Uno+Profe Dos,Aula 3\n"
            "2,D1,09:30-10:00,3ºA,Matemáticas,Profe Uno,Aula 3\n"
            "3,D2,10:00-10:30,4ºB,Inglés,Profe Dos,Aula 4\n"
        ).encode("iso-8859-15")

        teachers = csv_parser.extract_all_teachers(fet_csv)
        self.assertEqual(teachers, ["Profe Dos", "Profe Uno"])

        slots = csv_parser.parse_fet_horario(fet_csv, "Profe Uno")
        self.assertEqual(len(slots), 1)
        self.assertEqual(slots[0].horaInicio, "09:00")
        self.assertEqual(slots[0].horaFin, "10:00")
        self.assertEqual(slots[0].grupo, "3ºA")

        seneca_csv = (
            "Alumno/a;Unidad;Curso;Nº Id. Escolar\n"
            "Muñoz Pérez, Sofía;3ºA;3º Primaria;12345\n"
            "Álvarez Gómez, Mateo;4ºB;4º Primaria;67890\n"
        ).encode("iso-8859-15")

        unidades = csv_parser.extraer_unidades_disponibles(seneca_csv)
        self.assertEqual(unidades, ["3ºA", "4ºB"])
        alumnos = csv_parser.parse_seneca_alumnos(seneca_csv, {"3ºA"})
        self.assertEqual(len(alumnos), 1)
        self.assertEqual(alumnos[0].nombre, "Sofía")
        self.assertEqual(alumnos[0].primerApellido, "Muñoz")

    def test_calculo_medias_globales_y_exportacion_seneca(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        self.assertEqual(len(alumnos), 10)
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        self.assertTrue(len(criterios) >= 2)

        act = ActividadEvaluacion(
            nombre="Lectura Exprés",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([criterios[0].codigo, criterios[1].codigo]),
        )
        act_id = self.db.crear_actividad(act, [criterios[0].codigo, criterios[1].codigo], alumnos)
        act.id = act_id

        al = alumnos[0]
        self.db.guardar_calificaciones_alumno(
            al.nombreCompleto, act, {criterios[0].codigo: 8.0, criterios[1].codigo: 6.0}
        )
        notas = self.db.get_todas_notas_directo()
        filas = self.db.calcular_filas_globales(alumnos, criterios, notas)
        fila_al = next(f for f in filas if f.alumno.id == al.id)
        self.assertAlmostEqual(fila_al.mediasCriterios[criterios[0].codigo], 8.0)
        self.assertAlmostEqual(fila_al.mediasCriterios[criterios[1].codigo], 6.0)
        self.assertAlmostEqual(fila_al.mediaGlobal or 0.0, 7.0)

        tsv, csv_txt = exporters.construir_datos_seneca_sda(alumnos, [act], notas)
        self.assertIn("Lectura Exprés", tsv)
        self.assertIn("8.0 · 6.0", tsv)
        self.assertTrue(csv_txt.startswith("\uFEFF"))

    def test_media_global_por_competencias_y_aislamiento_area(self) -> None:
        al = Alumno(
            id=99,
            nombreCompleto="López Ruiz, Ana",
            primerApellido="López",
            segundoApellido="Ruiz",
            nombre="Ana",
            unidad="5ºA",
            unidadNormalizada="5A",
        )
        criterios_ing = [
            CriterioEvaluacion(area="Inglés", curso="5º", ceNumero="1", codigo="1.1.a", competencia="1"),
            CriterioEvaluacion(area="Inglés", curso="5º", ceNumero="2", codigo="2.1.a", competencia=""),
            CriterioEvaluacion(area="Inglés", curso="5º", ceNumero="", codigo="2.2.a", competencia=""),
            CriterioEvaluacion(area="Inglés", curso="5º", ceNumero="2", codigo="2.3.a", competencia="2"),
            # Competencia 3 sin notas: no debe contar en el denominador
            CriterioEvaluacion(area="Inglés", curso="5º", ceNumero="3", codigo="3.1.a", competencia="3"),
        ]
        notas = [
            # CE 1 -> 1.1.a tiene dos notas (8 y 10 -> media 9.0)
            NotaEvaluacion(alumnoNombre=al.nombreCompleto, actividadId=1, area="Inglés", curso="5º", grupo="5ºA", unidadSda="SA1", criterioCodigo="1.1.a", valor=8.0),
            NotaEvaluacion(alumnoNombre=al.nombreCompleto, actividadId=2, area="Inglés", curso="5º", grupo="5ºA", unidadSda="SA2", criterioCodigo="1.1.a", valor=10.0),
            # Nota de OTRA área con el mismo código 1.1.a: debe ignorarse
            NotaEvaluacion(alumnoNombre=al.nombreCompleto, actividadId=3, area="Matemáticas", curso="5º", grupo="5ºA", unidadSda="SA1", criterioCodigo="1.1.a", valor=1.0),
            # CE 2 -> tres criterios de 3.0 -> media CE2 = 3.0
            NotaEvaluacion(alumnoNombre=al.nombreCompleto, actividadId=1, area="Inglés", curso="5º", grupo="5ºA", unidadSda="SA1", criterioCodigo="2.1.a", valor=3.0),
            NotaEvaluacion(alumnoNombre=al.nombreCompleto, actividadId=1, area="Inglés", curso="5º", grupo="5ºA", unidadSda="SA1", criterioCodigo="2.2.a", valor=3.0),
            NotaEvaluacion(alumnoNombre=al.nombreCompleto, actividadId=1, area="Inglés", curso="5º", grupo="5ºA", unidadSda="SA1", criterioCodigo="2.3.a", valor=3.0),
        ]
        filas = self.db.calcular_filas_globales([al], criterios_ing, notas)
        fila = filas[0]
        # CE1 = 9.0, CE2 = 3.0 -> media global = (9 + 3) / 2 = 6.0 (NO (9+3+3+3)/4 = 4.5)
        self.assertAlmostEqual(fila.mediasCriterios["1.1.a"], 9.0)
        self.assertAlmostEqual(fila.mediaGlobal or 0.0, 6.0)

        # Sin notas -> None
        filas_vacio = self.db.calcular_filas_globales([al], criterios_ing, [])
        self.assertIsNone(filas_vacio[0].mediaGlobal)

    def test_sincronizacion_diario_y_whatsapp(self) -> None:
        self.db.inicializar_si_vacio()
        doc = self.db.get_docente_activo()
        lunes = date(2026, 11, 23)  # Lunes
        self.assertTrue(self.db.sincronizar_dia_lectivo(lunes, doc))
        # Segunda sincronización no duplica clases
        self.db.sincronizar_dia_lectivo(lunes, doc)
        clases = self.db.get_clases_por_fecha(lunes.isoformat())
        self.assertEqual(len(clases), 4)

        wsp = exporters.formatear_texto_whatsapp("23/11/2026", clases)
        self.assertIn("PROGRAMACIÓN DOCENTE - 23/11/2026", wsp)
        self.assertIn("Cuaderno de Zambrano", wsp)

    def test_reemplazar_y_borrar_notas_sin_duplicar(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        cod1, cod2 = criterios[0].codigo, criterios[1].codigo

        act = ActividadEvaluacion(
            nombre="Taller de Lectura",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([cod1, cod2]),
        )
        act.id = self.db.crear_actividad(act, [cod1, cod2], alumnos)
        al = alumnos[0]

        # Primera calificación
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act, {cod1: 8.0, cod2: 7.0})
        # Reemplazar primera y borrar segunda (None)
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act, {cod1: 9.5, cod2: None})

        notas_al = [
            n for n in self.db.get_todas_notas_directo()
            if n.alumnoNombre.lower() == al.nombreCompleto.lower() and n.actividadId == act.id
        ]
        self.assertEqual(len(notas_al), 1)
        self.assertEqual(notas_al[0].criterioCodigo, cod1)
        self.assertEqual(notas_al[0].valor, 9.5)

        tsv, _ = exporters.construir_datos_seneca_sda(alumnos, [act], self.db.get_todas_notas_directo())
        self.assertIn(f"{al.nombre_seneca}\t9.5", tsv)
        self.assertNotIn("8.0", tsv)
        self.assertNotIn("7.0", tsv)

        # Borrar también la restante
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act, {cod1: None, cod2: None})
        notas_al_vacio = [
            n for n in self.db.get_todas_notas_directo()
            if n.alumnoNombre.lower() == al.nombreCompleto.lower() and n.actividadId == act.id
        ]
        self.assertEqual(len(notas_al_vacio), 0)
        tsv_vacio, _ = exporters.construir_datos_seneca_sda(alumnos, [act], self.db.get_todas_notas_directo())
        self.assertIn(f"{al.nombre_seneca}\t—", tsv_vacio)

    def test_deduplicar_notas_al_restaurar_copia_legacy(self) -> None:
        legacy_backup = {
            "version": 1,
            "app": "Cuaderno de Zambrano",
            "fechaExportacion": "2026-12-01T10:00:00",
            "alumnos": [
                {
                    "id": 1,
                    "nie": "111",
                    "nombreCompleto": "Ruiz Díaz, Mario",
                    "primerApellido": "Ruiz",
                    "segundoApellido": "Díaz",
                    "nombre": "Mario",
                    "curso": "3º Primaria",
                    "unidad": "3ºA",
                    "unidadNormalizada": "3A",
                    "telefonoUrgencia": "",
                    "email": "",
                }
            ],
            "companeros": [],
            "horario": [],
            "diario": [],
            "conducta": [],
            "actividades": [
                {
                    "id": 10,
                    "nombre": "Control 1",
                    "area": "Matemáticas",
                    "curso": "3º",
                    "grupo": "3ºA",
                    "unidadSda": "SA1",
                    "criteriosCodigosJson": '["1.1.a","1.2.a"]',
                    "fechaCreacion": 1762700000000,
                }
            ],
            "notas": [
                {"id": 1, "alumnoNombre": "Ruiz Díaz, Mario", "actividadId": 10, "area": "Matemáticas", "curso": "3º", "grupo": "3ºA", "unidadSda": "SA1", "criterioCodigo": "1.1.a", "valor": 6.0},
                {"id": 2, "alumnoNombre": "Ruiz Díaz, Mario", "actividadId": 10, "area": "Matemáticas", "curso": "3º", "grupo": "3ºA", "unidadSda": "SA1", "criterioCodigo": "1.1.a", "valor": 9.0},
                {"id": 3, "alumnoNombre": "Ruiz Díaz, Mario", "actividadId": 10, "area": "Matemáticas", "curso": "3º", "grupo": "3ºA", "unidadSda": "SA1", "criterioCodigo": "1.2.a", "valor": 5.0},
                {"id": 4, "alumnoNombre": "Ruiz Díaz, Mario", "actividadId": 10, "area": "Matemáticas", "curso": "3º", "grupo": "3ºA", "unidadSda": "SA1", "criterioCodigo": "1.2.a", "valor": None},
            ],
            "configuracion": [{"clave": "bd_inicializada", "valor": "true"}],
        }
        in_file = Path(self.tmp_dir.name) / "legacy.json"
        in_file.write_text(json.dumps(legacy_backup, ensure_ascii=False), encoding="utf-8")

        backup_manager.restaurar_copia_seguridad(self.db, in_file)
        notas = self.db.get_todas_notas_directo()
        self.assertEqual(len(notas), 2)
        por_criterio = {n.criterioCodigo: n for n in notas}
        self.assertEqual(por_criterio["1.1.a"].id, 2)
        self.assertEqual(por_criterio["1.1.a"].valor, 9.0)
        self.assertEqual(por_criterio["1.2.a"].id, 4)
        self.assertIsNone(por_criterio["1.2.a"].valor)

    def test_asistente_web_seneca_formato_y_script(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        cod1, cod2 = criterios[0].codigo, criterios[1].codigo

        act = ActividadEvaluacion(
            nombre="Exposición Oral",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([cod1, cod2]),
        )
        act.id = self.db.crear_actividad(act, [cod1, cod2], alumnos)
        al = alumnos[0]
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act, {cod1: 8.5, cod2: 6.4})
        notas = self.db.get_todas_notas_directo()

        filas_coma = seneca_assistant.construir_filas_volcado(
            alumnos, act, [cod1, cod2], notas, FormatoNotaSeneca.COMA
        )
        fila_al = next(f for f in filas_coma if f.alumno.id == al.id)
        self.assertEqual(fila_al.notas_por_criterio[cod1], "8,5")
        self.assertEqual(fila_al.notas_por_criterio[cod2], "6,4")

        filas_entero = seneca_assistant.construir_filas_volcado(
            alumnos, act, [cod1, cod2], notas, FormatoNotaSeneca.ENTERO
        )
        fila_ent = next(f for f in filas_entero if f.alumno.id == al.id)
        self.assertEqual(fila_ent.notas_por_criterio[cod1], "8")
        self.assertEqual(fila_ent.notas_por_criterio[cod2], "6")

        col_txt = seneca_assistant.construir_texto_columna_criterio(filas_coma, cod1, [cod1, cod2])
        self.assertIn(f"{al.nombre_seneca}\t8,5", col_txt)

        js = seneca_assistant.generar_script_volcado(
            filas=filas_coma,
            actividad_nombre=act.nombre,
            criterio_seleccionado=cod1,
            criterios_actividad=[cod1, cod2],
            columna_indice=1,
            mostrar_toast_en_pagina=True,
        )
        self.assertIn("8,5", js)
        self.assertIn(al.nombre_seneca, js)

        parsed = seneca_assistant.parsear_resultado_volcado(
            '{"ok": true, "totalConNota": 1, "rellenados": 1, "sinNotaLocal": 9, "noEncontrados": [], "multiplesColumnas": false, "maxColumnasDetectadas": 1, "filasTablaDetectadas": 10}'
        )
        self.assertTrue(parsed.ok)
        self.assertEqual(parsed.rellenados, 1)
        self.assertEqual(parsed.filas_tabla_detectadas, 10)
        self.assertEqual(seneca_assistant.URL_SENECA_PORTAL, "https://seneca.juntadeandalucia.es")

    def test_puente_local_seneca_y_extension_chrome_firefox(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        cod1 = criterios[0].codigo

        act = ActividadEvaluacion(
            nombre="Lectura Puente",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([cod1]),
        )
        act.id = self.db.crear_actividad(act, [cod1], alumnos)
        al = alumnos[0]
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act, {cod1: 9.2})
        filas = seneca_assistant.construir_filas_volcado(
            alumnos, act, [cod1], self.db.get_todas_notas_directo(), FormatoNotaSeneca.COMA
        )
        payload = seneca_assistant.construir_payload_dict(
            filas=filas,
            actividad_nombre=act.nombre,
            criterio_seleccionado=cod1,
            criterios_actividad=[cod1],
            columna_indice=2,
            mostrar_toast_en_pagina=True,
        )

        srv = SenecaBridgeServer(port=0)
        self.assertTrue(srv.start())
        try:
            srv.update_payload(payload, {"conNota": 1, "formato": "Coma (8,5)"})
            with urllib.request.urlopen(f"{srv.base_url}/status", timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("Access-Control-Allow-Origin"), "*")
                status_data = json.loads(resp.read().decode("utf-8"))
                self.assertTrue(status_data["ok"])
                self.assertEqual(status_data["meta"]["conNota"], 1)

            with urllib.request.urlopen(f"{srv.base_url}/payload.json", timeout=3) as resp:
                self.assertEqual(resp.status, 200)
                payload_data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(payload_data["payload"]["actividadNombre"], "Lectura Puente")
                self.assertEqual(payload_data["payload"]["columnaIndice"], 2)
                al_entry = next(a for a in payload_data["payload"]["alumnos"] if a["nombreSeneca"] == al.nombre_seneca)
                self.assertEqual(al_entry["notas"][cod1], "9,2")
        finally:
            srv.stop()
        self.assertFalse(srv.is_running)

        zip_out = Path(self.tmp_dir.name) / "ext_test.zip"
        seneca_bridge.exportar_extension_zip(zip_out)
        self.assertTrue(zip_out.exists())
        with zipfile.ZipFile(zip_out, "r") as zf:
            names = set(zf.namelist())
            self.assertIn("manifest.json", names)
            self.assertIn("popup.html", names)
            self.assertIn("popup.js", names)
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest["manifest_version"], 3)
            self.assertIn("gecko", manifest["browser_specific_settings"])

    def test_formato_nota_desde_valor_string_y_enum(self) -> None:
        self.assertEqual(FormatoNotaSeneca.desde_valor("COMA"), FormatoNotaSeneca.COMA)
        self.assertEqual(FormatoNotaSeneca.desde_valor("punto"), FormatoNotaSeneca.PUNTO)
        self.assertEqual(FormatoNotaSeneca.desde_valor("ENTERO"), FormatoNotaSeneca.ENTERO)
        self.assertEqual(FormatoNotaSeneca.desde_valor("desconocido"), FormatoNotaSeneca.COMA)
        self.assertEqual(FormatoNotaSeneca.desde_valor(None), FormatoNotaSeneca.COMA)
        self.assertEqual(list(FormatoNotaSeneca)[0], FormatoNotaSeneca.COMA)
        self.assertEqual(FormatoNotaSeneca.desde_valor("COMA").etiqueta, "Coma (8,5)")
        self.assertEqual(FormatoNotaSeneca.desde_valor("PUNTO").etiqueta, "Punto (8.5)")
        self.assertEqual(seneca_assistant.formatear_nota(8.5, "COMA"), "8,5")
        self.assertEqual(seneca_assistant.formatear_nota(8.5, "PUNTO"), "8.5")
        self.assertEqual(seneca_assistant.formatear_nota(8.6, "ENTERO"), "9")

        dlg_src = (Path(__file__).resolve().parent.parent / "cuaderno_zambrano" / "ui" / "seneca_assistant_dialog.py").read_text(encoding="utf-8")
        self.assertIn("self.cmb_columna.setEnabled(True)", dlg_src)
        self.assertNotIn("self.cmb_columna.setEnabled(crit_sel != CRITERIO_TODOS)", dlg_src)
        ext_src = (Path(__file__).resolve().parent.parent / "cuaderno_zambrano" / "assets" / "browser_extension" / "popup.js").read_text(encoding="utf-8")
        self.assertIn('colRow.className = "col-row visible";', ext_src)
        self.assertIn("cfgObj.criteriosActividad", ext_src)
        py_src = (Path(__file__).resolve().parent.parent / "cuaderno_zambrano" / "seneca_assistant.py").read_text(encoding="utf-8")
        self.assertIn("CFG.criterioSeleccionado === '__ALL__' && Array.isArray(CFG.criteriosActividad)", py_src)

    def test_duplicar_actividad_a_otro_grupo_solo_nombre_y_criterios_sin_notas(self) -> None:
        self.db.asegurar_criterios_precargados()
        alumnos_1a = [
            Alumno(
                nombreCompleto="Alonso Pérez, Lucía",
                primerApellido="Alonso",
                segundoApellido="Pérez",
                nombre="Lucía",
                unidad="1ºA",
                unidadNormalizada="1A",
            )
        ]
        alumnos_1b = [
            Alumno(
                nombreCompleto="Bravo Gómez, Mateo",
                primerApellido="Bravo",
                segundoApellido="Gómez",
                nombre="Mateo",
                unidad="1ºB",
                unidadNormalizada="1B",
            )
        ]
        with self.db.conn:
            self.db._insert_alumnos(alumnos_1a + alumnos_1b)
        self.db.guardar_asignaciones_unidades_areas({"1ºA": {"Matemáticas"}, "1ºB": {"Lengua"}})

        codigos = ["1.1.a", "2.1.a"]
        origen = ActividadEvaluacion(
            nombre="Cálculo Mental 1",
            area="Matemáticas",
            curso="1º",
            grupo="1ºA",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps(codigos),
        )
        origen.id = self.db.crear_actividad(origen, codigos, self.db.get_alumnos_evaluacion("1ºA"))
        self.db.guardar_calificaciones_alumno("Alonso Pérez, Lucía", origen, {"1.1.a": 9.5, "2.1.a": 8.0})

        nuevo_id = self.db.duplicar_actividad(origen, "1ºB")
        acts_1b = self.db.get_actividades_sda("SA1", "1ºB", "Matemáticas")
        self.assertEqual(len(acts_1b), 1)
        copia = acts_1b[0]
        self.assertEqual(copia.id, nuevo_id)
        self.assertEqual(copia.nombre, "Cálculo Mental 1")
        self.assertEqual(json.loads(copia.criteriosCodigosJson), codigos)
        self.assertIn("Matemáticas", self.db.get_areas_disponibles("1ºB"))

        # Verificar que no se copian notas numéricas del grupo origen
        notas_copia = [n for n in self.db.get_todas_notas_directo() if n.actividadId == nuevo_id]
        self.assertTrue(all(n.valor is None for n in notas_copia))

    def test_importar_notas_csv_en_actividad_y_validacion_cabeceras(self) -> None:
        self.db.asegurar_criterios_precargados()
        alumnos = [
            Alumno(
                nombreCompleto="García López, Lucía",
                primerApellido="García",
                segundoApellido="López",
                nombre="Lucía",
                unidad="5ºA",
                unidadNormalizada="5A",
            ),
            Alumno(
                nombreCompleto="Martín Ruiz, Hugo",
                primerApellido="Martín",
                segundoApellido="Ruiz",
                nombre="Hugo",
                unidad="5ºA",
                unidadNormalizada="5A",
            ),
        ]
        with self.db.conn:
            self.db._insert_alumnos(alumnos)

        codigos = ["5.1.a", "5.2.a"]
        act = ActividadEvaluacion(
            nombre="Proyecto Ecosistemas",
            area="Cono",
            curso="5º",
            grupo="5ºA",
            unidadSda="SA2",
            criteriosCodigosJson=json.dumps(codigos),
        )
        act.id = self.db.crear_actividad(act, codigos, alumnos)

        # Cabecera incorrecta sin "Apellidos, Nombre" -> error
        res_bad_col = seneca_csv_importer.importar_notas_actividad_csv(
            '"Alumno";"Proyecto Ecosistemas"\n"García López, Lucía";"9,0"'.encode("utf-8"),
            act,
            alumnos,
        )
        self.assertFalse(res_bad_col.ok)
        self.assertIn("Apellidos, Nombre", res_bad_col.mensaje_error)

        # Cabecera incorrecta sin nombre exacto de actividad -> error
        res_bad_act = seneca_csv_importer.importar_notas_actividad_csv(
            '"Apellidos, Nombre";"Otra Actividad"\n"García López, Lucía";"9,0"'.encode("iso-8859-15"),
            act,
            alumnos,
        )
        self.assertFalse(res_bad_act.ok)
        self.assertIn("Proyecto Ecosistemas", res_bad_act.mensaje_error)

        # CSV válido: nota múltiple para Lucía y nota única (aplicada a todos los criterios) para Hugo
        csv_ok = (
            '\uFEFF"Apellidos, Nombre";"Proyecto Ecosistemas"\n'
            '"García López, Lucía";"8.5 · 6.0"\n'
            '"Martín Ruiz, Hugo";"7,5"\n'
            '"No Existe, Nadie";"9.0"\n'
        ).encode("utf-8")

        res_ok = seneca_csv_importer.importar_notas_actividad_csv(csv_ok, act, alumnos)
        self.assertTrue(res_ok.ok)
        self.assertEqual(res_ok.alumnos_actualizados, 2)
        self.assertEqual(res_ok.no_encontrados, ["No Existe, Nadie"])

        self.db.importar_notas_actividad_batch(act, res_ok.notas_por_alumno)
        notas = [n for n in self.db.get_todas_notas_directo() if n.actividadId == act.id and n.valor is not None]
        por_clave = {(n.alumnoNombre, n.criterioCodigo): n.valor for n in notas}
        self.assertEqual(por_clave[("García López, Lucía", "5.1.a")], 8.5)
        self.assertEqual(por_clave[("García López, Lucía", "5.2.a")], 6.0)
        self.assertEqual(por_clave[("Martín Ruiz, Hugo", "5.1.a")], 7.5)
        self.assertEqual(por_clave[("Martín Ruiz, Hugo", "5.2.a")], 7.5)

    def test_crear_actividad_guarda_criterios_sin_json_explicito_y_repara_vacias(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        codigos = ["1.1.a", "2.1.a"]

        # Crear pasando default criteriosCodigosJson='[]' como hace EvaluacionView
        act = ActividadEvaluacion(
            nombre="Comprensión Lectora",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
        )
        act_id = self.db.crear_actividad(act, codigos, alumnos)
        guardada = next(a for a in self.db.get_todas_actividades_directo() if a.id == act_id)
        self.assertEqual(json.loads(guardada.criteriosCodigosJson), codigos)

        # Simular actividad previamente afectada con '[]' en SQLite y notas inicializadas
        with self.db.conn:
            self.db.conn.execute(
                "UPDATE actividades_evaluacion SET criteriosCodigosJson = '[]' WHERE id = ?",
                (act_id,),
            )
        self.db.inicializar_si_vacio()
        reparada = next(a for a in self.db.get_todas_actividades_directo() if a.id == act_id)
        self.assertEqual(json.loads(reparada.criteriosCodigosJson), codigos)

    def test_editar_actividad_sin_notas_y_bloqueo_con_notas(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        cod1, cod2, cod3 = criterios[0].codigo, criterios[1].codigo, criterios[2].codigo

        act = ActividadEvaluacion(
            nombre="Dictado Inicial",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([cod1, cod2]),
        )
        act.id = self.db.crear_actividad(act, [cod1, cod2], alumnos)
        self.assertFalse(self.db.actividad_tiene_notas(act.id))

        # Sin notas numéricas: permite cambiar nombre y criterios
        bloqueado = self.db.editar_actividad(act, "Dictado Evaluable", [cod2, cod3])
        self.assertFalse(bloqueado)
        editada = next(a for a in self.db.get_todas_actividades_directo() if a.id == act.id)
        self.assertEqual(editada.nombre, "Dictado Evaluable")
        self.assertEqual(json.loads(editada.criteriosCodigosJson), [cod2, cod3])

        # Verificar sincronización de filas vacías (se quita cod1 vacío y se añade cod3 vacío)
        codigos_filas = {
            n.criterioCodigo for n in self.db.get_todas_notas_directo() if n.actividadId == act.id
        }
        self.assertEqual(codigos_filas, {cod2, cod3})

        # Poner una nota numérica -> bloquea el cambio de criterios, pero deja renombrar
        self.db.guardar_calificaciones_alumno(alumnos[0].nombreCompleto, editada, {cod2: 8.0})
        self.assertTrue(self.db.actividad_tiene_notas(act.id))

        bloqueado_2 = self.db.editar_actividad(editada, "Dictado Final", [cod1])
        self.assertTrue(bloqueado_2)
        tras_bloqueo = next(a for a in self.db.get_todas_actividades_directo() if a.id == act.id)
        self.assertEqual(tras_bloqueo.nombre, "Dictado Final")
        self.assertEqual(json.loads(tras_bloqueo.criteriosCodigosJson), [cod2, cod3])

    def test_unicidad_nombre_actividad_por_grupo_y_sda(self) -> None:
        self.db.asegurar_criterios_precargados()
        alumnos_1a = [
            Alumno(
                nombreCompleto="López Vera, Ana",
                primerApellido="López",
                segundoApellido="Vera",
                nombre="Ana",
                unidad="1ºA",
                unidadNormalizada="1A",
            )
        ]
        alumnos_1b = [
            Alumno(
                nombreCompleto="Pérez Soler, Leo",
                primerApellido="Pérez",
                segundoApellido="Soler",
                nombre="Leo",
                unidad="1ºB",
                unidadNormalizada="1B",
            )
        ]
        with self.db.conn:
            self.db._insert_alumnos(alumnos_1a + alumnos_1b)

        act1 = ActividadEvaluacion(
            nombre="Control Tema 1",
            area="Lengua",
            curso="1º",
            grupo="1ºA",
            unidadSda="SA1",
            criteriosCodigosJson='["1.1.a"]',
        )
        act1.id = self.db.crear_actividad(act1, ["1.1.a"], alumnos_1a)

        # Mismo grupo + misma SdA + distinto caso/espacios -> falla
        with self.assertRaises(ValueError):
            self.db.crear_actividad(
                ActividadEvaluacion(
                    nombre="  control   tema  1 ",
                    area="Lengua",
                    curso="1º",
                    grupo="1ºA",
                    unidadSda="SA1",
                ),
                ["1.1.a"],
                alumnos_1a,
            )

        # Distinta SdA en el mismo grupo (1ºA en SA2) -> permitido
        act_sa2 = ActividadEvaluacion(
            nombre="Control Tema 1",
            area="Lengua",
            curso="1º",
            grupo="1ºA",
            unidadSda="SA2",
            criteriosCodigosJson='["1.1.a"]',
        )
        act_sa2.id = self.db.crear_actividad(act_sa2, ["1.1.a"], alumnos_1a)
        self.assertGreater(act_sa2.id, 0)

        # Distinto grupo en la misma SdA (1ºB en SA1 al duplicar) -> permitido la primera vez
        dup_1b_id = self.db.duplicar_actividad(act1, "1ºB")
        self.assertGreater(dup_1b_id, 0)

        # Volver a duplicar en 1ºB (donde ya existe en SA1) -> falla
        with self.assertRaises(ValueError):
            self.db.duplicar_actividad(act1, "1ºB")

        # Segunda actividad en 1ºA SA1: editarla al nombre de act1 -> falla, editarla a otro nombre o mantener el suyo -> OK
        act2 = ActividadEvaluacion(
            nombre="Lectura Oral",
            area="Lengua",
            curso="1º",
            grupo="1ºA",
            unidadSda="SA1",
            criteriosCodigosJson='["1.1.a"]',
        )
        act2.id = self.db.crear_actividad(act2, ["1.1.a"], alumnos_1a)
        with self.assertRaises(ValueError):
            self.db.editar_actividad(act2, "control tema 1", ["1.1.a"])
        # Mantener su propio nombre editando criterios sí funciona
        self.assertFalse(self.db.editar_actividad(act2, "Lectura Oral", ["1.1.a", "1.2.a"]))

    def test_copiar_actividad_a_siguiente_sda(self) -> None:
        self.db.asegurar_criterios_precargados()
        alumnos_5a = [
            Alumno(
                nombreCompleto="Gómez Ruiz, Elena",
                primerApellido="Gómez",
                segundoApellido="Ruiz",
                nombre="Elena",
                unidad="5ºA",
                unidadNormalizada="5A",
            )
        ]
        with self.db.conn:
            self.db._insert_alumnos(alumnos_5a)

        self.assertEqual(self.db.calcular_siguiente_sda("SA4"), "SA5")
        self.assertEqual(self.db.calcular_siguiente_sda("SA11"), "SA12")
        self.assertIsNone(self.db.calcular_siguiente_sda("SA12"))

        codigos = ["5.1.a", "5.2.a"]
        act_sa4 = ActividadEvaluacion(
            nombre="Cuaderno Diario",
            area="Inglés",
            curso="5º",
            grupo="5ºA",
            unidadSda="SA4",
            criteriosCodigosJson=json.dumps(codigos),
        )
        act_sa4.id = self.db.crear_actividad(act_sa4, codigos, alumnos_5a)
        self.db.guardar_calificaciones_alumno("Gómez Ruiz, Elena", act_sa4, {"5.1.a": 9.0, "5.2.a": 8.5})

        # Copiar idéntica de SA4 a SA5
        copia_id = self.db.copiar_actividad_a_siguiente_sda(act_sa4)
        acts_sa5 = self.db.get_actividades_sda("SA5", "5ºA", "Inglés")
        self.assertEqual(len(acts_sa5), 1)
        copia = acts_sa5[0]
        self.assertEqual(copia.id, copia_id)
        self.assertEqual(copia.nombre, "Cuaderno Diario")
        self.assertEqual(copia.area, "Inglés")
        self.assertEqual(copia.grupo, "5ºA")
        self.assertEqual(copia.curso, "5º")
        self.assertEqual(copia.unidadSda, "SA5")
        self.assertEqual(json.loads(copia.criteriosCodigosJson), codigos)

        # Sin notas numéricas copiadas
        notas_sa5 = [n for n in self.db.get_todas_notas_directo() if n.actividadId == copia_id]
        self.assertTrue(all(n.valor is None for n in notas_sa5))

        # Repetir misma copia con el mismo nombre -> bloqueado por unicidad en SA5
        with self.assertRaises(ValueError):
            self.db.copiar_actividad_a_siguiente_sda(act_sa4)

        # Permitir copiar cambiando el nombre en confirmación
        copia_ren_id = self.db.copiar_actividad_a_siguiente_sda(act_sa4, "Cuaderno Diario (Repaso)")
        self.assertGreater(copia_ren_id, 0)

        # SA12 no tiene siguiente SdA
        act_sa12 = ActividadEvaluacion(
            nombre="Proyecto Final",
            area="Inglés",
            curso="5º",
            grupo="5ºA",
            unidadSda="SA12",
            criteriosCodigosJson=json.dumps(codigos),
        )
        act_sa12.id = self.db.crear_actividad(act_sa12, codigos, alumnos_5a)
        with self.assertRaises(ValueError):
            self.db.copiar_actividad_a_siguiente_sda(act_sa12)

    def test_filtrar_actividades_por_grupo_area_y_sda(self) -> None:
        acts = [
            ActividadEvaluacion(id=1, nombre="A1", area="Inglés", curso="1º", grupo="1ºA", unidadSda="SA1"),
            ActividadEvaluacion(id=2, nombre="A2", area="Inglés", curso="1º", grupo="1ºA", unidadSda="SA4"),
            ActividadEvaluacion(id=3, nombre="A3", area="Inglés", curso="1º", grupo="1ºB", unidadSda="SA4"),
            ActividadEvaluacion(id=4, nombre="A4", area="Lengua", curso="1º", grupo="1ºA", unidadSda="SA4"),
        ]

        exacto = self.db.filtrar_actividades(acts, " 1ºa ", "inglés", "SA4")
        self.assertEqual([a.id for a in exacto], [2])

        todas_sda = self.db.filtrar_actividades(acts, "1ºA", "Inglés", "Todas")
        self.assertEqual([a.id for a in todas_sda], [1, 2])

        todas_areas = self.db.filtrar_actividades(acts, "1ºA", "", "SA4")
        self.assertEqual([a.id for a in todas_areas], [2, 4])

        todas = self.db.filtrar_actividades(acts, "Todos", "Todas", None)
        self.assertEqual([a.id for a in todas], [1, 2, 3, 4])

    def test_seneca_diagnostico_y_estado_job_volcado(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        cod1 = criterios[0].codigo
        act = ActividadEvaluacion(
            nombre="Cuaderno Click",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([cod1]),
        )
        act.id = self.db.crear_actividad(act, [cod1], alumnos)
        self.db.guardar_calificaciones_alumno(alumnos[0].nombreCompleto, act, {cod1: 8.5})
        filas = seneca_assistant.construir_filas_volcado(
            alumnos, act, [cod1], self.db.get_todas_notas_directo(), FormatoNotaSeneca.COMA
        )

        js_diag = seneca_assistant.generar_script_diagnostico(
            filas=filas,
            actividad_nombre=act.nombre,
            criterio_seleccionado=cod1,
            criterios_actividad=[cod1],
        )
        self.assertIn("diagnoseSenecaDom", js_diag)
        self.assertIn("DIAGNOSE", js_diag)

        js_poll = seneca_assistant.generar_script_estado_volcado()
        self.assertIn("__CZ_SENECA_JOB__", js_poll)

        job_running = seneca_assistant.parsear_estado_job_volcado(
            json.dumps({
                "done": False,
                "processed": 3,
                "total": 10,
                "rellenados": 3,
                "progressText": "Volcando 3/10 alumnos...",
                "result": None,
            })
        )
        self.assertIsNotNone(job_running)
        assert job_running is not None
        self.assertFalse(job_running.done)
        self.assertEqual(job_running.processed, 3)

        job_done_raw = json.dumps({
            "done": True,
            "processed": 10,
            "total": 10,
            "rellenados": 10,
            "progressText": "Completado",
            "result": {
                "ok": True,
                "totalConNota": 10,
                "rellenados": 10,
                "sinNotaLocal": 0,
                "noEncontrados": [],
                "multiplesColumnas": False,
                "maxColumnasDetectadas": 1,
                "filasTablaDetectadas": 10,
                "celdasActivadas": 10,
            },
        })
        job_done = seneca_assistant.parsear_estado_job_volcado(job_done_raw)
        self.assertIsNotNone(job_done)
        assert job_done is not None
        self.assertTrue(job_done.done)
        assert job_done.result is not None
        self.assertEqual(job_done.result.celdas_activadas, 10)

        res_wrapped = seneca_assistant.parsear_resultado_volcado(job_done_raw)
        self.assertTrue(res_wrapped.ok)
        self.assertEqual(res_wrapped.celdas_activadas, 10)

        diag = seneca_assistant.parsear_diagnostico(
            json.dumps({
                "ok": True,
                "url": "https://seneca.juntadeandalucia.es",
                "docsCount": 2,
                "blockedFrames": 0,
                "tablesCount": 2,
                "rowsMatchedStudents": 10,
                "openInputsCount": 0,
                "clickableCellsCount": 10,
                "headersSample": ["alumno", "cuaderno click"],
                "unmatchedSample": [],
                "summaryText": "Detectados 10 alumnos en modo click-para-editar",
            })
        )
        self.assertTrue(diag.ok)
        self.assertEqual(diag.clickable_cells_count, 10)
        self.assertEqual(diag.rows_matched_students, 10)

    def test_seneca_escaneo_columnas_navegacion_y_ficha_individual(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        cod1 = criterios[0].codigo
        act = ActividadEvaluacion(
            nombre="Escucha 1",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([cod1]),
        )
        act.id = self.db.crear_actividad(act, [cod1], alumnos)
        al = alumnos[0]
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act, {cod1: 9.0})
        filas = seneca_assistant.construir_filas_volcado(
            alumnos, act, [cod1], self.db.get_todas_notas_directo(), FormatoNotaSeneca.COMA
        )

        js_scan = seneca_assistant.generar_script_escaneo_columnas(
            filas=filas,
            actividad_nombre=act.nombre,
            criterio_seleccionado=cod1,
            criterios_actividad=[cod1],
        )
        self.assertIn("SCAN_COLUMNS", js_scan)
        self.assertIn("scanSenecaScreen", js_scan)

        js_open = seneca_assistant.generar_script_abrir_alumno(
            filas=filas,
            actividad_nombre=act.nombre,
            criterio_seleccionado=cod1,
            criterios_actividad=[cod1],
            columna_indice=1,
            nombre_alumno_objetivo=al.nombre_seneca,
        )
        self.assertIn("OPEN_STUDENT", js_open)
        self.assertIn(al.nombre_seneca, js_open)

        raw_scan = json.dumps({
            "modoPantalla": seneca_assistant.MODO_NAVEGACION_ALUMNO,
            "alumnosEnTabla": 21,
            "alumnoDetectadoEnFicha": None,
            "columnas": [
                {
                    "indice": 1,
                    "titulo": "Situación de aprendizaje 1 · Escucha 1",
                    "headerNorm": "situacion de aprendizaje 1 escucha 1",
                    "tipo": "NAVEGACION",
                    "coincideSugerido": True,
                }
            ],
        })
        scan = seneca_assistant.parsear_escaneo_pantalla(raw_scan)
        self.assertIsNotNone(scan)
        assert scan is not None
        self.assertEqual(scan.modo_pantalla, seneca_assistant.MODO_NAVEGACION_ALUMNO)
        self.assertEqual(scan.alumnos_en_tabla, 21)
        self.assertEqual(len(scan.columnas), 1)
        self.assertEqual(scan.columnas[0].titulo, "Situación de aprendizaje 1 · Escucha 1")
        self.assertTrue(scan.columnas[0].coincide_sugerido)

        raw_ficha = json.dumps({
            "ok": True,
            "totalConNota": 1,
            "rellenados": 1,
            "sinNotaLocal": 0,
            "noEncontrados": [],
            "multiplesColumnas": False,
            "maxColumnasDetectadas": 1,
            "filasTablaDetectadas": 1,
            "celdasActivadas": 0,
            "modoPantalla": seneca_assistant.MODO_FICHA_ALUMNO,
            "alumnoDetectadoEnFicha": al.nombre_seneca,
            "notaEnFicha": "9,0",
            "puedeAvanzarEnFicha": True,
        })
        res_ficha = seneca_assistant.parsear_resultado_volcado(raw_ficha)
        self.assertTrue(res_ficha.ok)
        self.assertEqual(res_ficha.modo_pantalla, seneca_assistant.MODO_FICHA_ALUMNO)
        self.assertEqual(res_ficha.alumno_detectado_en_ficha, al.nombre_seneca)
        self.assertEqual(res_ficha.nota_en_ficha, "9,0")
        self.assertTrue(res_ficha.puede_avanzar_en_ficha)

    def test_seneca_modal_superpuesto_y_siguiente_alumno(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        cod1 = criterios[0].codigo
        act = ActividadEvaluacion(
            nombre="Hablar 1",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([cod1]),
        )
        act.id = self.db.crear_actividad(act, [cod1], alumnos)
        for idx, al in enumerate(alumnos[:2]):
            self.db.guardar_calificaciones_alumno(al.nombreCompleto, act, {cod1: 8.0 + idx})
        filas = seneca_assistant.construir_filas_volcado(
            alumnos, act, [cod1], self.db.get_todas_notas_directo(), FormatoNotaSeneca.COMA
        )

        js_next = seneca_assistant.generar_script_siguiente_y_volcar(
            filas=filas,
            actividad_nombre=act.nombre,
            criterio_seleccionado=cod1,
            criterios_actividad=[cod1],
            columna_indice=0,
            mostrar_toast_en_pagina=False,
        )
        self.assertIn("NEXT_AND_FILL_MODAL", js_next)
        self.assertIn("startSiguienteYVolcarJob", js_next)
        self.assertIn("findActiveStudentModal", js_next)
        self.assertIn("findModalNextButton", js_next)

        scan_modal = seneca_assistant.parsear_escaneo_pantalla(json.dumps({
            "modoPantalla": seneca_assistant.MODO_FICHA_ALUMNO,
            "alumnosEnTabla": 1,
            "alumnoDetectadoEnFicha": alumnos[0].nombre_seneca,
            "puedeAvanzarEnFicha": True,
            "columnas": [],
        }))
        self.assertIsNotNone(scan_modal)
        assert scan_modal is not None
        self.assertEqual(scan_modal.modo_pantalla, seneca_assistant.MODO_FICHA_ALUMNO)
        self.assertTrue(scan_modal.puede_avanzar_en_ficha)

        diag_modal = seneca_assistant.parsear_diagnostico(json.dumps({
            "ok": True,
            "modoPantalla": seneca_assistant.MODO_FICHA_ALUMNO,
            "alumnoDetectadoEnFicha": alumnos[0].nombre_seneca,
            "puedeAvanzarEnFicha": False,
            "rowsMatchedStudents": 1,
            "openInputsCount": 1,
            "summaryText": "Modal detectado",
        }))
        self.assertTrue(diag_modal.ok)
        self.assertEqual(diag_modal.modo_pantalla, seneca_assistant.MODO_FICHA_ALUMNO)
        self.assertFalse(diag_modal.puede_avanzar_en_ficha)

    def test_exportar_csv_global_y_volcado_seneca_criterios(self) -> None:
        self.db.inicializar_si_vacio()
        alumnos = self.db.get_alumnos_evaluacion("3º Literatura Infantil")
        criterios = self.db.get_criterios_filtrados("Lengua", "3º Literatura Infantil")
        c1, c2 = criterios[0], criterios[1]

        act1 = ActividadEvaluacion(
            nombre="Lectura Global 1",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA1",
            criteriosCodigosJson=json.dumps([c1.codigo, c2.codigo]),
        )
        act1.id = self.db.crear_actividad(act1, [c1.codigo, c2.codigo], alumnos)
        act2 = ActividadEvaluacion(
            nombre="Lectura Global 2",
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            unidadSda="SA2",
            criteriosCodigosJson=json.dumps([c1.codigo]),
        )
        act2.id = self.db.crear_actividad(act2, [c1.codigo], alumnos)

        al = alumnos[0]
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act1, {c1.codigo: 8.0, c2.codigo: 7.0})
        self.db.guardar_calificaciones_alumno(al.nombreCompleto, act2, {c1.codigo: 9.0})

        notas = self.db.get_todas_notas_directo()
        filas = self.db.calcular_filas_globales(alumnos, criterios[:2], notas)

        tsv, csv_txt = exporters.construir_datos_seneca_global(criterios[:2], filas)
        self.assertTrue(csv_txt.startswith("\uFEFF"))
        self.assertTrue(tsv.startswith(f"Apellidos, Nombre\tMedia Global\t{c1.codigo}\t{c2.codigo}\n"))
        self.assertTrue(csv_txt.startswith(f'\uFEFF"Apellidos, Nombre";"Media Global";"{c1.codigo}";"{c2.codigo}"\n'))
        self.assertNotIn(c1.descripcion, tsv)
        # Media c1 = (8+9)/2 = 8.5, c2 = 7.0, Media Global = (8.5+7.0)/2 = 7.75
        self.assertIn(f"{al.nombre_seneca}\t7,75\t8,5\t7,0", tsv)

        out_csv = Path(self.tmp_dir.name) / exporters.nombre_sugerido_seneca_global_csv("Lengua", "3º Literatura Infantil")
        _, path_written = exporters.exportar_seneca_global_csv(out_csv, criterios[:2], filas)
        self.assertTrue(path_written.exists())
        self.assertIn('"7,75";"8,5";"7,0"', path_written.read_text(encoding="utf-8"))

        acts_g, notas_g = seneca_assistant.preparar_datos_asistente_global(
            area="Lengua",
            curso="3º",
            grupo="3º Literatura Infantil",
            criterios=criterios[:2],
            filas_globales=filas,
        )
        self.assertEqual(len(acts_g), 1)
        self.assertEqual(acts_g[0].unidadSda, "GLOBAL")
        self.assertEqual(acts_g[0].id, seneca_assistant.GLOBAL_VIRTUAL_ACTIVIDAD_ID)

        filas_volcado = seneca_assistant.construir_filas_volcado(
            alumnos, acts_g[0], [c1.codigo, c2.codigo], notas_g, FormatoNotaSeneca.COMA
        )
        fila_al = next(f for f in filas_volcado if f.alumno.id == al.id)
        self.assertEqual(fila_al.notas_por_criterio[c1.codigo], "8,5")
        self.assertEqual(fila_al.notas_por_criterio[c2.codigo], "7,0")

        js = seneca_assistant.generar_script_volcado(
            filas=filas_volcado,
            actividad_nombre=acts_g[0].nombre,
            criterio_seleccionado=c1.codigo,
            criterios_actividad=[c1.codigo, c2.codigo],
        )
        self.assertIn("8,5", js)
        self.assertIn(al.nombre_seneca, js)

        try:
            from cuaderno_zambrano.ui import evaluacion_view
            self.assertTrue(hasattr(evaluacion_view, "seneca_assistant"))
            self.assertIs(evaluacion_view.seneca_assistant, seneca_assistant)
        except ImportError:
            pass

    def test_seneca_modal_casillas_y_extension_paridad(self) -> None:
        from pathlib import Path

        engine = seneca_assistant.CORE_ENGINE_JS
        ext_js = (
            Path(__file__).resolve().parents[1]
            / "cuaderno_zambrano"
            / "assets"
            / "browser_extension"
            / "popup.js"
        ).read_text(encoding="utf-8")

        for label, src in (("linux", engine), ("extension", ext_js)):
            for token in (
                "X_CRIEVACOMBAS_",
                "MODALTAREA",
                "popup-dinamico-",
                "selecbuscadoralumnado",
                "Alumno siguiente",
                "parseSenecaAreaCodes",
                "isCommentOrObservationControl",
                "collectModalGradeControls",
                "describeModalControls",
                "Casillas modal:",
                "skipEnter",
            ):
                self.assertIn(token, src, msg=f"Falta '{token}' en {label}")

    def test_seneca_autovolcar_guardar_y_aviso_tick(self) -> None:
        from pathlib import Path

        ext_js = (
            Path(__file__).resolve().parents[1]
            / "cuaderno_zambrano"
            / "assets"
            / "browser_extension"
            / "popup.js"
        ).read_text(encoding="utf-8")
        ext_html = (
            Path(__file__).resolve().parents[1]
            / "cuaderno_zambrano"
            / "assets"
            / "browser_extension"
            / "popup.html"
        ).read_text(encoding="utf-8")

        for label, src in (("linux", seneca_assistant.CORE_ENGINE_JS), ("extension", ext_js)):
            for removed in (
                "autoGuardarModal",
            ):
                self.assertNotIn(removed, src, msg=f"No debería quedar '{removed}' en {label}")
            for token in (
                "isVisibleFast",
                "prepareStudentsCache",
                "readActiveModalStudentFast",
                "findModalSaveAndContinueButton",
                "findModalExitButton",
                "saveLastAndExitThenFinish",
                "guardadoModalPulsado",
                "salirModalPulsado",
                "requiereConfirmacionTick",
                "tick (✓)",
                "__CZ_SENECA_CANCEL__",
                "8000",
            ):
                self.assertIn(token, src, msg=f"Falta '{token}' en {label}")

        for ext_token in ("leerEstadoJobEnFrame", "cancelarJobEnFrame", "autoPollInFlight"):
            self.assertIn(ext_token, ext_js, msg=f"Falta '{ext_token}' en extension")

        self.assertIn("btnAutoVolcarModal", ext_html)
        self.assertNotIn("chkAutoGuardarModal", ext_html)
        self.assertIn("btnCancelarVolcado", ext_html)

        js_auto = seneca_assistant.generar_script_auto_modal(
            filas=[],
            actividad_nombre="Actividad 1",
            criterio_seleccionado="1.4.a",
            criterios_actividad=["1.4.a"],
        )
        self.assertIn("AUTO_FILL_MODAL", js_auto)
        self.assertNotIn("autoGuardarModal", js_auto)

        js_cancel = seneca_assistant.generar_script_cancelar_volcado()
        self.assertIn("__CZ_SENECA_CANCEL__", js_cancel)

        raw_done = json.dumps({
            "done": True,
            "processed": 3,
            "total": 3,
            "rellenados": 2,
            "progressText": "Completado",
            "result": {
                "ok": True,
                "totalConNota": 2,
                "rellenados": 2,
                "sinNotaLocal": 1,
                "noEncontrados": [],
                "multiplesColumnas": False,
                "maxColumnasDetectadas": 0,
                "filasTablaDetectadas": 3,
                "celdasActivadas": 0,
                "modoPantalla": seneca_assistant.MODO_MULTI_ALUMNO,
                "esLoteFichas": True,
                "guardadoModalPulsado": True,
                "salirModalPulsado": True,
                "requiereConfirmacionTick": True,
            },
        })
        parsed = seneca_assistant.parsear_estado_job_volcado(raw_done)
        self.assertIsNotNone(parsed)
        assert parsed is not None and parsed.result is not None
        self.assertTrue(parsed.done)
        self.assertTrue(parsed.result.es_lote_fichas)
        self.assertTrue(parsed.result.guardado_modal_pulsado)
        self.assertTrue(parsed.result.salir_modal_pulsado)
        self.assertTrue(parsed.result.requiere_confirmacion_tick)
        self.assertEqual(parsed.result.sin_nota_local, 1)

    def test_criterios_mismo_codigo_no_se_sobrescriben_por_area(self) -> None:
        self.db.asegurar_criterios_precargados()
        todos = self.db.get_todos_criterios()
        ing_5 = self.db.get_criterios_filtrados("Inglés", "5ºA")
        mat_5 = self.db.get_criterios_filtrados("Matemáticas", "5ºA")
        self.assertTrue(len(ing_5) > 0)
        self.assertTrue(len(mat_5) > 0)

        ing_map = {c.codigo: c for c in ing_5}
        mat_map = {c.codigo: c for c in mat_5}
        self.assertIn("1.1.a", ing_map)
        self.assertIn("1.2.a", ing_map)
        self.assertIn("1.1.a", mat_map)
        self.assertNotEqual(ing_map["1.1.a"].descripcion, mat_map["1.1.a"].descripcion)
        self.assertNotEqual(ing_map["1.2.a"].descripcion, mat_map["1.2.a"].descripcion)

        # Un dict indexado solo por código sobre get_todos_criterios() sufre colisión (Matemáticas pisa Inglés)
        naive_map = {c.codigo: c for c in todos}
        self.assertEqual(naive_map["1.1.a"].area, "Matemáticas")

        # Verificar que evaluacion_view.py ya no pasa get_todos_criterios() a los diálogos
        ui_dir = Path(__file__).resolve().parents[1] / "cuaderno_zambrano" / "ui"
        ev_src = (ui_dir / "evaluacion_view.py").read_text(encoding="utf-8")
        self.assertNotIn("get_todos_criterios()", ev_src)

        dlg_src = (ui_dir / "dialogs.py").read_text(encoding="utf-8")
        self.assertIn("resolver_criterio_para_actividad", dlg_src)

        sen_src = (ui_dir / "seneca_assistant_dialog.py").read_text(encoding="utf-8")
        self.assertIn("def _descripcion_criterio_para_actividad(", sen_src)

        # Si PySide6 está disponible, verificar en ejecución resolver_criterio_para_actividad con la lista completa
        try:
            from cuaderno_zambrano.ui.dialogs import resolver_criterio_para_actividad

            act_ing = ActividadEvaluacion(
                nombre="Listening 1",
                area="Inglés",
                curso="5º",
                grupo="5ºA",
                unidadSda="SA1",
                criteriosCodigosJson='["1.1.a","1.2.a"]',
            )
            res_11 = resolver_criterio_para_actividad("1.1.a", act_ing, todos)
            res_12 = resolver_criterio_para_actividad("1.2.a", act_ing, todos)
            self.assertIsNotNone(res_11)
            self.assertIsNotNone(res_12)
            assert res_11 is not None and res_12 is not None
            self.assertEqual(res_11.area, "Inglés")
            self.assertEqual(res_12.area, "Inglés")
            self.assertEqual(res_11.descripcion, ing_map["1.1.a"].descripcion)
            self.assertEqual(res_12.descripcion, ing_map["1.2.a"].descripcion)
        except ImportError:
            pass


if __name__ == "__main__":
    unittest.main()

