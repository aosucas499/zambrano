from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum

from .models import ActividadEvaluacion, Alumno, CriterioEvaluacion, FilaAlumnoGlobal, NotaEvaluacion

URL_SENECA_PORTAL = "https://seneca.juntadeandalucia.es"
URL_PORTAL_DOCENTE = "https://portaldocente.juntadeandalucia.es/portaldocente/"
CRITERIO_TODOS = "__ALL__"
GLOBAL_VIRTUAL_ACTIVIDAD_ID = -1

MODO_MULTI_ALUMNO = "MULTI_ALUMNO"
MODO_NAVEGACION_ALUMNO = "NAVEGACION_POR_ALUMNO"
MODO_FICHA_ALUMNO = "FICHA_ALUMNO"
MODO_NO_DETECTADO = "NO_DETECTADO"


class FormatoNotaSeneca(str, Enum):
    COMA = "COMA"
    PUNTO = "PUNTO"
    ENTERO = "ENTERO"

    @property
    def etiqueta(self) -> str:
        if self == FormatoNotaSeneca.COMA:
            return "Coma (8,5)"
        if self == FormatoNotaSeneca.PUNTO:
            return "Punto (8.5)"
        return "Entero (9)"

    @classmethod
    def desde_valor(cls, raw: object) -> "FormatoNotaSeneca":
        if isinstance(raw, cls):
            return raw
        if raw is None:
            return cls.COMA
        try:
            return cls(str(raw).strip().upper())
        except ValueError:
            return cls.COMA


@dataclass
class AlumnoNotaVolcado:
    alumno: Alumno
    nombre_seneca: str
    notas_por_criterio: dict[str, str]


@dataclass
class SenecaColumnaDetectada:
    indice: int
    titulo: str
    header_norm: str = ""
    tipo: str = "EDITOR_CLIC"
    coincide_sugerido: bool = False


@dataclass
class SenecaEscaneoPantalla:
    modo_pantalla: str = MODO_NO_DETECTADO
    columnas: list[SenecaColumnaDetectada] = field(default_factory=list)
    alumnos_en_tabla: int = 0
    alumno_detectado_en_ficha: str | None = None
    puede_avanzar_en_ficha: bool = False


@dataclass
class SenecaVolcadoResultado:
    ok: bool = False
    total_con_nota: int = 0
    rellenados: int = 0
    sin_nota_local: int = 0
    no_encontrados: list[str] = field(default_factory=list)
    multiples_columnas: bool = False
    max_columnas_detectadas: int = 0
    filas_tabla_detectadas: int = 0
    celdas_activadas: int = 0
    modo_pantalla: str = MODO_NO_DETECTADO
    alumno_detectado_en_ficha: str | None = None
    nota_en_ficha: str | None = None
    puede_avanzar_en_ficha: bool = False
    es_lote_fichas: bool = False
    guardado_modal_pulsado: bool = False
    salir_modal_pulsado: bool = False
    requiere_confirmacion_tick: bool = False
    columnas_detectadas: list[SenecaColumnaDetectada] = field(default_factory=list)
    mensaje_error: str = ""


@dataclass
class SenecaEstadoJobVolcado:
    done: bool = False
    processed: int = 0
    total: int = 0
    rellenados: int = 0
    progress_text: str = ""
    result: SenecaVolcadoResultado | None = None


@dataclass
class SenecaDiagnosticoResultado:
    ok: bool = False
    url: str = ""
    docs_count: int = 0
    blocked_frames: int = 0
    tables_count: int = 0
    rows_matched_students: int = 0
    open_inputs_count: int = 0
    clickable_cells_count: int = 0
    modo_pantalla: str = MODO_NO_DETECTADO
    alumno_detectado_en_ficha: str | None = None
    puede_avanzar_en_ficha: bool = False
    columnas_detectadas: list[SenecaColumnaDetectada] = field(default_factory=list)
    headers_sample: list[str] = field(default_factory=list)
    unmatched_sample: list[str] = field(default_factory=list)
    summary_text: str = ""


def formatear_nota(valor: float, formato: FormatoNotaSeneca | str) -> str:
    fmt = FormatoNotaSeneca.desde_valor(formato)
    if fmt == FormatoNotaSeneca.COMA:
        return f"{valor:.1f}".replace(".", ",")
    if fmt == FormatoNotaSeneca.PUNTO:
        return f"{valor:.1f}"
    entero = max(1, min(10, int(round(valor))))
    return str(entero)


def ordenar_alumnos_seneca(alumnos: list[Alumno]) -> list[Alumno]:
    return sorted(
        alumnos,
        key=lambda a: (a.primerApellido.lower(), a.segundoApellido.lower(), a.nombre.lower()),
    )


def construir_filas_volcado(
    alumnos: list[Alumno],
    actividad: ActividadEvaluacion,
    criterios_actividad: list[str],
    notas: list[NotaEvaluacion],
    formato: FormatoNotaSeneca | str,
) -> list[AlumnoNotaVolcado]:
    fmt = FormatoNotaSeneca.desde_valor(formato)
    ordenados = ordenar_alumnos_seneca(alumnos)
    resultado: list[AlumnoNotaVolcado] = []
    for al in ordenados:
        al_low = al.nombreCompleto.lower()
        notas_map: dict[str, str] = {}
        for cod in criterios_actividad:
            coincidentes = [
                n for n in notas
                if n.alumnoNombre.lower() == al_low
                and n.actividadId == actividad.id
                and n.criterioCodigo == cod
            ]
            reciente = max(coincidentes, key=lambda n: n.id) if coincidentes else None
            if reciente and reciente.valor is not None:
                notas_map[cod] = formatear_nota(float(reciente.valor), fmt)
        resultado.append(
            AlumnoNotaVolcado(
                alumno=al,
                nombre_seneca=al.nombre_seneca,
                notas_por_criterio=notas_map,
            )
        )
    return resultado


def preparar_datos_asistente_global(
    area: str,
    curso: str,
    grupo: str,
    criterios: list[CriterioEvaluacion],
    filas_globales: list[FilaAlumnoGlobal],
) -> tuple[list[ActividadEvaluacion], list[NotaEvaluacion]]:
    if not criterios:
        return [], []
    codigos = [c.codigo for c in criterios]
    nombre_virtual = f"Medias Globales ({area})" if area.strip() else "Medias Globales por Criterio"
    actividad_virtual = ActividadEvaluacion(
        id=GLOBAL_VIRTUAL_ACTIVIDAD_ID,
        nombre=nombre_virtual,
        area=area,
        curso=curso,
        grupo=grupo,
        unidadSda="GLOBAL",
        criteriosCodigosJson=json.dumps(codigos, ensure_ascii=False),
    )
    notas_globales: list[NotaEvaluacion] = []
    next_id = 1
    for fila in filas_globales:
        for crit in criterios:
            media = fila.mediasCriterios.get(crit.codigo)
            if media is not None:
                notas_globales.append(
                    NotaEvaluacion(
                        id=next_id,
                        alumnoNombre=fila.alumno.nombreCompleto,
                        actividadId=GLOBAL_VIRTUAL_ACTIVIDAD_ID,
                        area=area,
                        curso=curso,
                        grupo=grupo,
                        unidadSda="GLOBAL",
                        criterioCodigo=crit.codigo,
                        valor=float(media),
                    )
                )
                next_id += 1
    return [actividad_virtual], notas_globales


def construir_texto_columna_criterio(
    filas: list[AlumnoNotaVolcado],
    criterio_seleccionado: str,
    criterios_actividad: list[str],
) -> str:
    cols = criterios_actividad if criterio_seleccionado == CRITERIO_TODOS else [criterio_seleccionado]
    lineas = ["\t".join(["Apellidos, Nombre"] + cols)]
    for fila in filas:
        vals = [fila.notas_por_criterio.get(c, "") for c in cols]
        lineas.append("\t".join([fila.nombre_seneca] + vals))
    return "\n".join(lineas) + "\n"


def construir_payload_dict(
    filas: list[AlumnoNotaVolcado],
    actividad_nombre: str,
    criterio_seleccionado: str,
    criterios_actividad: list[str],
    columna_indice: int = 0,
    mostrar_toast_en_pagina: bool = False,
    target_student_name: str = "",
) -> dict:
    return {
        "actividadNombre": actividad_nombre,
        "criterioSeleccionado": criterio_seleccionado,
        "criteriosActividad": list(criterios_actividad),
        "columnaIndice": int(columna_indice),
        "mostrarToastEnPagina": bool(mostrar_toast_en_pagina),
        "targetStudentName": target_student_name,
        "alumnos": [
            {
                "nombreSeneca": f.nombre_seneca,
                "nombreCompleto": f.alumno.nombreCompleto,
                "nie": f.alumno.nie,
                "notas": f.notas_por_criterio,
            }
            for f in filas
        ],
    }


def generar_script_volcado(
    filas: list[AlumnoNotaVolcado],
    actividad_nombre: str,
    criterio_seleccionado: str,
    criterios_actividad: list[str],
    columna_indice: int = 0,
    mostrar_toast_en_pagina: bool = False,
) -> str:
    payload = construir_payload_dict(
        filas=filas,
        actividad_nombre=actividad_nombre,
        criterio_seleccionado=criterio_seleccionado,
        criterios_actividad=criterios_actividad,
        columna_indice=columna_indice,
        mostrar_toast_en_pagina=mostrar_toast_en_pagina,
    )
    payload_json = json.dumps(payload, ensure_ascii=False)
    return _build_injector_script(payload_json, mode="FILL")


def generar_script_escaneo_columnas(
    filas: list[AlumnoNotaVolcado],
    actividad_nombre: str,
    criterio_seleccionado: str,
    criterios_actividad: list[str],
) -> str:
    payload = construir_payload_dict(
        filas=filas,
        actividad_nombre=actividad_nombre,
        criterio_seleccionado=criterio_seleccionado,
        criterios_actividad=criterios_actividad,
        columna_indice=0,
        mostrar_toast_en_pagina=False,
    )
    payload_json = json.dumps(payload, ensure_ascii=False)
    return _build_injector_script(payload_json, mode="SCAN_COLUMNS")


def generar_script_abrir_alumno(
    filas: list[AlumnoNotaVolcado],
    actividad_nombre: str,
    criterio_seleccionado: str,
    criterios_actividad: list[str],
    columna_indice: int,
    nombre_alumno_objetivo: str,
) -> str:
    payload = construir_payload_dict(
        filas=filas,
        actividad_nombre=actividad_nombre,
        criterio_seleccionado=criterio_seleccionado,
        criterios_actividad=criterios_actividad,
        columna_indice=columna_indice,
        mostrar_toast_en_pagina=False,
        target_student_name=nombre_alumno_objetivo,
    )
    payload_json = json.dumps(payload, ensure_ascii=False)
    return _build_injector_script(payload_json, mode="OPEN_STUDENT")


def generar_script_diagnostico(
    filas: list[AlumnoNotaVolcado],
    actividad_nombre: str,
    criterio_seleccionado: str,
    criterios_actividad: list[str],
    columna_indice: int = 0,
) -> str:
    payload = construir_payload_dict(
        filas=filas,
        actividad_nombre=actividad_nombre,
        criterio_seleccionado=criterio_seleccionado,
        criterios_actividad=criterios_actividad,
        columna_indice=columna_indice,
        mostrar_toast_en_pagina=False,
    )
    payload_json = json.dumps(payload, ensure_ascii=False)
    return _build_injector_script(payload_json, mode="DIAGNOSE")


def generar_script_siguiente_y_volcar(
    filas: list[AlumnoNotaVolcado],
    actividad_nombre: str,
    criterio_seleccionado: str,
    criterios_actividad: list[str],
    columna_indice: int = 0,
    mostrar_toast_en_pagina: bool = False,
) -> str:
    payload = construir_payload_dict(
        filas=filas,
        actividad_nombre=actividad_nombre,
        criterio_seleccionado=criterio_seleccionado,
        criterios_actividad=criterios_actividad,
        columna_indice=columna_indice,
        mostrar_toast_en_pagina=mostrar_toast_en_pagina,
    )
    payload_json = json.dumps(payload, ensure_ascii=False)
    return _build_injector_script(payload_json, mode="NEXT_AND_FILL_MODAL")


def generar_script_auto_modal(
    filas: list[AlumnoNotaVolcado],
    actividad_nombre: str,
    criterio_seleccionado: str,
    criterios_actividad: list[str],
    columna_indice: int = 0,
    mostrar_toast_en_pagina: bool = True,
) -> str:
    payload = construir_payload_dict(
        filas=filas,
        actividad_nombre=actividad_nombre,
        criterio_seleccionado=criterio_seleccionado,
        criterios_actividad=criterios_actividad,
        columna_indice=columna_indice,
        mostrar_toast_en_pagina=mostrar_toast_en_pagina,
    )
    payload_json = json.dumps(payload, ensure_ascii=False)
    return _build_injector_script(payload_json, mode="AUTO_FILL_MODAL")


def generar_script_cancelar_volcado() -> str:
    return (
        "(function(){"
        "  try {"
        "    window.__CZ_SENECA_CANCEL__ = true;"
        "    var j = window.__CZ_SENECA_JOB__;"
        "    if (j && !j.done) {"
        "      j.done = true;"
        "      j.progressText = 'Cancelado';"
        "      var rel = Number(j.rellenados || 0);"
        "      j.result = j.result || {"
        "        ok: rel > 0,"
        "        totalConNota: Math.max(rel, Number(j.total || 0)),"
        "        rellenados: rel,"
        "        sinNotaLocal: 0,"
        "        noEncontrados: [],"
        "        multiplesColumnas: false,"
        "        maxColumnasDetectadas: 0,"
        "        filasTablaDetectadas: Number(j.processed || 0),"
        "        celdasActivadas: Number(j.celdasActivadas || 0),"
        "        modoPantalla: 'NO_DETECTADO',"
        "        esLoteFichas: true,"
        "        guardadoModalPulsado: false,"
        "        salirModalPulsado: false,"
        "        requiereConfirmacionTick: rel > 0,"
        "        mensajeError: rel > 0 ? null : 'Auto-volcado cancelado por el usuario.'"
        "      };"
        "    }"
        "    return 'ok';"
        "  } catch(e) { return 'err'; }"
        "})();"
    )


def generar_script_estado_volcado() -> str:
    return "(function(){ try { return JSON.stringify(window.__CZ_SENECA_JOB__ || null); } catch(e) { return 'null'; } })();"


def _parse_json_obj(raw_result: object) -> dict | None:
    if raw_result is None:
        return None
    if isinstance(raw_result, dict):
        return raw_result
    txt = str(raw_result).strip()
    if not txt or txt == "null":
        return None
    data = json.loads(txt)
    if isinstance(data, str):
        data = json.loads(data)
    return data if isinstance(data, dict) else None


def _parse_columnas_list(raw_list: object) -> list[SenecaColumnaDetectada]:
    if not isinstance(raw_list, list):
        return []
    out: list[SenecaColumnaDetectada] = []
    for i, item in enumerate(raw_list):
        if not isinstance(item, dict):
            continue
        out.append(
            SenecaColumnaDetectada(
                indice=int(item.get("indice", i + 1)),
                titulo=str(item.get("titulo") or f"Columna {i + 1}"),
                header_norm=str(item.get("headerNorm") or ""),
                tipo=str(item.get("tipo") or "EDITOR_CLIC"),
                coincide_sugerido=bool(item.get("coincideSugerido", False)),
            )
        )
    return out


def _dict_to_resultado(data: dict) -> SenecaVolcadoResultado:
    ficha_nom = str(data.get("alumnoDetectadoEnFicha") or "").strip() or None
    ficha_nota = str(data.get("notaEnFicha") or "").strip() or None
    return SenecaVolcadoResultado(
        ok=bool(data.get("ok", False)),
        total_con_nota=int(data.get("totalConNota", 0)),
        rellenados=int(data.get("rellenados", 0)),
        sin_nota_local=int(data.get("sinNotaLocal", 0)),
        no_encontrados=[str(x) for x in data.get("noEncontrados", [])],
        multiples_columnas=bool(data.get("multiplesColumnas", False)),
        max_columnas_detectadas=int(data.get("maxColumnasDetectadas", 0)),
        filas_tabla_detectadas=int(data.get("filasTablaDetectadas", 0)),
        celdas_activadas=int(data.get("celdasActivadas", 0)),
        modo_pantalla=str(data.get("modoPantalla") or MODO_NO_DETECTADO),
        alumno_detectado_en_ficha=ficha_nom,
        nota_en_ficha=ficha_nota,
        puede_avanzar_en_ficha=bool(data.get("puedeAvanzarEnFicha", False)),
        es_lote_fichas=bool(data.get("esLoteFichas", False)),
        guardado_modal_pulsado=bool(data.get("guardadoModalPulsado", False)),
        salir_modal_pulsado=bool(data.get("salirModalPulsado", False)),
        requiere_confirmacion_tick=bool(data.get("requiereConfirmacionTick", False)),
        columnas_detectadas=_parse_columnas_list(data.get("columnasDetectadas")),
        mensaje_error=str(data.get("mensajeError") or ""),
    )


def parsear_escaneo_pantalla(raw_result: object) -> SenecaEscaneoPantalla | None:
    try:
        data = _parse_json_obj(raw_result)
        if data is None:
            return None
        ficha = str(data.get("alumnoDetectadoEnFicha") or "").strip() or None
        return SenecaEscaneoPantalla(
            modo_pantalla=str(data.get("modoPantalla") or MODO_NO_DETECTADO),
            columnas=_parse_columnas_list(data.get("columnas")),
            alumnos_en_tabla=int(data.get("alumnosEnTabla", 0)),
            alumno_detectado_en_ficha=ficha,
            puede_avanzar_en_ficha=bool(data.get("puedeAvanzarEnFicha", False)),
        )
    except Exception:
        return None


def parsear_resultado_volcado(raw_result: object) -> SenecaVolcadoResultado:
    try:
        data = _parse_json_obj(raw_result)
        if data is None:
            return SenecaVolcadoResultado(
                ok=False,
                mensaje_error="No se recibió respuesta de la página actual.",
            )
        nested = data.get("result")
        if isinstance(nested, dict):
            return _dict_to_resultado(nested)
        return _dict_to_resultado(data)
    except Exception as exc:
        return SenecaVolcadoResultado(
            ok=False,
            mensaje_error=f"Error interpretando el resultado: {exc}",
        )


def parsear_estado_job_volcado(raw_result: object) -> SenecaEstadoJobVolcado | None:
    try:
        data = _parse_json_obj(raw_result)
        if data is None:
            return None
        done = bool(data.get("done", False))
        res_obj = data.get("result")
        resolved = (
            _dict_to_resultado(res_obj)
            if isinstance(res_obj, dict)
            else (_dict_to_resultado(data) if done and "ok" in data else None)
        )
        return SenecaEstadoJobVolcado(
            done=done,
            processed=int(data.get("processed", 0)),
            total=int(data.get("total", 0)),
            rellenados=int(data.get("rellenados", 0)),
            progress_text=str(data.get("progressText") or ""),
            result=resolved,
        )
    except Exception:
        return None


def parsear_diagnostico(raw_result: object) -> SenecaDiagnosticoResultado:
    try:
        data = _parse_json_obj(raw_result)
        if data is None:
            return SenecaDiagnosticoResultado(
                ok=False,
                summary_text="No se pudo obtener diagnóstico de la página actual.",
            )
        ficha = str(data.get("alumnoDetectadoEnFicha") or "").strip() or None
        return SenecaDiagnosticoResultado(
            ok=bool(data.get("ok", False)),
            url=str(data.get("url") or ""),
            docs_count=int(data.get("docsCount", 0)),
            blocked_frames=int(data.get("blockedFrames", 0)),
            tables_count=int(data.get("tablesCount", 0)),
            rows_matched_students=int(data.get("rowsMatchedStudents", 0)),
            open_inputs_count=int(data.get("openInputsCount", 0)),
            clickable_cells_count=int(data.get("clickableCellsCount", 0)),
            modo_pantalla=str(data.get("modoPantalla") or MODO_NO_DETECTADO),
            alumno_detectado_en_ficha=ficha,
            puede_avanzar_en_ficha=bool(data.get("puedeAvanzarEnFicha", False)),
            columnas_detectadas=_parse_columnas_list(data.get("columnasDetectadas")),
            headers_sample=[str(x) for x in data.get("headersSample", [])],
            unmatched_sample=[str(x) for x in data.get("unmatchedSample", [])],
            summary_text=str(data.get("summaryText") or ""),
        )
    except Exception as exc:
        return SenecaDiagnosticoResultado(
            ok=False,
            summary_text=f"Error interpretando diagnóstico: {exc}",
        )


def build_core_engine_js() -> str:
    return CORE_ENGINE_JS


def _build_injector_script(payload_json: str, mode: str = "FILL") -> str:
    mode_lit = json.dumps(mode)
    return (
        "(function() {\n"
        "  try {\n"
        f"    var CFG = {payload_json};\n"
        f"    var MODE = {mode_lit};\n"
        + CORE_ENGINE_JS
        + "\n"
        "    if (MODE === 'DIAGNOSE') {\n"
        "      return JSON.stringify(diagnoseSenecaDom(CFG));\n"
        "    }\n"
        "    if (MODE === 'SCAN_COLUMNS') {\n"
        "      return JSON.stringify(scanSenecaScreen(CFG));\n"
        "    }\n"
        "    if (MODE === 'OPEN_STUDENT') {\n"
        "      return JSON.stringify(openStudentCellInGrid(CFG));\n"
        "    }\n"
        "    if (MODE === 'NEXT_AND_FILL_MODAL') {\n"
        "      return JSON.stringify(startSiguienteYVolcarJob(CFG));\n"
        "    }\n"
        "    if (MODE === 'AUTO_FILL_MODAL') {\n"
        "      return JSON.stringify(startAutoModalJob(CFG));\n"
        "    }\n"
        "    var job = startVolcadoJob(CFG);\n"
        "    return JSON.stringify(job);\n"
        "  } catch (err) {\n"
        "    return JSON.stringify({\n"
        "      done: true,\n"
        "      ok: false,\n"
        "      totalConNota: 0,\n"
        "      rellenados: 0,\n"
        "      sinNotaLocal: 0,\n"
        "      noEncontrados: [],\n"
        "      multiplesColumnas: false,\n"
        "      maxColumnasDetectadas: 0,\n"
        "      filasTablaDetectadas: 0,\n"
        "      celdasActivadas: 0,\n"
        "      modoPantalla: 'NO_DETECTADO',\n"
        "      mensajeError: String(err && err.message ? err.message : err)\n"
        "    });\n"
        "  }\n"
        "})();"
    )


CORE_ENGINE_JS = r"""
      function norm(s) {
        return String(s || '')
          .normalize('NFD')
          .replace(/[\u0300-\u036f]/g, '')
          .toLowerCase()
          .replace(/[^a-z0-9\s]/g, ' ')
          .replace(/\s+/g, ' ')
          .trim();
      }
      function cleanRawLabel(s) {
        return String(s || '').replace(/\s+/g, ' ').trim();
      }
      function tokens(s) {
        return norm(s).split(' ').filter(function(t) { return t.length >= 2; });
      }
      function isVisibleFast(el) {
        if (!el || el.nodeType !== 1) return false;
        if (el.hidden) return false;
        var st = el.style;
        if (st && (st.display === 'none' || st.visibility === 'hidden')) return false;
        if (el.offsetWidth === 0 && el.offsetHeight === 0 && (!el.getClientRects || el.getClientRects().length === 0)) {
          return false;
        }
        return true;
      }
      function isVisible(el) {
        if (!isVisibleFast(el)) return false;
        try {
          if (el.offsetWidth !== undefined && el.offsetHeight !== undefined && (el.offsetWidth > 0 || el.offsetHeight > 0)) {
            return true;
          }
          var win = (el.ownerDocument && el.ownerDocument.defaultView) || window;
          var cs = win.getComputedStyle ? win.getComputedStyle(el) : null;
          if (cs && (cs.display === 'none' || cs.visibility === 'hidden')) return false;
        } catch (e) {}
        return true;
      }
      function getVisibleActiveText(rootEl) {
        if (!rootEl) return '';
        var parts = [];
        function walk(node) {
          if (!node) return;
          if (node.nodeType === 3) {
            if (node.nodeValue) parts.push(node.nodeValue);
            return;
          }
          if (node.nodeType !== 1) return;
          var tag = (node.tagName || '').toLowerCase();
          if (tag === 'script' || tag === 'style' || tag === 'datalist' || tag === 'template') return;
          if (!isVisibleFast(node)) return;
          if (tag === 'select') {
            var idx = node.selectedIndex;
            if (idx >= 0 && node.options && node.options[idx]) {
              parts.push(node.options[idx].text || node.options[idx].label || '');
            }
            return;
          }
          if (tag === 'input' || tag === 'textarea') {
            var tp = (node.getAttribute('type') || 'text').toLowerCase();
            if (['hidden', 'checkbox', 'radio', 'button', 'submit', 'reset', 'image', 'file', 'password'].indexOf(tp) === -1) {
              if (node.value) parts.push(String(node.value));
            }
            return;
          }
          var ch = node.childNodes || [];
          for (var i = 0; i < ch.length; i++) {
            walk(ch[i]);
          }
        }
        walk(rootEl);
        return cleanRawLabel(parts.join(' '));
      }
      function collectRoots(includeShadows) {
        var roots = [];
        var seenRoots = [];
        var blockedFrames = 0;
        function walkElementShadows(rootNode) {
          try {
            var all = rootNode.querySelectorAll ? rootNode.querySelectorAll('*') : [];
            for (var i = 0; i < all.length; i++) {
              if (all[i].shadowRoot && seenRoots.indexOf(all[i].shadowRoot) === -1) {
                seenRoots.push(all[i].shadowRoot);
                roots.push(all[i].shadowRoot);
                walkElementShadows(all[i].shadowRoot);
              }
            }
          } catch (e) {}
        }
        function walkWin(win) {
          try {
            if (!win || !win.document || seenRoots.indexOf(win.document) !== -1) return;
            seenRoots.push(win.document);
            roots.push(win.document);
            if (includeShadows) {
              walkElementShadows(win.document);
            }
            var frames = win.document.querySelectorAll('iframe, frame');
            for (var i = 0; i < frames.length; i++) {
              try {
                if (frames[i].contentWindow && frames[i].contentWindow.document) {
                  walkWin(frames[i].contentWindow);
                } else {
                  blockedFrames++;
                }
              } catch (e) {
                blockedFrames++;
              }
            }
          } catch (e) {
            blockedFrames++;
          }
        }
        walkWin(window);
        return { roots: roots, blockedFrames: blockedFrames };
      }
      function isSearchOrFilterControl(el) {
        if (!el) return false;
        if ((el.getAttribute('type') || '').toLowerCase() === 'search') return true;
        var meta = norm(
          (el.getAttribute('placeholder') || '') + ' ' +
          (el.getAttribute('aria-label') || '') + ' ' +
          (el.getAttribute('name') || '') + ' ' +
          (el.getAttribute('id') || '')
        );
        return meta.indexOf('busc') !== -1 || meta.indexOf('filtr') !== -1;
      }
      function isEditableControl(el) {
        if (!el || el.disabled || el.readOnly) return false;
        var tag = (el.tagName || '').toLowerCase();
        if (tag === 'input') {
          var tp = (el.getAttribute('type') || 'text').toLowerCase();
          if (['hidden', 'checkbox', 'radio', 'button', 'submit', 'reset', 'image', 'file'].indexOf(tp) !== -1) {
            return false;
          }
        } else if (tag !== 'select' && tag !== 'textarea') {
          if (String(el.getAttribute && el.getAttribute('contenteditable') || '').toLowerCase() !== 'true') {
            return false;
          }
        }
        return isVisible(el);
      }
      function getEditableControls(scopeEl) {
        if (!scopeEl || !scopeEl.querySelectorAll) return [];
        var raw = scopeEl.querySelectorAll('input, select, textarea, [contenteditable="true"]');
        var list = [];
        for (var i = 0; i < raw.length; i++) {
          if (isEditableControl(raw[i])) list.push(raw[i]);
        }
        return list;
      }
      function getRowText(row) {
        return String(row.innerText || row.textContent || '');
      }
      function prepareStudentsCache(alumnos) {
        if (!Array.isArray(alumnos)) return [];
        for (var i = 0; i < alumnos.length; i++) {
          var al = alumnos[i];
          if (!al || al._czNormReady) continue;
          al._nieTrim = String(al.nie || '').trim();
          al._normSeneca = norm(al.nombreSeneca);
          al._normCompleto = norm(al.nombreCompleto);
          al._tokens = tokens(al.nombreSeneca);
          al._czNormReady = true;
        }
        return alumnos;
      }
      function matchStudentInText(textNorm, textRaw, al) {
        if (!al) return false;
        if (!al._czNormReady) {
          al._nieTrim = String(al.nie || '').trim();
          al._normSeneca = norm(al.nombreSeneca);
          al._normCompleto = norm(al.nombreCompleto);
          al._tokens = tokens(al.nombreSeneca);
          al._czNormReady = true;
        }
        if (al._nieTrim.length >= 4 && textRaw.indexOf(al._nieTrim) !== -1) return true;
        if (al._normSeneca && textNorm.indexOf(al._normSeneca) !== -1) return true;
        if (al._normCompleto && textNorm.indexOf(al._normCompleto) !== -1) return true;
        var toks = al._tokens;
        if (toks.length >= 2) {
          var hits = 0;
          for (var i = 0; i < toks.length; i++) {
            if (textNorm.indexOf(toks[i]) !== -1) hits++;
          }
          if (hits === toks.length) return true;
        }
        return false;
      }
      function readActiveModalStudentFast(modalEl, alumnos) {
        var list = prepareStudentsCache(alumnos);
        if (!modalEl || list.length === 0) return { alive: false, student: null };
        if (modalEl.isConnected === false || !isVisibleFast(modalEl)) {
          return { alive: false, student: null };
        }
        var rawTxt = '';
        if (modalEl.querySelector) {
          var s2Cont = modalEl.querySelector('#select2-selecbuscadoralumnado-container, [id*="selecbuscadoralumnado-container"]');
          if (s2Cont && isVisibleFast(s2Cont)) {
            rawTxt = cleanRawLabel(s2Cont.textContent || s2Cont.innerText || '');
          }
          if (!rawTxt) {
            var sel = modalEl.querySelector('#selecbuscadoralumnado, select[id*="alumn"]');
            if (sel && sel.options && sel.selectedIndex >= 0 && sel.options[sel.selectedIndex]) {
              rawTxt = cleanRawLabel(sel.options[sel.selectedIndex].text || sel.options[sel.selectedIndex].label || '');
            }
          }
        }
        if (!rawTxt) return { alive: true, student: null, needsFullScan: true };
        var normTxt = norm(rawTxt);
        for (var i = 0; i < list.length; i++) {
          if (matchStudentInText(normTxt, rawTxt, list[i])) {
            return { alive: true, student: list[i], needsFullScan: false };
          }
        }
        return { alive: true, student: null, needsFullScan: true };
      }
      function isStudentSelectorControl(el, alumnos) {
        if (!el) return false;
        var tag = (el.tagName || '').toLowerCase();
        var meta = norm(
          (el.getAttribute('aria-label') || '') + ' ' +
          (el.getAttribute('placeholder') || '') + ' ' +
          (el.getAttribute('title') || '') + ' ' +
          (el.getAttribute('name') || '') + ' ' +
          (el.getAttribute('id') || '') + ' ' +
          (el.className || '')
        );
        if (
          meta.indexOf('alumn') !== -1 ||
          meta.indexOf('estudiant') !== -1 ||
          meta.indexOf('selecbuscadoralumnado') !== -1 ||
          meta.indexOf('select2') !== -1 ||
          String(el.getAttribute('aria-autocomplete') || '').toLowerCase() === 'list'
        ) return true;
        var list = Array.isArray(alumnos) ? alumnos : [];
        if (tag === 'select') {
          var opts = el.options || [];
          var optMatches = 0;
          for (var i = 0; i < opts.length; i++) {
            var oRaw = String(opts[i].text || opts[i].label || '').trim();
            var oNorm = norm(oRaw);
            if (!oNorm) continue;
            for (var a = 0; a < list.length; a++) {
              if (matchStudentInText(oNorm, oRaw, list[a])) {
                optMatches++;
                break;
              }
            }
            if (optMatches >= 2) return true;
          }
          if (optMatches >= 1 && opts.length >= 2) return true;
        } else {
          var valRaw = String(el.value !== undefined ? el.value : (el.textContent || '')).trim();
          if (valRaw) {
            var valNorm = norm(valRaw);
            for (var b = 0; b < list.length; b++) {
              if (matchStudentInText(valNorm, valRaw, list[b])) return true;
            }
          }
          var combo = el.closest ? el.closest('[role="combobox"], .p-dropdown, .ui-selectonemenu') : null;
          if (combo) {
            var lbl = combo.querySelector('.p-dropdown-label, .ui-selectonemenu-label, .select2-selection__rendered');
            var lRaw = lbl ? getVisibleActiveText(lbl) : '';
            if (lRaw) {
              var lNorm = norm(lRaw);
              for (var c = 0; c < list.length; c++) {
                if (matchStudentInText(lNorm, lRaw, list[c])) return true;
              }
            }
          }
        }
        return false;
      }
      function extractActiveStudentFromScope(scopeEl, alumnos) {
        if (!scopeEl || !Array.isArray(alumnos) || alumnos.length === 0) {
          return { student: null, selectorEl: null };
        }
        if (scopeEl.querySelectorAll) {
          var s2Cont = scopeEl.querySelector('#select2-selecbuscadoralumnado-container, [id*="selecbuscadoralumnado-container"]');
          if (s2Cont && isVisible(s2Cont)) {
            var s2Raw = cleanRawLabel(s2Cont.textContent || s2Cont.innerText || '');
            if (s2Raw) {
              var s2Norm = norm(s2Raw);
              for (var sa = 0; sa < alumnos.length; sa++) {
                if (matchStudentInText(s2Norm, s2Raw, alumnos[sa])) {
                  return { student: alumnos[sa], selectorEl: s2Cont };
                }
              }
            }
          }
          var selects = scopeEl.querySelectorAll('select');
          for (var s = 0; s < selects.length; s++) {
            var sel = selects[s];
            var isSenecaStuSel = (sel.id && String(sel.id).indexOf('selecbuscadoralumnado') !== -1);
            if ((!isVisible(sel) && !isSenecaStuSel) || !isStudentSelectorControl(sel, alumnos)) continue;
            var idx = sel.selectedIndex;
            var opt = (idx >= 0 && sel.options && sel.options[idx]) ? sel.options[idx] : null;
            var optRaw = opt ? cleanRawLabel(opt.text || opt.label || '') : '';
            var optNorm = norm(optRaw);
            var anchorSel = (s2Cont && isVisible(s2Cont)) ? s2Cont : sel;
            for (var a = 0; a < alumnos.length; a++) {
              if (matchStudentInText(optNorm, optRaw, alumnos[a])) {
                return { student: alumnos[a], selectorEl: anchorSel };
              }
            }
          }
          var comboSel = scopeEl.querySelectorAll('[role="combobox"], .p-dropdown-label, .ui-selectonemenu-label, .select2-selection__rendered, .ng-value-label, input');
          for (var c = 0; c < comboSel.length; c++) {
            var ce = comboSel[c];
            if (!isVisible(ce) || isSearchOrFilterControl(ce)) continue;
            var cRaw = cleanRawLabel(ce.value !== undefined && String(ce.tagName || '').toLowerCase() === 'input' ? ce.value : getVisibleActiveText(ce));
            if (!cRaw) continue;
            var cNorm = norm(cRaw);
            var comboMatched = [];
            for (var a2 = 0; a2 < alumnos.length; a2++) {
              if (matchStudentInText(cNorm, cRaw, alumnos[a2])) {
                comboMatched.push(alumnos[a2]);
              }
            }
            if (comboMatched.length === 1) {
              return { student: comboMatched[0], selectorEl: ce };
            }
          }
        }
        var activeRaw = getVisibleActiveText(scopeEl);
        var activeNorm = norm(activeRaw);
        var matched = [];
        for (var a3 = 0; a3 < alumnos.length; a3++) {
          if (matchStudentInText(activeNorm, activeRaw, alumnos[a3])) {
            matched.push(alumnos[a3]);
            if (matched.length > 1) return { student: null, selectorEl: null };
          }
        }
        return matched.length === 1 ? { student: matched[0], selectorEl: null } : { student: null, selectorEl: null };
      }
      function isDisabledControlButton(btn) {
        if (!btn) return true;
        if (btn.disabled) return true;
        if (String(btn.getAttribute('aria-disabled') || '').toLowerCase() === 'true') return true;
        var cls = String(btn.className || '');
        if (/\b(disabled|p-disabled|ui-state-disabled|is-disabled)\b/i.test(cls)) return true;
        return false;
      }
      function collectButtonIconMeta(btn) {
        var chunks = [String(btn.className || '')];
        try {
          var icons = btn.querySelectorAll('i, span, svg, img');
          for (var i = 0; i < icons.length; i++) {
            if (icons[i].className && typeof icons[i].className === 'string') chunks.push(icons[i].className);
            else if (icons[i].getAttribute && icons[i].getAttribute('class')) chunks.push(icons[i].getAttribute('class'));
            if (icons[i].getAttribute) {
              chunks.push(icons[i].getAttribute('alt') || '');
              chunks.push(icons[i].getAttribute('aria-label') || '');
              chunks.push(icons[i].getAttribute('data-icon') || '');
            }
          }
        } catch (e) {}
        return chunks.join(' ');
      }
      function findModalNextButton(scopeEl, selectorEl) {
        if (!scopeEl || !scopeEl.querySelectorAll) return null;
        var explicitNext = scopeEl.querySelector('[data-original-title="Alumno siguiente"], [data-bs-original-title="Alumno siguiente"]');
        if (explicitNext && isVisible(explicitNext) && !isDisabledControlButton(explicitNext)) {
          return explicitNext;
        }
        var rawBtns = scopeEl.querySelectorAll('button, [role="button"], a, input[type="button"], input[type="submit"], [data-original-title], [data-bs-original-title]');
        var bestNear = null;
        var bestAny = null;
        var headerAncestors = [];
        if (selectorEl) {
          var cur = selectorEl.parentElement;
          for (var d = 0; d < 4 && cur && cur !== scopeEl; d++) {
            headerAncestors.push(cur);
            cur = cur.parentElement;
          }
        }
        for (var i = 0; i < rawBtns.length; i++) {
          var btn = rawBtns[i];
          if (!isVisible(btn) || isDisabledControlButton(btn)) continue;
          var txt = cleanRawLabel(btn.innerText || btn.textContent || btn.value || '');
          var meta = norm(
            (btn.getAttribute('aria-label') || '') + ' ' +
            (btn.getAttribute('title') || '') + ' ' +
            (btn.getAttribute('data-original-title') || '') + ' ' +
            (btn.getAttribute('data-bs-original-title') || '') + ' ' +
            (btn.getAttribute('id') || '') + ' ' +
            (btn.getAttribute('name') || '')
          );
          if (/cerrar|close|borr|limpi|eraser|rubric|guard|save|acept|cancel|anterior|prev|atras|back|ultima|last/.test(meta)) continue;
          var iconMeta = collectButtonIconMeta(btn);
          var isNextTxt = (txt === '>' || txt === '\u203a' || txt === '\u25b6' || txt === '\u2192');
          var isNextMeta = (meta.indexOf('siguiente') !== -1 || meta.indexOf('next') !== -1 || meta.indexOf('adelante') !== -1);
          var isNextIcon = /chevron[-_]?right|angle[-_]?right|arrow[-_]?right|caret[-_]?right|navigate[-_]?next|arrow[-_]?forward|skip[-_]?next|step[-_]?forward/i.test(iconMeta) &&
                           !/double|last|end/i.test(iconMeta);
          if (!isNextTxt && !isNextMeta && !isNextIcon) continue;
          var isNearSelector = false;
          for (var h = 0; h < headerAncestors.length; h++) {
            if (headerAncestors[h].contains(btn)) {
              isNearSelector = true;
              break;
            }
          }
          if (isNearSelector) {
            if (!bestNear) bestNear = btn;
          } else if (!bestAny) {
            bestAny = btn;
          }
        }
        return bestNear || bestAny;
      }
      function getModalSearchScope(modalEl) {
        if (!modalEl) return null;
        var parentModal = modalEl.closest ? modalEl.closest('.modal-dialog, .modal-content, .ui-dialog, [role="dialog"], [id^="popup-dinamico-"]') : null;
        return parentModal || modalEl;
      }
      function getButtonLabelNorm(btn) {
        return norm(
          (btn.innerText || btn.textContent || btn.value || '') + ' ' +
          (btn.getAttribute('aria-label') || '') + ' ' +
          (btn.getAttribute('title') || '') + ' ' +
          (btn.getAttribute('data-original-title') || '') + ' ' +
          (btn.getAttribute('data-bs-original-title') || '')
        );
      }
      function findModalSaveAndContinueButton(scopeEl) {
        var candidates = [];
        if (scopeEl) {
          candidates.push(scopeEl);
          var outer = getModalSearchScope(scopeEl);
          if (outer && outer !== scopeEl) candidates.push(outer);
        }
        var excludeRe = /(^|\s)(salir|cerrar|cancel|cancelar|borr|borrar|limpiar|anterior|siguiente|prev|next|atras|back|descartar|close|delete|exit)(\s|$)/;
        for (var c = 0; c < candidates.length; c++) {
          var root = candidates[c];
          if (!root || !root.querySelectorAll) continue;
          var rawBtns = root.querySelectorAll('button, [role="button"], a, input[type="button"], input[type="submit"]');
          var saveAndContinue = [];
          var plainSave = [];
          for (var i = 0; i < rawBtns.length; i++) {
            var btn = rawBtns[i];
            if (!isVisibleFast(btn) || isDisabledControlButton(btn)) continue;
            var labelNorm = getButtonLabelNorm(btn);
            if (!labelNorm || excludeRe.test(labelNorm)) continue;
            if (labelNorm.indexOf('guardar y continuar') !== -1 || (labelNorm.indexOf('guardar') !== -1 && labelNorm.indexOf('continuar') !== -1)) {
              saveAndContinue.push(btn);
            } else if (/(^|\s)guardar(\s|$)/.test(labelNorm)) {
              plainSave.push(btn);
            }
          }
          if (saveAndContinue.length > 0) return saveAndContinue[saveAndContinue.length - 1];
          if (plainSave.length === 1) return plainSave[0];
        }
        return null;
      }
      function findModalExitButton(scopeEl) {
        var candidates = [];
        if (scopeEl) {
          candidates.push(scopeEl);
          var outer = getModalSearchScope(scopeEl);
          if (outer && outer !== scopeEl) candidates.push(outer);
        }
        var excludeRe = /(^|\s)(guardar|continuar|aceptar|siguiente|anterior|prev|next|borr|borrar|limpiar|delete)(\s|$)/;
        for (var c = 0; c < candidates.length; c++) {
          var root = candidates[c];
          if (!root || !root.querySelectorAll) continue;
          var rawBtns = root.querySelectorAll('button, [role="button"], a, input[type="button"], input[type="submit"]');
          var salirBtns = [];
          var cerrarBtns = [];
          var iconCloseBtns = [];
          for (var i = 0; i < rawBtns.length; i++) {
            var btn = rawBtns[i];
            if (!isVisibleFast(btn) || isDisabledControlButton(btn)) continue;
            var labelNorm = getButtonLabelNorm(btn);
            if (labelNorm && excludeRe.test(labelNorm)) continue;
            if (/(^|\s)salir(\s|$)/.test(labelNorm)) {
              salirBtns.push(btn);
            } else if (/(^|\s)(cerrar|close|exit)(\s|$)/.test(labelNorm)) {
              cerrarBtns.push(btn);
            } else {
              var cls = String(btn.className || '');
              if (cls.indexOf('ui-dialog-titlebar-close') !== -1 || cls.indexOf('btn-close') !== -1) {
                iconCloseBtns.push(btn);
              }
            }
          }
          if (salirBtns.length > 0) return salirBtns[salirBtns.length - 1];
          if (cerrarBtns.length > 0) return cerrarBtns[cerrarBtns.length - 1];
          if (iconCloseBtns.length > 0) return iconCloseBtns[iconCloseBtns.length - 1];
        }
        return null;
      }
      function countGradeControlsInScope(scopeEl, alumnos) {
        var ctrls = getEditableControls(scopeEl);
        var count = 0;
        for (var i = 0; i < ctrls.length; i++) {
          if (isSearchOrFilterControl(ctrls[i]) || isStudentSelectorControl(ctrls[i], alumnos)) continue;
          count++;
        }
        return count;
      }
      function countDistinctStudentRowsInContainer(container, alumnos) {
        if (!container || !container.querySelectorAll || !Array.isArray(alumnos) || alumnos.length === 0) return 0;
        var rows = container.querySelectorAll('tr, [role="row"]');
        var seenIds = [];
        for (var r = 0; r < rows.length; r++) {
          var row = rows[r];
          if (row.querySelector('tr') || (row.closest && row.closest('thead'))) continue;
          var rRaw = getRowText(row);
          var rNorm = norm(rRaw);
          if (!rNorm) continue;
          for (var a = 0; a < alumnos.length; a++) {
            if (seenIds.indexOf(a) === -1 && matchStudentInText(rNorm, rRaw, alumnos[a])) {
              seenIds.push(a);
              if (seenIds.length >= 2) return seenIds.length;
              break;
            }
          }
        }
        return seenIds.length;
      }
      function findActiveStudentModal(roots, alumnos) {
        if (!Array.isArray(alumnos) || alumnos.length === 0) return null;
        var candidates = [];
        var seen = [];
        var dialogSelector = 'div[id^="popup-dinamico-"], [role="dialog"], [aria-modal="true"], .p-dialog, .ui-dialog, .modal.show, .modal, .modal-dialog, .cdk-overlay-pane, .mat-mdc-dialog-container, .swal2-popup';
        for (var r = 0; r < roots.length; r++) {
          var root = roots[r];
          if (!root || !root.querySelectorAll) continue;
          var els = root.querySelectorAll(dialogSelector);
          for (var i = 0; i < els.length; i++) {
            if (seen.indexOf(els[i]) === -1 && isVisible(els[i])) {
              seen.push(els[i]);
              candidates.push(els[i]);
            }
          }
          var bodyEl = root.body || root;
          if (bodyEl && bodyEl.children) {
            var win = (root.defaultView) || window;
            for (var b = 0; b < bodyEl.children.length; b++) {
              var ch = bodyEl.children[b];
              if (seen.indexOf(ch) !== -1 || !isVisible(ch)) continue;
              try {
                var cs = win.getComputedStyle ? win.getComputedStyle(ch) : null;
                var pos = cs ? cs.position : (ch.style && ch.style.position);
                var z = parseInt((cs && cs.zIndex) || (ch.style && ch.style.zIndex) || '0', 10) || 0;
                if ((pos === 'fixed' || pos === 'absolute') && z >= 50) {
                  seen.push(ch);
                  candidates.push(ch);
                }
              } catch (e) {}
            }
          }
        }
        var valid = [];
        for (var c = 0; c < candidates.length; c++) {
          var cand = candidates[c];
          if (countDistinctStudentRowsInContainer(cand, alumnos) >= 2) continue;
          var extracted = extractActiveStudentFromScope(cand, alumnos);
          if (!extracted.student) continue;
          var gradeCnt = countGradeControlsInScope(cand, alumnos);
          var nextBtn = findModalNextButton(cand, extracted.selectorEl);
          var hasRadios = Boolean(cand.querySelector && cand.querySelector('input[type="radio"]'));
          if (gradeCnt > 0 || nextBtn || hasRadios) {
            valid.push({
              modalEl: cand,
              studentObj: extracted.student,
              selectorEl: extracted.selectorEl,
              nextBtn: nextBtn,
              gradeCtrlCount: gradeCnt
            });
          }
        }
        if (valid.length === 0) return null;
        for (var v = 0; v < valid.length; v++) {
          var wrapsAnother = false;
          for (var v2 = 0; v2 < valid.length; v2++) {
            if (v !== v2 && valid[v].modalEl.contains(valid[v2].modalEl)) {
              wrapsAnother = true;
              break;
            }
          }
          if (!wrapsAnother) return valid[v];
        }
        return valid[0];
      }
      function getRowCells(row) {
        var raw = row.querySelectorAll('td, th, [role="gridcell"], [role="cell"]');
        var res = [];
        for (var i = 0; i < raw.length; i++) {
          var cell = raw[i];
          if (cell.closest('tr, [role="row"]') === row) {
            res.push(cell);
          }
        }
        return res;
      }
      function buildTableHeaderInfo(table) {
        if (!table) return [];
        var headerRows = [];
        var thead = table.querySelector('thead');
        if (thead) {
          headerRows = thead.querySelectorAll('tr');
        } else {
          var firstTr = table.querySelector('tr');
          if (firstTr && firstTr.querySelector('th')) headerRows = [firstTr];
        }
        if (headerRows.length === 0) {
          var roleCols = table.querySelectorAll('[role="columnheader"]');
          var rc = [];
          for (var r = 0; r < roleCols.length; r++) {
            var rawR = cleanRawLabel(roleCols[r].innerText || roleCols[r].textContent || '');
            rc.push({ raw: rawR, norm: norm(rawR) });
          }
          return rc;
        }
        var gridRaw = [];
        var gridNorm = [];
        for (var rIdx = 0; rIdx < headerRows.length; rIdx++) {
          gridRaw[rIdx] = gridRaw[rIdx] || [];
          gridNorm[rIdx] = gridNorm[rIdx] || [];
          var cells = headerRows[rIdx].querySelectorAll('th, td');
          var col = 0;
          for (var c = 0; c < cells.length; c++) {
            while (gridNorm[rIdx][col] !== undefined) col++;
            var cell = cells[c];
            var rawTxt = cleanRawLabel(cell.innerText || cell.textContent || cell.getAttribute('title') || cell.getAttribute('aria-label') || '');
            var normTxt = norm(rawTxt);
            var rs = parseInt(cell.getAttribute('rowspan') || '1', 10) || 1;
            var cs = parseInt(cell.getAttribute('colspan') || '1', 10) || 1;
            for (var dr = 0; dr < rs; dr++) {
              gridRaw[rIdx + dr] = gridRaw[rIdx + dr] || [];
              gridNorm[rIdx + dr] = gridNorm[rIdx + dr] || [];
              for (var dc = 0; dc < cs; dc++) {
                gridRaw[rIdx + dr][col + dc] = rawTxt;
                gridNorm[rIdx + dr][col + dc] = normTxt;
              }
            }
            col += cs;
          }
        }
        var maxLen = 0;
        for (var g = 0; g < gridNorm.length; g++) {
          if (gridNorm[g] && gridNorm[g].length > maxLen) maxLen = gridNorm[g].length;
        }
        var combined = [];
        for (var ci = 0; ci < maxLen; ci++) {
          var partsRaw = [];
          var partsNorm = [];
          for (var ri = 0; ri < gridNorm.length; ri++) {
            var valR = gridRaw[ri] && gridRaw[ri][ci];
            var valN = gridNorm[ri] && gridNorm[ri][ci];
            if (valN && partsNorm.indexOf(valN) === -1) {
              partsNorm.push(valN);
              partsRaw.push(valR);
            }
          }
          combined.push({
            raw: partsRaw.join(' · ').trim(),
            norm: partsNorm.join(' ').trim()
          });
        }
        return combined;
      }
      function escapeRegExp(s) {
        return String(s).replace(/[.*+?^${}()|[\]\\]/g, function(m) { return '\\' + m; });
      }
      function parseSenecaAreaCodes(headerNorm) {
        var found = [];
        var reArea = /(?:^|\s)([a-z]{2,5})\s+(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})(?=\s|$)/g;
        var m;
        while ((m = reArea.exec(headerNorm)) !== null) {
          found.push({ area: m[1], ciclo: m[2], ce: m[3], crit: m[4] });
        }
        if (found.length > 0) return found;
        var reLead = /^\s*(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})(?=\s|$)/;
        var ml = reLead.exec(headerNorm);
        if (ml) {
          found.push({ area: '', ciclo: ml[1], ce: ml[2], crit: ml[3] });
        }
        return found;
      }
      function headerMatchesCriterion(headerNorm, critCode) {
        var cn = norm(critCode);
        if (!cn || !headerNorm) return false;
        var reFull = new RegExp('(?:^|\\s)' + escapeRegExp(cn) + '(?:\\s|$)');
        if (reFull.test(headerNorm)) return true;
        var compactC = cn.replace(/\s+/g, '');
        if (compactC.length >= 3) {
          var reCompactTok = new RegExp('(?:^|\\s)' + escapeRegExp(compactC) + '(?:\\s|$)');
          if (reCompactTok.test(headerNorm)) return true;
        }
        var senecaCodes = parseSenecaAreaCodes(headerNorm);
        var mFull = cn.match(/^(?:[a-z]{2,5}\s+)?(\d{1,2})\s+(\d{1,2})\s+(\d{1,2})(?:\s+[a-z])?$/);
        var mCeCrit = !mFull ? cn.match(/^(?:[a-z]{2,5}\s+)?(\d{1,2})\s+(\d{1,2})(?:\s+[a-z])?$/) : null;
        if (senecaCodes.length > 0) {
          if (mFull) {
            for (var i = 0; i < senecaCodes.length; i++) {
              if (senecaCodes[i].ciclo === mFull[1] && senecaCodes[i].ce === mFull[2] && senecaCodes[i].crit === mFull[3]) {
                return true;
              }
            }
            return false;
          }
          if (mCeCrit) {
            for (var j = 0; j < senecaCodes.length; j++) {
              if (senecaCodes[j].ce === mCeCrit[1] && senecaCodes[j].crit === mCeCrit[2]) {
                return true;
              }
            }
            return false;
          }
        }
        if (mCeCrit) {
          var reCeCrit = new RegExp('(?:^|\\s)(?:[a-z]{2,5}\\s+)?' + mCeCrit[1] + '\\s+' + mCeCrit[2] + '(?:\\s|$)');
          if (reCeCrit.test(headerNorm)) return true;
          var pairCompact = mCeCrit[1] + mCeCrit[2];
          if (pairCompact.length >= 3) {
            var rePairCompact = new RegExp('(?:^|\\s)' + escapeRegExp(pairCompact) + '(?:\\s|$)');
            if (rePairCompact.test(headerNorm)) return true;
          }
        }
        var strippedH = headerNorm.replace(/(^|\s)[a-z]{1,4}\s+(?=\d)/g, '$1').trim();
        var strippedC = cn.replace(/(^|\s)[a-z]{1,4}\s+(?=\d)/g, '$1').trim();
        if (strippedC.replace(/\s+/g, '').length >= 3) {
          var reSC = new RegExp('(?:^|\\s)' + escapeRegExp(strippedC) + '(?:\\s|$)');
          if (reSC.test(headerNorm) || reSC.test(strippedH)) return true;
        }
        return false;
      }
      function headerMatchesActivity(headerNorm, actividadNombre) {
        if (!headerNorm || !actividadNombre) return false;
        var actNorm = norm(actividadNombre);
        if (!actNorm) return false;
        if (headerNorm.indexOf(actNorm) !== -1 || actNorm.indexOf(headerNorm) !== -1) return true;
        var toks = actNorm.split(' ').filter(function(t) { return t.length >= 2 || /^\d+$/.test(t); });
        if (toks.length === 0) return false;
        var hits = 0;
        for (var i = 0; i < toks.length; i++) {
          if (headerNorm.indexOf(toks[i]) !== -1) hits++;
        }
        return hits === toks.length;
      }
      function collectAllRows(roots) {
        var list = [];
        for (var r = 0; r < roots.length; r++) {
          var rows = roots[r].querySelectorAll('tr, [role="row"]');
          for (var i = 0; i < rows.length; i++) {
            var row = rows[i];
            if (row.querySelector('tr')) continue;
            if (row.closest('thead')) continue;
            var raw = getRowText(row);
            var nrm = norm(raw);
            var cells = getRowCells(row);
            if (cells.length === 0 && getEditableControls(row).length === 0) continue;
            list.push({
              row: row,
              root: roots[r],
              table: row.closest('table, [role="table"], [role="grid"], .p-datatable, .ui-datatable'),
              cells: cells,
              rawText: raw,
              normText: nrm
            });
          }
        }
        return list;
      }
      function resolvePartnerDataRow(nameRowObj, allRows) {
        var rEl = nameRowObj.row;
        var ri = rEl.getAttribute('data-ri') || rEl.getAttribute('data-p-index') || rEl.getAttribute('aria-rowindex');
        var container = rEl.closest('.p-datatable, .ui-datatable, [role="grid"], .mat-mdc-table, .table-responsive') || (nameRowObj.table && nameRowObj.table.parentElement);
        if (container) {
          var siblings = allRows.filter(function(o) {
            return o.row !== rEl && container.contains(o.row);
          });
          if (ri) {
            for (var i = 0; i < siblings.length; i++) {
              var sri = siblings[i].row.getAttribute('data-ri') || siblings[i].row.getAttribute('data-p-index') || siblings[i].row.getAttribute('aria-rowindex');
              if (sri === ri && siblings[i].cells.length > 0) return siblings[i];
            }
          }
          var sameTable = nameRowObj.table ? allRows.filter(function(o) { return o.table === nameRowObj.table; }) : [];
          var idxInTable = sameTable.indexOf(nameRowObj);
          var otherTables = [];
          for (var j = 0; j < siblings.length; j++) {
            if (siblings[j].table && siblings[j].table !== nameRowObj.table && otherTables.indexOf(siblings[j].table) === -1) {
              otherTables.push(siblings[j].table);
            }
          }
          for (var t = 0; t < otherTables.length; t++) {
            var rowsInOther = allRows.filter(function(o) { return o.table === otherTables[t]; });
            if (idxInTable >= 0 && idxInTable < rowsInOther.length) {
              return rowsInOther[idxInTable];
            }
          }
        }
        return null;
      }
      function isNonGradeHeader(hFull) {
        return (
          hFull.indexOf('observ') !== -1 ||
          hFull.indexOf('coment') !== -1 ||
          hFull.indexOf('anotac') !== -1 ||
          hFull.indexOf('alumno') !== -1 ||
          hFull.indexOf('apellid') !== -1 ||
          hFull.indexOf('nombre') !== -1 ||
          hFull.indexOf('nie') !== -1 ||
          hFull.indexOf('foto') !== -1 ||
          hFull.indexOf('avatar') !== -1 ||
          hFull.indexOf('unidad') !== -1 ||
          hFull.indexOf('grupo') !== -1 ||
          hFull.indexOf('seguim') !== -1 ||
          hFull.indexOf('asisten') !== -1 ||
          hFull.indexOf('faltas') !== -1 ||
          hFull.indexOf('retras') !== -1 ||
          hFull.indexOf('justif') !== -1 ||
          hFull.indexOf('accion') !== -1
        );
      }
      function isExplicitNavigationCell(cell) {
        if (!cell) return false;
        if (cell.querySelector('.p-cell-editor, .ui-cell-editor, .p-editable-column, [contenteditable], input, select, textarea')) {
          return false;
        }
        var link = cell.querySelector('a, [href], [role="link"]');
        if (link) return true;
        var oc = String(cell.getAttribute('onclick') || '');
        if (/jsfcljs|PrimeFaces\.ab|Adf|location|submit|naveg|detalle|irA|modal|dialog|evalua|calific|nota/i.test(oc)) return true;
        var innerWithOc = cell.querySelector('[onclick]');
        if (innerWithOc) {
          var ioc = String(innerWithOc.getAttribute('onclick') || '');
          if (/jsfcljs|PrimeFaces\.ab|Adf|location|submit|naveg|detalle|irA|modal|dialog|evalua|calific|nota/i.test(ioc)) return true;
        }
        var actionEls = cell.querySelectorAll('button, [role="button"], .btn, .p-button, .ui-button');
        for (var i = 0; i < actionEls.length; i++) {
          var btn = actionEls[i];
          if (!isVisible(btn)) continue;
          var bTxt = cleanRawLabel(btn.innerText || btn.textContent || '');
          var bMeta = norm((btn.getAttribute('aria-label') || '') + ' ' + (btn.getAttribute('title') || ''));
          var bCls = String(btn.className || '');
          if (/elimin|borr/.test(bMeta)) continue;
          if (
            bTxt === '+' ||
            /^[+\u270e\u270f]$/.test(bTxt) ||
            /evalua|calific|anadir|agregar|editar|modificar|abrir|ficha|nota|detalle/.test(bMeta) ||
            /plus|pencil|edit|pen|note|add/i.test(bCls) ||
            btn.querySelector('i[class*="plus"], i[class*="pencil"], i[class*="edit"], i[class*="pen"], svg, .pi-plus, .pi-pencil, .fa-plus, .fa-pencil')
          ) {
            return true;
          }
        }
        var directIcon = cell.querySelector('i[class*="plus"], i[class*="pencil"], i[class*="edit"], .pi-plus, .pi-pencil, .fa-plus, .fa-pencil');
        if (directIcon && isVisible(directIcon)) return true;
        var cellTxt = cleanRawLabel(cell.innerText || cell.textContent || '');
        if (cellTxt === '+') return true;
        return false;
      }
      function isIgnorableActionOrOrdinalCell(cell, cellRaw, al) {
        var nCell = norm(cellRaw);
        if (al && matchStudentInText(nCell, cellRaw, al)) return true;
        var ctrls = getEditableControls(cell);
        if (ctrls.length > 0) return false;
        if (/^\d{1,3}\.?$/.test(cellRaw.trim()) && parseInt(cellRaw.trim(), 10) > 10) return true;
        if (cell.querySelector('img') && !nCell && !cell.querySelector('.p-cell-editor, .ui-cell-editor') && !isExplicitNavigationCell(cell)) return true;
        var btns = cell.querySelectorAll('button, a');
        if (btns.length > 0 && !nCell && !cell.querySelector('.p-cell-editor, .ui-cell-editor')) {
          var lbl = norm((btns[0].getAttribute('aria-label') || '') + ' ' + (btns[0].getAttribute('title') || ''));
          if (lbl.indexOf('elimin') !== -1 || lbl.indexOf('borr') !== -1) return true;
        }
        return false;
      }
      function extractGradeCells(rowObj, al) {
        var headerInfo = buildTableHeaderInfo(rowObj.table);
        var cells = rowObj.cells;
        var list = [];
        var colCursor = 0;
        for (var i = 0; i < cells.length; i++) {
          var cell = cells[i];
          var cs = parseInt(cell.getAttribute('colspan') || '1', 10) || 1;
          var hEntry = colCursor < headerInfo.length ? headerInfo[colCursor] : { raw: '', norm: '' };
          var raw = getRowText(cell);
          var ctrls = getEditableControls(cell);
          var extraRaw = cleanRawLabel(
            (cell.getAttribute('aria-label') || '') + ' ' +
            (cell.getAttribute('title') || '') + ' ' +
            (cell.getAttribute('data-title') || '') + ' ' +
            (cell.getAttribute('data-label') || '') + ' ' +
            (cell.getAttribute('data-field') || '')
          );
          var extraNorm = norm(extraRaw);
          var hFull = (hEntry.norm + ' ' + extraNorm).trim();
          var hRawFull = (hEntry.raw || extraRaw || ('Columna ' + (list.length + 1))).trim();
          if (!isVisible(cell)) {
            colCursor += cs;
            continue;
          }
          if (ctrls.length > 0) {
            for (var k = 0; k < ctrls.length; k++) {
              var cEl = ctrls[k];
              var ctrlMeta = norm(
                (cEl.getAttribute('aria-label') || '') + ' ' +
                (cEl.getAttribute('placeholder') || '') + ' ' +
                (cEl.getAttribute('name') || '') + ' ' +
                (cEl.getAttribute('id') || '')
              );
              var hItem = (hFull + ' ' + ctrlMeta).trim();
              if (hItem.indexOf('observ') !== -1 || hItem.indexOf('coment') !== -1 || hItem.indexOf('busc') !== -1 || hItem.indexOf('seguim') !== -1) continue;
              list.push({
                cell: cell,
                control: cEl,
                headerNorm: hItem,
                headerRaw: hRawFull,
                colIndex: colCursor,
                clickable: false,
                navLike: false
              });
            }
          } else if (!isNonGradeHeader(hFull) && !isIgnorableActionOrOrdinalCell(cell, raw, al)) {
            var navLike = isExplicitNavigationCell(cell);
            var looksGradeHeader = (
              hFull.indexOf('nota') !== -1 ||
              hFull.indexOf('calif') !== -1 ||
              hFull.indexOf('valor') !== -1 ||
              hFull.indexOf('punt') !== -1 ||
              hFull.indexOf('criter') !== -1 ||
              hFull.indexOf('situacion') !== -1 ||
              hFull.indexOf('actividad') !== -1 ||
              /\d/.test(hFull)
            );
            var hasEditorClass = Boolean(
              cell.querySelector('.p-cell-editor, .ui-cell-editor, .p-editable-column, [contenteditable], input, select') ||
              (cell.className && /editable|calif|nota|grade|cell/i.test(String(cell.className)))
            );
            var looksEmptyOrNumeric = !raw.trim() || /^[-—–\s]+$/.test(raw.trim()) || /^\d{1,2}([.,]\d{1,2})?$/.test(raw.trim());
            if (looksGradeHeader || hasEditorClass || looksEmptyOrNumeric || navLike) {
              list.push({
                cell: cell,
                control: null,
                headerNorm: hFull,
                headerRaw: hRawFull,
                colIndex: colCursor,
                clickable: true,
                navLike: navLike
              });
            }
          }
          colCursor += cs;
        }
        return list;
      }
      function getStudentGradeCells(rowObj, allRows, al) {
        var direct = extractGradeCells(rowObj, al);
        if (direct.length > 0) return direct;
        var partner = resolvePartnerDataRow(rowObj, allRows);
        if (partner) {
          var fromPartner = extractGradeCells(partner, al);
          if (fromPartner.length > 0) return fromPartner;
        }
        return [];
      }
      function buildDetectedColumnsList(sampleGradeCells, CFG) {
        var cols = [];
        for (var i = 0; i < sampleGradeCells.length; i++) {
          var gc = sampleGradeCells[i];
          var suggested = false;
          if (CFG.criterioSeleccionado && CFG.criterioSeleccionado !== '__ALL__') {
            suggested = headerMatchesCriterion(gc.headerNorm, CFG.criterioSeleccionado);
          } else if (CFG.criterioSeleccionado === '__ALL__' && Array.isArray(CFG.criteriosActividad)) {
            for (var ci = 0; ci < CFG.criteriosActividad.length; ci++) {
              if (headerMatchesCriterion(gc.headerNorm, CFG.criteriosActividad[ci])) {
                suggested = true;
                break;
              }
            }
          }
          if (!suggested && CFG.actividadNombre) {
            suggested = headerMatchesActivity(gc.headerNorm, CFG.actividadNombre);
          }
          cols.push({
            indice: i + 1,
            titulo: cleanRawLabel(gc.headerRaw || ('Columna ' + (i + 1))),
            headerNorm: gc.headerNorm || '',
            tipo: gc.control ? 'EDITABLE_ABIERTA' : (gc.navLike ? 'NAVEGACION' : 'EDITOR_CLIC'),
            coincideSugerido: suggested
          });
        }
        return cols;
      }
      function findSingleStudentOnPage(roots, alumnos) {
        if (!alumnos || alumnos.length === 0) return null;
        for (var r0 = 0; r0 < roots.length; r0++) {
          var resEx = extractActiveStudentFromScope(roots[r0].body || roots[r0], alumnos);
          if (resEx.student) return resEx;
        }
        return { student: null, selectorEl: null };
      }
      function getControlContextText(ctrl, stopRoot, selectorEl, alumnos) {
        var parts = [];
        var doc = ctrl.ownerDocument || document;
        var pairedModalLabel = null;
        if (ctrl.id && String(ctrl.id).indexOf('X_CRIEVACOMBAS_') === 0) {
          var labelScope = (stopRoot && stopRoot.querySelectorAll) ? stopRoot : doc;
          var criInputs = labelScope.querySelectorAll('input[id^="X_CRIEVACOMBAS_"]');
          var criLabels = labelScope.querySelectorAll('label[for^="MODALTAREA"]');
          if ((criInputs.length === 0 || criLabels.length === 0) && labelScope !== doc && doc.querySelectorAll) {
            criInputs = doc.querySelectorAll('input[id^="X_CRIEVACOMBAS_"]');
            criLabels = doc.querySelectorAll('label[for^="MODALTAREA"]');
          }
          var criIdx = Array.prototype.indexOf.call(criInputs, ctrl);
          if (criIdx >= 0 && criIdx < criLabels.length) {
            pairedModalLabel = criLabels[criIdx];
            parts.push(pairedModalLabel.textContent || getVisibleActiveText(pairedModalLabel) || '');
          }
        }
        if (ctrl.id) {
          try {
            var lbl = doc.querySelector('label[for="' + String(ctrl.id).replace(/"/g, '\\"') + '"]');
            if (lbl) parts.push(lbl.textContent || getVisibleActiveText(lbl));
          } catch (e) {}
        }
        parts.push(ctrl.getAttribute('aria-label') || '');
        parts.push(ctrl.getAttribute('placeholder') || '');
        parts.push(ctrl.getAttribute('title') || '');
        parts.push(ctrl.getAttribute('name') || '');
        if (!pairedModalLabel) {
          var bestBox = null;
          var cur = ctrl.parentElement;
          for (var depth = 0; depth < 5 && cur; depth++) {
            if (cur.tagName === 'BODY' || cur.tagName === 'HTML') break;
            if (selectorEl && cur.contains(selectorEl)) break;
            var gradeCnt = countGradeControlsInScope(cur, alumnos);
            if (gradeCnt <= 1) {
              bestBox = cur;
            } else {
              break;
            }
            if (cur === stopRoot) break;
            cur = cur.parentElement;
          }
          if (bestBox) {
            parts.push(getVisibleActiveText(bestBox));
          } else {
            var fallbackBox = ctrl.closest('tr, .form-group, .mat-mdc-form-field, .p-field, .ui-g, li, [role="row"], td');
            if (fallbackBox) parts.push(getVisibleActiveText(fallbackBox));
          }
        }
        return norm(parts.join(' '));
      }
      function isCommentOrObservationControl(el) {
        if (!el) return false;
        var idStr = String(el.id || '');
        if (idStr.indexOf('X_CRIEVACOMBAS_') === 0) return false;
        var tag = (el.tagName || '').toLowerCase();
        if (tag === 'textarea') return true;
        var ownMeta = norm(
          (el.getAttribute('aria-label') || '') + ' ' +
          (el.getAttribute('placeholder') || '') + ' ' +
          (el.getAttribute('title') || '') + ' ' +
          (el.getAttribute('name') || '') + ' ' +
          idStr
        );
        if (ownMeta.indexOf('observ') !== -1 || ownMeta.indexOf('coment') !== -1 || ownMeta.indexOf('anotac') !== -1) {
          return true;
        }
        if (idStr) {
          var doc = el.ownerDocument || document;
          try {
            var lbl = doc.querySelector('label[for="' + idStr.replace(/"/g, '\\"') + '"]');
            if (lbl) {
              var lNorm = norm(lbl.textContent || getVisibleActiveText(lbl) || '');
              if (lNorm && lNorm.length <= 35 && parseSenecaAreaCodes(lNorm).length === 0) {
                if (lNorm.indexOf('observ') !== -1 || lNorm.indexOf('coment') !== -1 || lNorm.indexOf('anotac') !== -1) {
                  return true;
                }
              }
            }
          } catch (e) {}
        }
        return false;
      }
      function collectModalGradeControls(scopes, stopRoot, selectorEl, alumnos) {
        var rawCandidates = [];
        for (var r = 0; r < scopes.length; r++) {
          var ctrls = getEditableControls(scopes[r]);
          for (var i = 0; i < ctrls.length; i++) {
            var c = ctrls[i];
            if (isSearchOrFilterControl(c) || isStudentSelectorControl(c, alumnos)) continue;
            if (isCommentOrObservationControl(c)) continue;
            rawCandidates.push({ control: c, scope: stopRoot || scopes[r] });
          }
        }
        var senecaCri = rawCandidates.filter(function(item) {
          return item.control.id && String(item.control.id).indexOf('X_CRIEVACOMBAS_') === 0;
        });
        var finalList = senecaCri.length > 0 ? senecaCri : rawCandidates;
        var result = [];
        for (var j = 0; j < finalList.length; j++) {
          var ctrl = finalList[j].control;
          var ctx = getControlContextText(ctrl, finalList[j].scope, selectorEl, alumnos);
          var idLabel = ctrl.id ? ('#' + ctrl.id) : (ctrl.getAttribute('name') || (ctrl.tagName || 'input').toLowerCase());
          result.push({
            control: ctrl,
            ctx: ctx,
            debugLabel: idLabel + (ctx ? (': ' + ctx.slice(0, 40)) : '')
          });
        }
        return result;
      }
      function describeModalControls(ctrlItems) {
        if (!ctrlItems || ctrlItems.length === 0) return '(ninguna)';
        return ctrlItems.map(function(it, idx) {
          return (idx + 1) + ') ' + it.debugLabel;
        }).join(' | ');
      }
      function scanSenecaScreen(CFG, includeShadows) {
        var collected = collectRoots(Boolean(includeShadows));
        var alumnos = prepareStudentsCache(Array.isArray(CFG.alumnos) ? CFG.alumnos : []);
        var activeModal = findActiveStudentModal(collected.roots, alumnos);
        if (activeModal) {
          return {
            modoPantalla: 'FICHA_ALUMNO',
            columnas: [],
            alumnosEnTabla: 1,
            alumnoDetectadoEnFicha: activeModal.studentObj.nombreSeneca,
            puedeAvanzarEnFicha: Boolean(activeModal.nextBtn),
            _collected: collected,
            _allRows: [],
            _singleStudentObj: activeModal.studentObj,
            _activeModalEl: activeModal.modalEl,
            _selectorEl: activeModal.selectorEl,
            _nextBtn: activeModal.nextBtn
          };
        }
        var allRows = collectAllRows(collected.roots);
        var matchedStudents = 0;
        var bestSampleCells = [];
        var anyOpenControls = 0;
        var anyExplicitNav = 0;
        var anyClickable = 0;
        for (var a = 0; a < alumnos.length; a++) {
          var al = alumnos[a];
          for (var r = 0; r < allRows.length; r++) {
            if (matchStudentInText(allRows[r].normText, allRows[r].rawText, al)) {
              matchedStudents++;
              var gc = getStudentGradeCells(allRows[r], allRows, al);
              if (gc.length > bestSampleCells.length) bestSampleCells = gc;
              for (var k = 0; k < gc.length; k++) {
                if (gc[k].control) anyOpenControls++;
                else {
                  anyClickable++;
                  if (gc[k].navLike) anyExplicitNav++;
                }
              }
              break;
            }
          }
        }
        var columnas = buildDetectedColumnsList(bestSampleCells, CFG);
        var singleInfo = matchedStudents <= 1 ? findSingleStudentOnPage(collected.roots, alumnos) : null;
        var singleStudent = singleInfo && singleInfo.student ? singleInfo.student : null;
        var selectorEl = singleInfo ? singleInfo.selectorEl : null;
        var pageEditControls = 0;
        for (var rIdx = 0; rIdx < collected.roots.length; rIdx++) {
          pageEditControls += countGradeControlsInScope(collected.roots[rIdx], alumnos);
        }
        var pageNextBtn = singleStudent ? findModalNextButton(collected.roots[0], selectorEl) : null;
        var modo = 'NO_DETECTADO';
        if (matchedStudents >= 2) {
          if (anyOpenControls === 0 && anyExplicitNav > 0 && anyExplicitNav >= anyClickable) {
            modo = 'NAVEGACION_POR_ALUMNO';
          } else if (anyOpenControls > 0 || anyClickable > 0) {
            modo = 'MULTI_ALUMNO';
          }
        } else if (singleStudent && pageEditControls > 0) {
          modo = 'FICHA_ALUMNO';
        } else if (matchedStudents === 1 && (anyOpenControls > 0 || anyClickable > 0)) {
          if (anyOpenControls === 0 && anyExplicitNav > 0) {
            modo = pageEditControls > 0 ? 'FICHA_ALUMNO' : 'NAVEGACION_POR_ALUMNO';
          } else {
            modo = 'MULTI_ALUMNO';
          }
        }
        return {
          modoPantalla: modo,
          columnas: columnas,
          alumnosEnTabla: matchedStudents,
          alumnoDetectadoEnFicha: singleStudent ? singleStudent.nombreSeneca : null,
          puedeAvanzarEnFicha: Boolean(modo === 'FICHA_ALUMNO' && pageNextBtn),
          _collected: collected,
          _allRows: allRows,
          _singleStudentObj: singleStudent,
          _activeModalEl: null,
          _selectorEl: selectorEl,
          _nextBtn: pageNextBtn
        };
      }
      function pickSingleTarget(gradeCells, CFG) {
        if (!gradeCells || gradeCells.length === 0) return { target: null, ambiguous: false };
        if (CFG.columnaIndice > 0) {
          if (CFG.columnaIndice <= gradeCells.length) {
            return { target: gradeCells[CFG.columnaIndice - 1], ambiguous: false };
          }
          return { target: null, ambiguous: false };
        }
        if (gradeCells.length === 1) {
          return { target: gradeCells[0], ambiguous: false };
        }
        for (var i = 0; i < gradeCells.length; i++) {
          if (headerMatchesCriterion(gradeCells[i].headerNorm, CFG.criterioSeleccionado)) {
            return { target: gradeCells[i], ambiguous: false };
          }
        }
        if (CFG.actividadNombre) {
          var actMatches = [];
          for (var j = 0; j < gradeCells.length; j++) {
            if (headerMatchesActivity(gradeCells[j].headerNorm, CFG.actividadNombre)) {
              actMatches.push(gradeCells[j]);
            }
          }
          if (actMatches.length === 1) {
            return { target: actMatches[0], ambiguous: false };
          }
        }
        var notaCandidates = gradeCells.filter(function(gc) {
          return gc.headerNorm.indexOf('nota') !== -1 || gc.headerNorm.indexOf('calif') !== -1;
        });
        if (notaCandidates.length === 1) {
          return { target: notaCandidates[0], ambiguous: false };
        }
        return { target: null, ambiguous: true };
      }
      function normalizeValueForInput(el, val) {
        var raw = String(val);
        if ((el.tagName || '').toLowerCase() === 'input') {
          var tp = (el.getAttribute('type') || 'text').toLowerCase();
          if (tp === 'number') {
            return raw.replace(',', '.');
          }
        }
        return raw;
      }
      function applyControlValue(el, val, cellForStyle, skipEnter) {
        var doc = el.ownerDocument || document;
        var win = doc.defaultView || window;
        var tag = (el.tagName || '').toLowerCase();
        var finalVal = normalizeValueForInput(el, val);
        try { el.focus(); } catch (e) {}
        if (tag === 'select') {
          var opts = el.options || [];
          var targetDot = String(val).replace(',', '.');
          var targetComma = String(val).replace('.', ',');
          var targetInt = String(Math.round(parseFloat(targetDot)));
          var matched = false;
          for (var i = 0; i < opts.length; i++) {
            var txt = (opts[i].text || '').trim();
            var oval = (opts[i].value || '').trim();
            if (txt === val || oval === val || txt === targetDot || oval === targetDot ||
                txt === targetComma || oval === targetComma || txt === targetInt || oval === targetInt) {
              el.selectedIndex = i;
              matched = true;
              break;
            }
          }
          if (!matched) return false;
        } else if (String(el.getAttribute && el.getAttribute('contenteditable') || '').toLowerCase() === 'true') {
          el.textContent = finalVal;
        } else {
          var proto = tag === 'textarea' ? win.HTMLTextAreaElement.prototype : win.HTMLInputElement.prototype;
          var desc = proto ? Object.getOwnPropertyDescriptor(proto, 'value') : null;
          if (desc && desc.set) {
            desc.set.call(el, finalVal);
          } else {
            el.value = finalVal;
          }
        }
        try { el.dispatchEvent(new win.Event('input', { bubbles: true })); } catch (e) {}
        try { el.dispatchEvent(new win.Event('change', { bubbles: true })); } catch (e) {}
        if (!skipEnter) {
          try { el.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
          try { el.dispatchEvent(new win.KeyboardEvent('keyup', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
        }
        try { el.dispatchEvent(new win.Event('blur', { bubbles: true })); } catch (e) {}
        var paintTarget = cellForStyle || el;
        try {
          el.style.backgroundColor = '#DCFCE7';
          el.style.outline = '2px solid #16A34A';
          el.style.color = '#14532D';
          if (paintTarget && paintTarget !== el) {
            paintTarget.style.backgroundColor = '#DCFCE7';
            paintTarget.style.outline = '2px solid #16A34A';
          }
        } catch (e) {}
        return true;
      }
      function dispatchClickSequence(target, useDblClick) {
        if (!target) return;
        var doc = target.ownerDocument || document;
        var win = doc.defaultView || window;
        try {
          if (typeof target.scrollIntoView === 'function') {
            target.scrollIntoView({ block: 'nearest', inline: 'nearest' });
          }
        } catch (e) {}
        var evts = ['pointerdown', 'mousedown', 'pointerup', 'mouseup'];
        var hasNativeClick = (typeof target.click === 'function');
        if (!hasNativeClick) evts.push('click');
        for (var i = 0; i < evts.length; i++) {
          try {
            var EvtCtor = evts[i].indexOf('pointer') === 0 && win.PointerEvent ? win.PointerEvent : win.MouseEvent;
            target.dispatchEvent(new EvtCtor(evts[i], { bubbles: true, cancelable: true, view: win }));
          } catch (e) {
            try { target.dispatchEvent(new win.Event(evts[i], { bubbles: true })); } catch (e2) {}
          }
        }
        if (hasNativeClick) {
          try { target.click(); } catch (e) {}
        }
        if (useDblClick) {
          try {
            var DblCtor = win.MouseEvent || win.Event;
            target.dispatchEvent(new DblCtor('dblclick', { bubbles: true, cancelable: true, view: win }));
          } catch (e) {}
        }
        try { if (typeof target.focus === 'function') target.focus(); } catch (e) {}
      }
      function findSpawnedControl(cell, doc, beforeActive) {
        var inside = getEditableControls(cell);
        if (inside.length > 0) return inside[0];
        try {
          var active = doc.activeElement;
          if (active && active !== doc.body && isEditableControl(active) && !isSearchOrFilterControl(active)) {
            if (cell.contains(active) || (cell.parentElement && cell.parentElement.contains(active)) || (active !== beforeActive)) {
              return active;
            }
          }
        } catch (e) {}
        return null;
      }
      function activateAndFillCell(cellInfo, val, doneCb) {
        if (cellInfo.control) {
          var okSync = applyControlValue(cellInfo.control, val, cellInfo.cell);
          doneCb(okSync, false);
          return;
        }
        var cell = cellInfo.cell;
        var doc = cell.ownerDocument || document;
        var beforeActive = null;
        try { beforeActive = doc.activeElement; } catch (e) {}
        var innerClickable = cell.querySelector('.p-cell-editor, .ui-cell-editor, input, select, button, [role="button"], a, [href], [onclick], span, div') || cell;
        dispatchClickSequence(innerClickable, false);
        if (innerClickable !== cell) dispatchClickSequence(cell, false);
        var immediate = findSpawnedControl(cell, doc, beforeActive);
        if (immediate) {
          var okImm = applyControlValue(immediate, val, cell);
          doneCb(okImm, true);
          return;
        }
        var elapsed = 0;
        var triedDbl = false;
        function pollEditor() {
          var ctrl = findSpawnedControl(cell, doc, beforeActive);
          if (ctrl) {
            var ok = applyControlValue(ctrl, val, cell);
            doneCb(ok, true);
            return;
          }
          if (elapsed >= 90 && !triedDbl) {
            triedDbl = true;
            dispatchClickSequence(innerClickable, true);
          }
          if (elapsed >= 320) {
            var listItems = doc.querySelectorAll('.p-dropdown-item, .ui-selectonemenu-item, [role="option"]');
            var targetDot = String(val).replace(',', '.');
            var targetComma = String(val).replace('.', ',');
            var targetInt = String(Math.round(parseFloat(targetDot)));
            for (var li = 0; li < listItems.length; li++) {
              if (!isVisible(listItems[li])) continue;
              var txt = (listItems[li].innerText || listItems[li].textContent || '').trim();
              if (txt === val || txt === targetDot || txt === targetComma || txt === targetInt) {
                dispatchClickSequence(listItems[li], false);
                try {
                  cell.style.backgroundColor = '#DCFCE7';
                  cell.style.outline = '2px solid #16A34A';
                } catch (e) {}
                doneCb(true, true);
                return;
              }
            }
            doneCb(false, true);
            return;
          }
          elapsed += 40;
          setTimeout(pollEditor, 40);
        }
        setTimeout(pollEditor, 40);
      }
      function showPageToast(msg, isWarning) {
        try {
          var prev = document.getElementById('cz-seneca-toast');
          if (prev) prev.remove();
          var box = document.createElement('div');
          box.id = 'cz-seneca-toast';
          var styleBg = isWarning
            ? 'background:#92400E;color:#FEF3C7;border:2px solid #F59E0B;'
            : 'background:#0F172A;color:#F8FAFC;';
          var duration = isWarning ? 12000 : 7000;
          box.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:999999;' + styleBg + 'padding:12px 16px;border-radius:10px;font-family:sans-serif;font-size:13px;font-weight:' + (isWarning ? '700' : '500') + ';box-shadow:0 8px 24px rgba(0,0,0,0.35);max-width:400px;line-height:1.4;';
          box.innerText = msg;
          if (document.body) {
            document.body.appendChild(box);
            setTimeout(function() { if (box.parentNode) box.remove(); }, duration);
          }
        } catch (e) {}
      }
      function openStudentCellInGrid(CFG) {
        var scan = scanSenecaScreen(CFG);
        if (scan.modoPantalla === 'FICHA_ALUMNO') {
          return {
            ok: true,
            openedStudent: scan.alumnoDetectadoEnFicha,
            alreadyModal: true
          };
        }
        var allRows = scan._allRows;
        var targetName = norm(CFG.targetStudentName || '');
        var alumnos = Array.isArray(CFG.alumnos) ? CFG.alumnos : [];
        var chosenAl = null;
        for (var i = 0; i < alumnos.length; i++) {
          if (!targetName || norm(alumnos[i].nombreSeneca) === targetName || norm(alumnos[i].nombreCompleto) === targetName) {
            chosenAl = alumnos[i];
            break;
          }
        }
        if (!chosenAl) {
          return { ok: false, mensajeError: 'No se encontró al alumno seleccionado en la lista.' };
        }
        var rowObj = null;
        for (var r = 0; r < allRows.length; r++) {
          if (matchStudentInText(allRows[r].normText, allRows[r].rawText, chosenAl)) {
            rowObj = allRows[r];
            break;
          }
        }
        if (!rowObj) {
          return { ok: false, mensajeError: 'No aparece ' + chosenAl.nombreSeneca + ' en la tabla actual.' };
        }
        var gradeCells = getStudentGradeCells(rowObj, allRows, chosenAl);
        var picked = pickSingleTarget(gradeCells, CFG);
        if (!picked.target) {
          return { ok: false, mensajeError: 'Elige la columna concreta de la actividad antes de abrir la ficha.' };
        }
        var cell = picked.target.cell;
        var linkOrTarget =
          cell.querySelector('button, [role="button"], a, [href], [role="link"], [onclick]') ||
          cell.querySelector('i, svg, span, div') ||
          cell;
        dispatchClickSequence(linkOrTarget, false);
        return { ok: true, openedStudent: chosenAl.nombreSeneca };
      }
      function fillSingleStudentScreen(scan, CFG) {
        var al = scan._singleStudentObj;
        var alumnos = Array.isArray(CFG.alumnos) ? CFG.alumnos : [];
        var notasMap = (al && al.notas) || {};
        var isAll = CFG.criterioSeleccionado === '__ALL__';
        var scopes = scan._activeModalEl ? [scan._activeModalEl] : scan._collected.roots;
        var puedeAvanzar = Boolean(scan.puedeAvanzarEnFicha || scan._nextBtn);

        var allCtrls = collectModalGradeControls(scopes, scan._activeModalEl, scan._selectorEl, alumnos);
        var debugBoxes = describeModalControls(allCtrls);

        if (isAll) {
          var criteriosAct = Array.isArray(CFG.criteriosActividad) ? CFG.criteriosActividad : [];
          var filledVals = [];
          var totalConNotaAll = 0;
          var usedCtrls = [];
          var pendingUnmatched = [];
          for (var ci = 0; ci < criteriosAct.length; ci++) {
            var cod = criteriosAct[ci];
            var v = notasMap[cod];
            if (!v) continue;
            totalConNotaAll++;
            var matchedCtrl = null;
            for (var m = 0; m < allCtrls.length; m++) {
              if (usedCtrls.indexOf(allCtrls[m].control) !== -1) continue;
              if (headerMatchesCriterion(allCtrls[m].ctx, cod)) {
                matchedCtrl = allCtrls[m].control;
                break;
              }
            }
            if (matchedCtrl) {
              if (applyControlValue(matchedCtrl, v, matchedCtrl.closest ? matchedCtrl.closest('td, .form-group, .p-field, .criterio-row') : null, true)) {
                usedCtrls.push(matchedCtrl);
                filledVals.push(v);
              }
            } else {
              pendingUnmatched.push({ cod: cod, val: v, idxAct: ci });
            }
          }
          if (pendingUnmatched.length > 0) {
            var remainingCtrls = allCtrls.filter(function(item) {
              return usedCtrls.indexOf(item.control) === -1;
            });
            if (remainingCtrls.length === 1 && pendingUnmatched.length === 1 && allCtrls.length === 1) {
              var onlyCtrl = remainingCtrls[0].control;
              if (applyControlValue(onlyCtrl, pendingUnmatched[0].val, onlyCtrl.closest ? onlyCtrl.closest('td, .form-group, .p-field, .criterio-row') : null, true)) {
                usedCtrls.push(onlyCtrl);
                filledVals.push(pendingUnmatched[0].val);
              }
            } else if (allCtrls.length === criteriosAct.length && pendingUnmatched.length > 0) {
              for (var pm = 0; pm < pendingUnmatched.length; pm++) {
                var posCtrl = allCtrls[pendingUnmatched[pm].idxAct] ? allCtrls[pendingUnmatched[pm].idxAct].control : null;
                if (posCtrl && usedCtrls.indexOf(posCtrl) === -1 && applyControlValue(posCtrl, pendingUnmatched[pm].val, posCtrl.closest ? posCtrl.closest('td, .form-group, .p-field, .criterio-row') : null, true)) {
                  usedCtrls.push(posCtrl);
                  filledVals.push(pendingUnmatched[pm].val);
                }
              }
            } else if (remainingCtrls.length === pendingUnmatched.length) {
              for (var pm2 = 0; pm2 < pendingUnmatched.length; pm2++) {
                var ordCtrl = remainingCtrls[pm2].control;
                if (applyControlValue(ordCtrl, pendingUnmatched[pm2].val, ordCtrl.closest ? ordCtrl.closest('td, .form-group, .p-field, .criterio-row') : null, true)) {
                  usedCtrls.push(ordCtrl);
                  filledVals.push(pendingUnmatched[pm2].val);
                }
              }
            }
          }
          var okAll = filledVals.length > 0;
          if (okAll && CFG.mostrarToastEnPagina) {
            showPageToast('Cuaderno de Zambrano: ' + al.nombreSeneca + ' -> ' + filledVals.join(' · ') + '. Pulsa Guardar o cambia de alumno.');
          }
          return {
            ok: okAll,
            totalConNota: totalConNotaAll,
            rellenados: filledVals.length,
            sinNotaLocal: totalConNotaAll === 0 ? 1 : 0,
            noEncontrados: okAll ? [] : [al.nombreSeneca],
            multiplesColumnas: !okAll && allCtrls.length > 1,
            maxColumnasDetectadas: allCtrls.length,
            filasTablaDetectadas: 1,
            celdasActivadas: 0,
            modoPantalla: 'FICHA_ALUMNO',
            alumnoDetectadoEnFicha: al.nombreSeneca,
            notaEnFicha: filledVals.join(' · ') || null,
            puedeAvanzarEnFicha: puedeAvanzar,
            columnasDetectadas: scan.columnas,
            mensajeError: totalConNotaAll === 0
              ? (al.nombreSeneca + ' no tiene notas locales para los criterios de esta actividad.')
              : (okAll ? null : ('Ficha de ' + al.nombreSeneca + ' detectada, pero no se identificó la casilla de criterio (' + allCtrls.length + ' detectada(s): ' + debugBoxes + ').'))
          };
        }

        var valSingle = notasMap[CFG.criterioSeleccionado];
        if (!valSingle) {
          return {
            ok: false,
            totalConNota: 0,
            rellenados: 0,
            sinNotaLocal: 1,
            noEncontrados: [],
            multiplesColumnas: false,
            maxColumnasDetectadas: allCtrls.length,
            filasTablaDetectadas: 1,
            celdasActivadas: 0,
            modoPantalla: 'FICHA_ALUMNO',
            alumnoDetectadoEnFicha: al.nombreSeneca,
            puedeAvanzarEnFicha: puedeAvanzar,
            columnasDetectadas: scan.columnas,
            mensajeError: al.nombreSeneca + ' no tiene nota local para este criterio.'
          };
        }

        var targetCtrl = null;
        if (allCtrls.length === 1) {
          targetCtrl = allCtrls[0].control;
        } else if (allCtrls.length > 1) {
          for (var k = 0; k < allCtrls.length; k++) {
            if (headerMatchesCriterion(allCtrls[k].ctx, CFG.criterioSeleccionado)) {
              targetCtrl = allCtrls[k].control;
              break;
            }
          }
          if (!targetCtrl && CFG.actividadNombre) {
            for (var k2 = 0; k2 < allCtrls.length; k2++) {
              if (headerMatchesActivity(allCtrls[k2].ctx, CFG.actividadNombre)) {
                targetCtrl = allCtrls[k2].control;
                break;
              }
            }
          }
          if (!targetCtrl) {
            var notaCtrls = allCtrls.filter(function(item) {
              return item.ctx.indexOf('nota') !== -1 || item.ctx.indexOf('calif') !== -1;
            });
            if (notaCtrls.length === 1) targetCtrl = notaCtrls[0].control;
          }
          if (!targetCtrl && CFG.columnaIndice > 0 && CFG.columnaIndice <= allCtrls.length) {
            targetCtrl = allCtrls[CFG.columnaIndice - 1].control;
          }
          if (!targetCtrl && Array.isArray(CFG.criteriosActividad) && allCtrls.length === CFG.criteriosActividad.length) {
            var critPos = CFG.criteriosActividad.indexOf(CFG.criterioSeleccionado);
            if (critPos >= 0 && critPos < allCtrls.length) {
              targetCtrl = allCtrls[critPos].control;
            }
          }
        }
        var ok = Boolean(targetCtrl && applyControlValue(targetCtrl, valSingle, targetCtrl.closest ? targetCtrl.closest('td, .form-group, .p-field') : null, true));
        if (ok && CFG.mostrarToastEnPagina) {
          showPageToast('Cuaderno de Zambrano: ' + al.nombreSeneca + ' -> ' + valSingle + '. Pulsa Guardar en Séneca.');
        }
        return {
          ok: ok,
          totalConNota: 1,
          rellenados: ok ? 1 : 0,
          sinNotaLocal: 0,
          noEncontrados: ok ? [] : [al.nombreSeneca],
          multiplesColumnas: !ok && allCtrls.length > 1,
          maxColumnasDetectadas: allCtrls.length,
          filasTablaDetectadas: 1,
          celdasActivadas: 0,
          modoPantalla: 'FICHA_ALUMNO',
          alumnoDetectadoEnFicha: al.nombreSeneca,
          notaEnFicha: valSingle || null,
          puedeAvanzarEnFicha: puedeAvanzar,
          columnasDetectadas: scan.columnas,
          mensajeError: ok ? null : ('Ficha de ' + al.nombreSeneca + ' detectada, pero no se identificó la casilla exacta de nota (' + allCtrls.length + ' detectada(s): ' + debugBoxes + ').')
        };
      }
      function startSiguienteYVolcarJob(CFG) {
        var scan = scanSenecaScreen(CFG);
        if (scan.modoPantalla !== 'FICHA_ALUMNO' || !scan._nextBtn) {
          var noBtnRes = {
            ok: false,
            totalConNota: 1,
            rellenados: 0,
            sinNotaLocal: 0,
            noEncontrados: [],
            multiplesColumnas: false,
            maxColumnasDetectadas: 0,
            filasTablaDetectadas: 0,
            celdasActivadas: 0,
            modoPantalla: scan.modoPantalla,
            alumnoDetectadoEnFicha: scan.alumnoDetectadoEnFicha,
            puedeAvanzarEnFicha: Boolean(scan.puedeAvanzarEnFicha),
            columnasDetectadas: scan.columnas,
            mensajeError: 'No se detectó el botón siguiente (>) activo dentro de la ficha.'
          };
          var doneErr = {
            id: Date.now() + '_next_err',
            done: true,
            processed: 0,
            total: 1,
            rellenados: 0,
            progressText: 'Completado',
            result: noBtnRes
          };
          window.__CZ_SENECA_JOB__ = doneErr;
          return doneErr;
        }
        var alumnosCache = prepareStudentsCache(Array.isArray(CFG.alumnos) ? CFG.alumnos : []);
        var prevStudent = scan.alumnoDetectadoEnFicha || '';
        var prevNorm = norm(prevStudent);
        var modalEl = scan._activeModalEl || null;
        var state = {
          id: Date.now() + '_next_modal',
          done: false,
          processed: 0,
          total: 1,
          rellenados: 0,
          progressText: 'Pasando al siguiente alumno en Séneca...',
          result: null
        };
        window.__CZ_SENECA_JOB__ = state;
        dispatchClickSequence(scan._nextBtn, false);
        var elapsed = 0;
        var pollCount = 0;
        function pollNextModal() {
          if (window.__CZ_SENECA_JOB__ !== state) return;
          elapsed += 250;
          pollCount++;
          var newName = '';
          var modalOpen = true;
          var fast = modalEl ? readActiveModalStudentFast(modalEl, alumnosCache) : { alive: false, needsFullScan: true };
          if (fast.alive && fast.student) {
            newName = fast.student.nombreSeneca || '';
          } else if (fast.needsFullScan || !fast.alive || pollCount % 3 === 0) {
            var sNow = scanSenecaScreen(CFG);
            modalOpen = sNow.modoPantalla === 'FICHA_ALUMNO';
            if (sNow._activeModalEl) modalEl = sNow._activeModalEl;
            newName = sNow.alumnoDetectadoEnFicha || '';
          }
          var changed = modalOpen && newName && norm(newName) !== prevNorm;
          if (changed) {
            setTimeout(function() {
              if (window.__CZ_SENECA_JOB__ !== state) return;
              var sFinal = scanSenecaScreen(CFG);
              var resFill = sFinal.modoPantalla === 'FICHA_ALUMNO'
                ? fillSingleStudentScreen(sFinal, CFG)
                : {
                    ok: false,
                    totalConNota: 1,
                    rellenados: 0,
                    sinNotaLocal: 0,
                    noEncontrados: [],
                    multiplesColumnas: false,
                    maxColumnasDetectadas: 0,
                    filasTablaDetectadas: 0,
                    celdasActivadas: 0,
                    modoPantalla: sFinal.modoPantalla,
                    alumnoDetectadoEnFicha: sFinal.alumnoDetectadoEnFicha,
                    puedeAvanzarEnFicha: Boolean(sFinal.puedeAvanzarEnFicha),
                    columnasDetectadas: sFinal.columnas,
                    mensajeError: 'La ficha se cerró antes de poder rellenar la nota.'
                  };
              state.done = true;
              state.processed = 1;
              state.rellenados = resFill.rellenados || 0;
              state.progressText = 'Completado';
              state.result = resFill;
            }, 350);
            return;
          }
          if (elapsed >= 6000) {
            var sEnd = scanSenecaScreen(CFG);
            state.done = true;
            state.processed = 1;
            state.progressText = 'Completado';
            state.result = {
              ok: false,
              totalConNota: 1,
              rellenados: 0,
              sinNotaLocal: 0,
              noEncontrados: [],
              multiplesColumnas: false,
              maxColumnasDetectadas: 0,
              filasTablaDetectadas: 1,
              celdasActivadas: 0,
              modoPantalla: sEnd.modoPantalla,
              alumnoDetectadoEnFicha: sEnd.alumnoDetectadoEnFicha || prevStudent,
              puedeAvanzarEnFicha: Boolean(sEnd.puedeAvanzarEnFicha),
              columnasDetectadas: sEnd.columnas,
              mensajeError: 'No cambió al siguiente alumno al pulsar > (puede que sea el último de la lista).'
            };
            return;
          }
          setTimeout(pollNextModal, 250);
        }
        setTimeout(pollNextModal, 250);
        return state;
      }
      function startAutoModalJob(CFG) {
        var scan = scanSenecaScreen(CFG);
        if (scan.modoPantalla !== 'FICHA_ALUMNO') {
          var notModalRes = {
            ok: false,
            totalConNota: 0,
            rellenados: 0,
            sinNotaLocal: 0,
            noEncontrados: [],
            multiplesColumnas: false,
            maxColumnasDetectadas: 0,
            filasTablaDetectadas: 0,
            celdasActivadas: 0,
            modoPantalla: scan.modoPantalla,
            alumnoDetectadoEnFicha: scan.alumnoDetectadoEnFicha,
            puedeAvanzarEnFicha: Boolean(scan.puedeAvanzarEnFicha),
            esLoteFichas: true,
            guardadoModalPulsado: false,
            requiereConfirmacionTick: false,
            columnasDetectadas: scan.columnas,
            mensajeError: 'Abre primero la ficha modal del primer alumno en Séneca para usar el auto-volcado.'
          };
          var doneNotModal = {
            id: Date.now() + '_auto_err',
            done: true,
            processed: 0,
            total: 0,
            rellenados: 0,
            progressText: 'Completado',
            result: notModalRes
          };
          window.__CZ_SENECA_JOB__ = doneNotModal;
          return doneNotModal;
        }

        var alumnosArr = prepareStudentsCache(Array.isArray(CFG.alumnos) ? CFG.alumnos : []);
        var isAll = CFG.criterioSeleccionado === '__ALL__';
        var critsAct = Array.isArray(CFG.criteriosActividad) ? CFG.criteriosActividad : [];
        var totalConNotaCfg = 0;
        for (var ai = 0; ai < alumnosArr.length; ai++) {
          var nMap = alumnosArr[ai].notas || {};
          if (isAll) {
            for (var cj = 0; cj < critsAct.length; cj++) {
              if (nMap[critsAct[cj]]) { totalConNotaCfg++; break; }
            }
          } else if (nMap[CFG.criterioSeleccionado]) {
            totalConNotaCfg++;
          }
        }

        var selectOptsCount = 0;
        try {
          var selModal = (scan._activeModalEl && scan._activeModalEl.querySelector('#selecbuscadoralumnado')) ||
                         document.getElementById('selecbuscadoralumnado');
          if (selModal && selModal.options) {
            for (var oi = 0; oi < selModal.options.length; oi++) {
              if (cleanRawLabel(selModal.options[oi].text || selModal.options[oi].label || '')) {
                selectOptsCount++;
              }
            }
          }
        } catch (e) {}
        var estTotal = selectOptsCount > 0 ? selectOptsCount : alumnosArr.length;

        window.__CZ_SENECA_CANCEL__ = false;
        var state = {
          id: Date.now() + '_auto_modal',
          done: false,
          processed: 0,
          total: estTotal,
          rellenados: 0,
          celdasActivadas: 0,
          progressText: 'Iniciando auto-volcado de fichas...',
          result: null
        };
        window.__CZ_SENECA_JOB__ = state;

        var seenKeys = {};
        var missingNames = [];
        var sinNotaCnt = 0;
        var lastErrorMsg = null;
        var lastStudentName = scan.alumnoDetectadoEnFicha || '';
        var lastModalEl = scan._activeModalEl || null;

        function finishAuto(extraErr, lastScan, savedClicked, exitClicked) {
          if (state.done) return;
          var curScan = lastScan || null;
          if (!curScan) {
            try {
              curScan = scanSenecaScreen(CFG);
            } catch (eScan) {
              curScan = { modoPantalla: 'NO_DETECTADO', columnas: scan.columnas || [], puedeAvanzarEnFicha: false };
            }
          }
          var finalErr = (state.rellenados === 0)
            ? (extraErr || lastErrorMsg || 'No se pudo rellenar ninguna nota en las fichas recorridas.')
            : null;
          var tickWarn = state.rellenados > 0;
          var guardPulsado = Boolean(savedClicked);
          var salirPulsado = Boolean(exitClicked);
          if (CFG.mostrarToastEnPagina && tickWarn) {
            try {
              var msgToast;
              if (guardPulsado && salirPulsado) {
                msgToast = 'Cuaderno de Zambrano: ' + state.rellenados + ' ficha(s) rellenada(s). Se pulsó «Guardar y continuar» y «Salir» en el último alumno. IMPORTANTE: pulsa el botón del tick (✓) arriba a la derecha en la pantalla de alumnos y actividades o no se guardarán las notas.';
              } else if (guardPulsado) {
                msgToast = 'Cuaderno de Zambrano: ' + state.rellenados + ' ficha(s) rellenada(s) y «Guardar y continuar» pulsado en el último alumno. IMPORTANTE: sal de la ficha si sigue abierta y pulsa el botón del tick (✓) arriba a la derecha o no se guardarán las notas.';
              } else {
                msgToast = 'Cuaderno de Zambrano: ' + state.rellenados + ' ficha(s) rellenada(s). IMPORTANTE: pulsa «Guardar y continuar» y «Salir» en el último alumno, y después el tick (✓) arriba a la derecha o no se guardarán las notas.';
              }
              showPageToast(msgToast, true);
            } catch (eToast) {}
          }
          state.done = true;
          state.progressText = 'Completado';
          state.result = {
            ok: state.rellenados > 0,
            totalConNota: Math.max(state.rellenados, totalConNotaCfg),
            rellenados: state.rellenados,
            sinNotaLocal: sinNotaCnt,
            noEncontrados: missingNames,
            multiplesColumnas: false,
            maxColumnasDetectadas: 0,
            filasTablaDetectadas: state.processed,
            celdasActivadas: 0,
            modoPantalla: (curScan && curScan.modoPantalla) || 'NO_DETECTADO',
            alumnoDetectadoEnFicha: curScan && curScan.modoPantalla === 'FICHA_ALUMNO'
              ? (curScan.alumnoDetectadoEnFicha || lastStudentName || null)
              : null,
            notaEnFicha: state.rellenados + '/' + state.processed + ' fichas',
            puedeAvanzarEnFicha: Boolean(curScan && curScan.puedeAvanzarEnFicha),
            esLoteFichas: true,
            guardadoModalPulsado: guardPulsado,
            salirModalPulsado: salirPulsado,
            requiereConfirmacionTick: tickWarn,
            columnasDetectadas: (curScan && curScan.columnas) || scan.columnas || [],
            mensajeError: finalErr
          };
        }

        function findActiveDialogScope(sRef) {
          try {
            var scope = (sRef && sRef._activeModalEl) || lastModalEl;
            if (scope && scope.isConnected !== false && isVisibleFast(scope)) {
              return scope;
            }
            var collectedEnd = (sRef && sRef._collected) || collectRoots(false);
            for (var ri = 0; ri < collectedEnd.roots.length; ri++) {
              var dlg = collectedEnd.roots[ri].querySelector
                ? collectedEnd.roots[ri].querySelector('[id^="popup-dinamico-"], .modal.show, .modal.in, .ui-dialog, [role="dialog"]')
                : null;
              if (dlg && isVisibleFast(dlg)) return dlg;
            }
          } catch (eDlg) {}
          return null;
        }

        function saveLastAndExitThenFinish(sAtEnd) {
          if (state.done || window.__CZ_SENECA_JOB__ !== state) return;
          if (window.__CZ_SENECA_CANCEL__) {
            finishAuto('Auto-volcado cancelado por el usuario.', sAtEnd, false, false);
            return;
          }
          if (state.rellenados === 0) {
            finishAuto(null, sAtEnd, false, false);
            return;
          }
          try {
            var modalScope = findActiveDialogScope(sAtEnd);
            var saveBtn = modalScope ? findModalSaveAndContinueButton(modalScope) : null;
            if (!saveBtn) {
              finishAuto(null, sAtEnd, false, false);
              return;
            }
            state.progressText = 'Guardando último alumno («Guardar y continuar»)...';
            dispatchClickSequence(saveBtn, false);
          } catch (eSave) {
            finishAuto(null, sAtEnd, false, false);
            return;
          }
          setTimeout(function() {
            if (state.done || window.__CZ_SENECA_JOB__ !== state) return;
            if (window.__CZ_SENECA_CANCEL__) {
              finishAuto('Auto-volcado cancelado por el usuario.', null, true, false);
              return;
            }
            try {
              var scopeAfter = findActiveDialogScope(null);
              if (!scopeAfter) {
                finishAuto(null, { modoPantalla: 'NAVEGACION_POR_ALUMNO', columnas: scan.columnas || [], puedeAvanzarEnFicha: false }, true, false);
                return;
              }
              var exitBtn = findModalExitButton(scopeAfter);
              if (!exitBtn) {
                finishAuto(null, null, true, false);
                return;
              }
              state.progressText = 'Cerrando ficha («Salir»)...';
              dispatchClickSequence(exitBtn, false);
            } catch (eExit) {
              finishAuto(null, null, true, false);
              return;
            }
            var closeElapsed = 0;
            function pollModalExit() {
              if (state.done || window.__CZ_SENECA_JOB__ !== state) return;
              if (window.__CZ_SENECA_CANCEL__) {
                finishAuto('Auto-volcado cancelado por el usuario.', null, true, true);
                return;
              }
              try {
                closeElapsed += 250;
                var stillOpen = findActiveDialogScope(null);
                if (!stillOpen || closeElapsed >= 1500) {
                  var fallbackAfterExit = !stillOpen
                    ? { modoPantalla: 'NAVEGACION_POR_ALUMNO', columnas: scan.columnas || [], puedeAvanzarEnFicha: false }
                    : null;
                  finishAuto(null, fallbackAfterExit, true, true);
                  return;
                }
              } catch (ePoll) {
                finishAuto(null, { modoPantalla: 'NAVEGACION_POR_ALUMNO', columnas: scan.columnas || [], puedeAvanzarEnFicha: false }, true, true);
                return;
              }
              setTimeout(pollModalExit, 250);
            }
            setTimeout(pollModalExit, 250);
          }, 650);
        }

        function stepAutoModal(preScanned) {
          if (state.done || window.__CZ_SENECA_JOB__ !== state) return;
          if (window.__CZ_SENECA_CANCEL__) {
            finishAuto('Auto-volcado cancelado por el usuario.', preScanned || null, false, false);
            return;
          }
          var sNow = preScanned || scanSenecaScreen(CFG);
          if (sNow.modoPantalla !== 'FICHA_ALUMNO') {
            finishAuto('La ficha modal se cerró durante el auto-volcado.', sNow, false, false);
            return;
          }
          if (sNow._activeModalEl) lastModalEl = sNow._activeModalEl;
          var curName = sNow.alumnoDetectadoEnFicha || '';
          var curKey = norm(curName);
          if (curKey && seenKeys[curKey]) {
            saveLastAndExitThenFinish(sNow);
            return;
          }
          if (curKey) seenKeys[curKey] = true;
          if (curName) lastStudentName = curName;

          var cfgSingle = Object.assign({}, CFG, { mostrarToastEnPagina: false });
          var rOne = fillSingleStudentScreen(sNow, cfgSingle);
          state.processed++;
          if (rOne.ok) {
            state.rellenados++;
          } else if (rOne.sinNotaLocal > 0) {
            sinNotaCnt++;
          } else {
            if (curName) missingNames.push(curName);
            if (rOne.mensajeError) lastErrorMsg = rOne.mensajeError;
          }
          state.progressText = 'Auto-volcando: ' + state.processed +
            (estTotal > 0 ? ('/' + estTotal) : '') +
            (curName ? (' · ' + curName) : '') +
            ' (' + state.rellenados + ' rellenadas)';

          if (window.__CZ_SENECA_CANCEL__) {
            finishAuto('Auto-volcado cancelado por el usuario.', sNow, false, false);
            return;
          }

          var nextBtn = sNow._nextBtn;
          if (!nextBtn || (estTotal > 0 && state.processed >= estTotal)) {
            saveLastAndExitThenFinish(sNow);
            return;
          }

          dispatchClickSequence(nextBtn, false);
          var waitElapsed = 0;
          var pollCount = 0;
          function pollNextAuto() {
            if (window.__CZ_SENECA_JOB__ !== state) return;
            if (window.__CZ_SENECA_CANCEL__) {
              finishAuto('Auto-volcado cancelado por el usuario.', null, false, false);
              return;
            }
            waitElapsed += 300;
            pollCount++;
            var nextName = '';
            var modalStillOpen = true;
            var fallbackScan = null;
            var fast = lastModalEl ? readActiveModalStudentFast(lastModalEl, alumnosArr) : { alive: false, needsFullScan: true };
            if (fast.alive && fast.student) {
              nextName = fast.student.nombreSeneca || '';
            } else if (fast.needsFullScan || !fast.alive || pollCount % 4 === 0) {
              fallbackScan = scanSenecaScreen(CFG);
              modalStillOpen = fallbackScan.modoPantalla === 'FICHA_ALUMNO';
              if (fallbackScan._activeModalEl) lastModalEl = fallbackScan._activeModalEl;
              nextName = fallbackScan.alumnoDetectadoEnFicha || '';
            }
            var nextKey = norm(nextName);
            if (modalStillOpen && nextKey && nextKey !== curKey) {
              if (seenKeys[nextKey]) {
                saveLastAndExitThenFinish(fallbackScan || null);
                return;
              }
              setTimeout(function() { stepAutoModal(null); }, 600);
              return;
            }
            if (!modalStillOpen && waitElapsed >= 900) {
              finishAuto(null, fallbackScan || null, false, false);
              return;
            }
            if (waitElapsed >= 8000) {
              saveLastAndExitThenFinish(fallbackScan || null);
              return;
            }
            setTimeout(pollNextAuto, 300);
          }
          setTimeout(pollNextAuto, 300);
        }

        setTimeout(function() { stepAutoModal(scan); }, 150);
        return state;
      }
      function diagnoseSenecaDom(CFG) {
        var scan = scanSenecaScreen(CFG, true);
        var collected = scan._collected;
        var allRows = scan._allRows;
        var tablesSet = [];
        var openInputsCount = 0;
        var clickableCellsCount = 0;
        var headersSample = [];
        for (var i = 0; i < allRows.length; i++) {
          if (allRows[i].table && tablesSet.indexOf(allRows[i].table) === -1) {
            tablesSet.push(allRows[i].table);
            var hInfo = buildTableHeaderInfo(allRows[i].table);
            for (var hi = 0; hi < hInfo.length; hi++) {
              if (hInfo[hi].norm && headersSample.indexOf(hInfo[hi].norm) === -1 && headersSample.length < 20) {
                headersSample.push(hInfo[hi].norm);
              }
            }
          }
        }
        var matchedStudents = 0;
        var unmatchedSample = [];
        var alumnosDiag = prepareStudentsCache(Array.isArray(CFG.alumnos) ? CFG.alumnos : []);
        for (var a = 0; a < alumnosDiag.length; a++) {
          var al = alumnosDiag[a];
          var foundRow = null;
          for (var r = 0; r < allRows.length; r++) {
            if (matchStudentInText(allRows[r].normText, allRows[r].rawText, al)) {
              foundRow = allRows[r];
              break;
            }
          }
          if (foundRow) {
            matchedStudents++;
            var gCells = getStudentGradeCells(foundRow, allRows, al);
            for (var g = 0; g < gCells.length; g++) {
              if (gCells[g].control) openInputsCount++;
              else clickableCellsCount++;
            }
          } else if (unmatchedSample.length < 8) {
            unmatchedSample.push(al.nombreSeneca);
          }
        }
        var modalCtrlsDiag = [];
        if (scan.modoPantalla === 'FICHA_ALUMNO') {
          var diagScopes = scan._activeModalEl ? [scan._activeModalEl] : scan._collected.roots;
          modalCtrlsDiag = collectModalGradeControls(diagScopes, scan._activeModalEl, scan._selectorEl, CFG.alumnos);
          openInputsCount = modalCtrlsDiag.length;
          matchedStudents = 1;
        }
        var hint;
        if (scan.modoPantalla === 'NAVEGACION_POR_ALUMNO') {
          hint = 'Tabla de resumen (' + matchedStudents + ' alumnos, ' + scan.columnas.length + ' columnas): las celdas abren el modal individual del alumno al pulsar.';
        } else if (scan.modoPantalla === 'FICHA_ALUMNO') {
          hint = 'Modal/ficha individual detectado para: ' + (scan.alumnoDetectadoEnFicha || '') + ' (' + openInputsCount + ' casilla(s) de nota).';
        } else if (matchedStudents > 0 && clickableCellsCount > 0 && openInputsCount === 0) {
          hint = 'Detectados ' + matchedStudents + ' alumnos en modo click-para-editar (' + clickableCellsCount + ' celdas).';
        } else if (matchedStudents > 0 && openInputsCount > 0) {
          hint = 'Detectados ' + matchedStudents + ' alumnos con ' + openInputsCount + ' casillas abiertas.';
        } else if (collected.blockedFrames > 0) {
          hint = 'Hay ' + collected.blockedFrames + ' iframe(s) bloqueados por origen distinto.';
        } else {
          hint = 'No se detectaron nombres del alumnado en las filas de este frame.';
        }
        var colsTxt = scan.columnas.map(function(c) { return c.indice + ': ' + c.titulo; }).join(' | ');
        var lines = [
          'URL: ' + String(window.location && window.location.href || ''),
          'Modo detectado: ' + scan.modoPantalla + (scan._activeModalEl ? ' (Modal superpuesto)' : ''),
          'Alumno en ficha: ' + (scan.alumnoDetectadoEnFicha || '(ninguno)') + ' | Siguiente (>): ' + (scan.puedeAvanzarEnFicha ? 'Sí' : 'No'),
          'Frames/Roots accesibles: ' + collected.roots.length + ' (bloqueados: ' + collected.blockedFrames + ')',
          'Tablas/Rejillas: ' + tablesSet.length + ' | Filas totales: ' + allRows.length,
          'Alumnos encontrados: ' + matchedStudents + '/' + CFG.alumnos.length,
          'Casillas abiertas: ' + openInputsCount + ' | Celdas clicables: ' + clickableCellsCount,
          'Columnas de nota (' + scan.columnas.length + '): ' + (colsTxt || '(ninguna)'),
          'Diagnóstico: ' + hint
        ];
        if (scan.modoPantalla === 'FICHA_ALUMNO') {
          lines.push('Casillas modal: ' + describeModalControls(modalCtrlsDiag));
        }
        if (unmatchedSample.length > 0 && scan.modoPantalla !== 'FICHA_ALUMNO') {
          lines.push('No encontrados (muestra): ' + unmatchedSample.join(', '));
        }
        return {
          ok: scan.modoPantalla !== 'NO_DETECTADO',
          url: String(window.location && window.location.href || ''),
          docsCount: collected.roots.length,
          blockedFrames: collected.blockedFrames,
          tablesCount: tablesSet.length,
          rowsMatchedStudents: matchedStudents,
          openInputsCount: openInputsCount,
          clickableCellsCount: clickableCellsCount,
          modoPantalla: scan.modoPantalla,
          alumnoDetectadoEnFicha: scan.alumnoDetectadoEnFicha,
          puedeAvanzarEnFicha: Boolean(scan.puedeAvanzarEnFicha),
          columnasDetectadas: scan.columnas,
          headersSample: headersSample,
          unmatchedSample: unmatchedSample,
          summaryText: lines.join('\n')
        };
      }
      function startVolcadoJob(CFG) {
        var scan = scanSenecaScreen(CFG);
        if (scan.modoPantalla === 'FICHA_ALUMNO') {
          var singleRes = fillSingleStudentScreen(scan, CFG);
          var singleState = {
            id: Date.now() + '_single',
            done: true,
            processed: singleRes.rellenados,
            total: singleRes.totalConNota,
            rellenados: singleRes.rellenados,
            celdasActivadas: 0,
            progressText: 'Completado',
            result: singleRes
          };
          window.__CZ_SENECA_JOB__ = singleState;
          return singleState;
        }
        if (scan.modoPantalla === 'NAVEGACION_POR_ALUMNO') {
          var navRes = {
            ok: false,
            totalConNota: CFG.alumnos.length,
            rellenados: 0,
            sinNotaLocal: 0,
            noEncontrados: [],
            multiplesColumnas: false,
            maxColumnasDetectadas: scan.columnas.length,
            filasTablaDetectadas: scan.alumnosEnTabla,
            celdasActivadas: 0,
            modoPantalla: 'NAVEGACION_POR_ALUMNO',
            puedeAvanzarEnFicha: false,
            columnasDetectadas: scan.columnas
          };
          var navState = {
            id: Date.now() + '_nav',
            done: true,
            processed: 0,
            total: 0,
            rellenados: 0,
            celdasActivadas: 0,
            progressText: 'Tabla de navegación detectada',
            result: navRes
          };
          window.__CZ_SENECA_JOB__ = navState;
          return navState;
        }

        var allRows = scan._allRows;
        var isAll = CFG.criterioSeleccionado === '__ALL__';
        var totalConNota = 0;
        var sinNotaLocal = 0;
        var noEncontrados = [];
        var maxCols = 0;
        var filasTablaDetectadas = 0;
        var tasks = [];
        var ambiguousCount = 0;

        for (var a = 0; a < CFG.alumnos.length; a++) {
          var al = CFG.alumnos[a];
          var notasMap = al.notas || {};
          var hasAny = false;
          if (isAll) {
            for (var ci = 0; ci < CFG.criteriosActividad.length; ci++) {
              if (notasMap[CFG.criteriosActividad[ci]]) { hasAny = true; break; }
            }
          } else {
            hasAny = Boolean(notasMap[CFG.criterioSeleccionado]);
          }
          if (!hasAny) {
            sinNotaLocal++;
            continue;
          }
          totalConNota++;

          var matchedRow = null;
          for (var cr = 0; cr < allRows.length; cr++) {
            if (matchStudentInText(allRows[cr].normText, allRows[cr].rawText, al)) {
              matchedRow = allRows[cr];
              break;
            }
          }
          if (!matchedRow) {
            noEncontrados.push(al.nombreSeneca);
            continue;
          }

          var gradeCells = getStudentGradeCells(matchedRow, allRows, al);
          if (gradeCells.length > 0) filasTablaDetectadas++;
          if (gradeCells.length > maxCols) maxCols = gradeCells.length;

          if (isAll) {
            var ops = [];
            for (var ci2 = 0; ci2 < CFG.criteriosActividad.length; ci2++) {
              var cod = CFG.criteriosActividad[ci2];
              var valCrit = notasMap[cod];
              if (!valCrit) continue;
              var targetCell = null;
              for (var m = 0; m < gradeCells.length; m++) {
                if (headerMatchesCriterion(gradeCells[m].headerNorm, cod)) {
                  targetCell = gradeCells[m];
                  break;
                }
              }
              if (!targetCell && gradeCells.length === CFG.criteriosActividad.length) {
                targetCell = gradeCells[ci2];
              }
              if (targetCell) ops.push({ cellInfo: targetCell, val: valCrit });
            }
            if (ops.length > 0) {
              tasks.push({ al: al, ops: ops });
            } else {
              noEncontrados.push(al.nombreSeneca + ' (sin columna)');
            }
          } else {
            var valSingle = notasMap[CFG.criterioSeleccionado];
            var picked = pickSingleTarget(gradeCells, CFG);
            if (picked.ambiguous) {
              ambiguousCount++;
            } else if (picked.target) {
              tasks.push({ al: al, ops: [{ cellInfo: picked.target, val: valSingle }] });
            } else {
              noEncontrados.push(al.nombreSeneca);
            }
          }
        }

        var multiplesColumnas = ambiguousCount > 0 && tasks.length === 0;
        var jobId = Date.now() + '_' + Math.floor(Math.random() * 10000);
        var state = {
          id: jobId,
          done: false,
          processed: 0,
          total: tasks.length,
          rellenados: 0,
          celdasActivadas: 0,
          progressText: tasks.length > 0 ? ('Volcando 0/' + tasks.length + ' alumnos...') : '',
          result: null
        };
        window.__CZ_SENECA_JOB__ = state;

        function finishJob(forcedMode) {
          var result = {
            ok: state.rellenados > 0,
            totalConNota: totalConNota,
            rellenados: state.rellenados,
            sinNotaLocal: sinNotaLocal,
            noEncontrados: noEncontrados,
            multiplesColumnas: multiplesColumnas,
            maxColumnasDetectadas: maxCols,
            filasTablaDetectadas: filasTablaDetectadas,
            celdasActivadas: state.celdasActivadas,
            modoPantalla: forcedMode || (filasTablaDetectadas > 0 ? 'MULTI_ALUMNO' : 'NO_DETECTADO'),
            puedeAvanzarEnFicha: false,
            columnasDetectadas: scan.columnas
          };
          state.done = true;
          state.result = result;
          state.progressText = 'Completado';
          if (CFG.mostrarToastEnPagina) {
            showPageToast(
              result.modoPantalla === 'NAVEGACION_POR_ALUMNO'
                ? 'Cuaderno de Zambrano: las celdas abren otra pantalla por alumno. Abre la ficha de un alumno para rellenarla.'
                : (multiplesColumnas
                    ? ('Cuaderno de Zambrano: detectadas ' + maxCols + ' columnas. Elige la columna destino por su nombre.')
                    : ('Cuaderno de Zambrano: ' + result.rellenados + '/' + totalConNota + ' notas rellenadas. Revisa y pulsa Guardar en Séneca.'))
            );
          }
          return result;
        }

        if (tasks.length === 0) {
          finishJob();
          return state;
        }

        var allSync = tasks.every(function(t) {
          return t.ops.every(function(op) { return Boolean(op.cellInfo.control); });
        });
        if (allSync) {
          for (var ti = 0; ti < tasks.length; ti++) {
            var filledStu = false;
            for (var oi = 0; oi < tasks[ti].ops.length; oi++) {
              if (applyControlValue(tasks[ti].ops[oi].cellInfo.control, tasks[ti].ops[oi].val, tasks[ti].ops[oi].cellInfo.cell)) {
                filledStu = true;
              }
            }
            if (filledStu) state.rellenados++;
            else noEncontrados.push(tasks[ti].al.nombreSeneca);
            state.processed++;
          }
          finishJob('MULTI_ALUMNO');
          return state;
        }

        var tIdx = 0;
        var consecutiveClickMisses = 0;
        function processNextTask() {
          if (window.__CZ_SENECA_JOB__ !== state) return;
          if (tIdx >= tasks.length) {
            finishJob('MULTI_ALUMNO');
            return;
          }
          var task = tasks[tIdx++];
          var oIdx = 0;
          var filledForStudent = false;
          function processNextOp() {
            if (oIdx >= task.ops.length) {
              if (filledForStudent) {
                state.rellenados++;
                consecutiveClickMisses = 0;
              } else {
                noEncontrados.push(task.al.nombreSeneca);
                consecutiveClickMisses++;
                if (state.rellenados === 0 && consecutiveClickMisses >= 2) {
                  finishJob('NAVEGACION_POR_ALUMNO');
                  return;
                }
              }
              state.processed++;
              state.progressText = 'Volcando ' + state.processed + '/' + state.total + ' alumnos...';
              if (CFG.mostrarToastEnPagina && (state.processed % 3 === 0 || state.processed === state.total)) {
                showPageToast('Cuaderno de Zambrano: ' + state.progressText);
              }
              setTimeout(processNextTask, 20);
              return;
            }
            var op = task.ops[oIdx++];
            activateAndFillCell(op.cellInfo, op.val, function(ok, activated) {
              if (activated) state.celdasActivadas++;
              if (ok) filledForStudent = true;
              setTimeout(processNextOp, activated ? 25 : 0);
            });
          }
          processNextOp();
        }
        processNextTask();
        return state;
      }
"""
