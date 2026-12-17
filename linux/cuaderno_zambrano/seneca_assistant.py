from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum

from .models import ActividadEvaluacion, Alumno, NotaEvaluacion

URL_SENECA_PORTAL = "https://seneca.juntadeandalucia.es"
URL_PORTAL_DOCENTE = "https://portaldocente.juntadeandalucia.es/portaldocente/"
CRITERIO_TODOS = "__ALL__"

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
      function isVisible(el) {
        if (!el || el.nodeType !== 1) return false;
        try {
          var win = (el.ownerDocument && el.ownerDocument.defaultView) || window;
          var cs = win.getComputedStyle(el);
          if (cs && (cs.display === 'none' || cs.visibility === 'hidden')) return false;
          if (el.offsetWidth === 0 && el.offsetHeight === 0 && (!el.getClientRects || el.getClientRects().length === 0)) {
            return false;
          }
        } catch (e) {}
        return true;
      }
      function collectRoots() {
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
            walkElementShadows(win.document);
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
      function matchStudentInText(textNorm, textRaw, al) {
        var nie = String(al.nie || '').trim();
        if (nie.length >= 4 && textRaw.indexOf(nie) !== -1) return true;
        var n1 = norm(al.nombreSeneca);
        var n2 = norm(al.nombreCompleto);
        if (n1 && textNorm.indexOf(n1) !== -1) return true;
        if (n2 && textNorm.indexOf(n2) !== -1) return true;
        var toks = tokens(al.nombreSeneca);
        if (toks.length >= 2) {
          var hits = 0;
          for (var i = 0; i < toks.length; i++) {
            if (textNorm.indexOf(toks[i]) !== -1) hits++;
          }
          if (hits === toks.length) return true;
        }
        return false;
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
      function headerMatchesCriterion(headerNorm, critCode) {
        var cn = norm(critCode);
        if (!cn) return false;
        if (headerNorm.indexOf(cn) !== -1) return true;
        var compactH = headerNorm.replace(/\s+/g, '');
        var compactC = cn.replace(/\s+/g, '');
        if (compactH.indexOf(compactC) !== -1) return true;
        var parts = cn.split(' ').filter(function(p) { return p.length > 0; });
        if (parts.length >= 2) {
          var tail = parts.slice(-2).join('');
          if (compactH.indexOf(tail) !== -1) return true;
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
        if (/jsfcljs|PrimeFaces\.ab|Adf|location|submit|naveg|detalle|irA/i.test(oc)) return true;
        var innerWithOc = cell.querySelector('[onclick]');
        if (innerWithOc) {
          var ioc = String(innerWithOc.getAttribute('onclick') || '');
          if (/jsfcljs|PrimeFaces\.ab|Adf|location|submit|naveg|detalle|irA/i.test(ioc)) return true;
        }
        return false;
      }
      function isIgnorableActionOrOrdinalCell(cell, cellRaw, al) {
        var nCell = norm(cellRaw);
        if (al && matchStudentInText(nCell, cellRaw, al)) return true;
        var ctrls = getEditableControls(cell);
        if (ctrls.length > 0) return false;
        if (/^\d{1,3}\.?$/.test(cellRaw.trim()) && parseInt(cellRaw.trim(), 10) > 10) return true;
        if (cell.querySelector('img') && !nCell && !cell.querySelector('.p-cell-editor, .ui-cell-editor')) return true;
        var btns = cell.querySelectorAll('button, a');
        if (btns.length > 0 && !nCell && !cell.querySelector('.p-cell-editor, .ui-cell-editor')) {
          var lbl = norm((btns[0].getAttribute('aria-label') || '') + ' ' + (btns[0].getAttribute('title') || ''));
          if (lbl.indexOf('elimin') !== -1 || lbl.indexOf('borr') !== -1 || lbl.indexOf('detalle') !== -1) return true;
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
        var bodyTexts = [];
        for (var r = 0; r < roots.length; r++) {
          var rootEl = roots[r].body || roots[r];
          var rawT = getRowText(rootEl);
          if (rawT) bodyTexts.push({ raw: rawT, norm: norm(rawT) });
        }
        var matched = [];
        for (var a = 0; a < alumnos.length; a++) {
          var al = alumnos[a];
          for (var b = 0; b < bodyTexts.length; b++) {
            if (matchStudentInText(bodyTexts[b].norm, bodyTexts[b].raw, al)) {
              matched.push(al);
              break;
            }
          }
          if (matched.length > 1) return null;
        }
        return matched.length === 1 ? matched[0] : null;
      }
      function getControlContextText(ctrl) {
        var parts = [];
        var doc = ctrl.ownerDocument || document;
        if (ctrl.id) {
          try {
            var lbl = doc.querySelector('label[for="' + ctrl.id + '"]');
            if (lbl) parts.push(getRowText(lbl));
          } catch (e) {}
        }
        parts.push(ctrl.getAttribute('aria-label') || '');
        parts.push(ctrl.getAttribute('placeholder') || '');
        parts.push(ctrl.getAttribute('title') || '');
        parts.push(ctrl.getAttribute('name') || '');
        var box = ctrl.closest('tr, .form-group, .mat-mdc-form-field, .p-field, .ui-g, li, [role="row"], td');
        if (box) parts.push(getRowText(box));
        return norm(parts.join(' '));
      }
      function scanSenecaScreen(CFG) {
        var collected = collectRoots();
        var allRows = collectAllRows(collected.roots);
        var alumnos = Array.isArray(CFG.alumnos) ? CFG.alumnos : [];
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
        var singleStudent = matchedStudents <= 1 ? findSingleStudentOnPage(collected.roots, alumnos) : null;
        var pageEditControls = 0;
        for (var rIdx = 0; rIdx < collected.roots.length; rIdx++) {
          var ctrls = getEditableControls(collected.roots[rIdx]);
          for (var ci = 0; ci < ctrls.length; ci++) {
            if (!isSearchOrFilterControl(ctrls[ci])) pageEditControls++;
          }
        }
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
          _collected: collected,
          _allRows: allRows,
          _singleStudentObj: singleStudent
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
      function applyControlValue(el, val, cellForStyle) {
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
          var desc = Object.getOwnPropertyDescriptor(proto, 'value');
          if (desc && desc.set) {
            desc.set.call(el, finalVal);
          } else {
            el.value = finalVal;
          }
        }
        try { el.dispatchEvent(new win.Event('input', { bubbles: true })); } catch (e) {}
        try { el.dispatchEvent(new win.Event('change', { bubbles: true })); } catch (e) {}
        try { el.dispatchEvent(new win.KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
        try { el.dispatchEvent(new win.KeyboardEvent('keyup', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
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
        var evts = ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'click'];
        if (useDblClick) evts.push('dblclick');
        for (var i = 0; i < evts.length; i++) {
          try {
            var EvtCtor = evts[i].indexOf('pointer') === 0 && win.PointerEvent ? win.PointerEvent : win.MouseEvent;
            target.dispatchEvent(new EvtCtor(evts[i], { bubbles: true, cancelable: true, view: win }));
          } catch (e) {
            try { target.dispatchEvent(new win.Event(evts[i], { bubbles: true })); } catch (e2) {}
          }
        }
        try { if (typeof target.click === 'function') target.click(); } catch (e) {}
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
        var innerClickable = cell.querySelector('.p-cell-editor, .ui-cell-editor, input, select, button, a, span, div') || cell;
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
      function showPageToast(msg) {
        try {
          var prev = document.getElementById('cz-seneca-toast');
          if (prev) prev.remove();
          var box = document.createElement('div');
          box.id = 'cz-seneca-toast';
          box.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:999999;background:#0F172A;color:#F8FAFC;padding:12px 16px;border-radius:10px;font-family:sans-serif;font-size:13px;box-shadow:0 8px 24px rgba(0,0,0,0.3);max-width:360px;';
          box.innerText = msg;
          if (document.body) {
            document.body.appendChild(box);
            setTimeout(function() { if (box.parentNode) box.remove(); }, 7000);
          }
        } catch (e) {}
      }
      function openStudentCellInGrid(CFG) {
        var scan = scanSenecaScreen(CFG);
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
        var linkOrTarget = cell.querySelector('a, [href], button, [role="link"], [onclick], span, div') || cell;
        dispatchClickSequence(linkOrTarget, false);
        return { ok: true, openedStudent: chosenAl.nombreSeneca };
      }
      function fillSingleStudentScreen(scan, CFG) {
        var al = scan._singleStudentObj;
        var notasMap = (al && al.notas) || {};
        var isAll = CFG.criterioSeleccionado === '__ALL__';
        var valSingle = isAll ? null : notasMap[CFG.criterioSeleccionado];
        if (!isAll && !valSingle) {
          return {
            ok: false,
            totalConNota: 0,
            rellenados: 0,
            sinNotaLocal: 1,
            noEncontrados: [],
            multiplesColumnas: false,
            maxColumnasDetectadas: 0,
            filasTablaDetectadas: 1,
            celdasActivadas: 0,
            modoPantalla: 'FICHA_ALUMNO',
            alumnoDetectadoEnFicha: al.nombreSeneca,
            columnasDetectadas: scan.columnas,
            mensajeError: al.nombreSeneca + ' no tiene nota local para este criterio.'
          };
        }
        var roots = scan._collected.roots;
        var allCtrls = [];
        for (var r = 0; r < roots.length; r++) {
          var ctrls = getEditableControls(roots[r]);
          for (var i = 0; i < ctrls.length; i++) {
            var c = ctrls[i];
            if (isSearchOrFilterControl(c)) continue;
            var ctx = getControlContextText(c);
            if (ctx.indexOf('observ') !== -1 || ctx.indexOf('coment') !== -1 || ctx.indexOf('anotac') !== -1) continue;
            allCtrls.push({ control: c, ctx: ctx });
          }
        }
        var targetCtrl = null;
        if (allCtrls.length === 1) {
          targetCtrl = allCtrls[0].control;
        } else if (allCtrls.length > 1) {
          for (var k = 0; k < allCtrls.length; k++) {
            if (headerMatchesCriterion(allCtrls[k].ctx, CFG.criterioSeleccionado) ||
                headerMatchesActivity(allCtrls[k].ctx, CFG.actividadNombre)) {
              targetCtrl = allCtrls[k].control;
              break;
            }
          }
          if (!targetCtrl) {
            var notaCtrls = allCtrls.filter(function(item) {
              return item.ctx.indexOf('nota') !== -1 || item.ctx.indexOf('calif') !== -1;
            });
            if (notaCtrls.length === 1) targetCtrl = notaCtrls[0].control;
          }
        }
        var notaToApply = valSingle;
        if (isAll) {
          var criteriosAct = Array.isArray(CFG.criteriosActividad) ? CFG.criteriosActividad : [];
          for (var ci = 0; ci < criteriosAct.length; ci++) {
            if (notasMap[criteriosAct[ci]]) { notaToApply = notasMap[criteriosAct[ci]]; break; }
          }
        }
        var ok = Boolean(targetCtrl && notaToApply && applyControlValue(targetCtrl, notaToApply, targetCtrl.closest('td, .form-group, .p-field')));
        if (ok && CFG.mostrarToastEnPagina) {
          showPageToast('Cuaderno de Zambrano: ' + al.nombreSeneca + ' -> ' + notaToApply + '. Pulsa Guardar en Séneca.');
        }
        return {
          ok: ok,
          totalConNota: notaToApply ? 1 : 0,
          rellenados: ok ? 1 : 0,
          sinNotaLocal: notaToApply ? 0 : 1,
          noEncontrados: ok ? [] : [al.nombreSeneca],
          multiplesColumnas: !ok && allCtrls.length > 1,
          maxColumnasDetectadas: allCtrls.length,
          filasTablaDetectadas: 1,
          celdasActivadas: 0,
          modoPantalla: 'FICHA_ALUMNO',
          alumnoDetectadoEnFicha: al.nombreSeneca,
          notaEnFicha: notaToApply || null,
          columnasDetectadas: scan.columnas,
          mensajeError: ok ? null : ('Ficha de ' + al.nombreSeneca + ' detectada, pero no se identificó la casilla exacta de nota.')
        };
      }
      function diagnoseSenecaDom(CFG) {
        var scan = scanSenecaScreen(CFG);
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
        for (var a = 0; a < CFG.alumnos.length; a++) {
          var al = CFG.alumnos[a];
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
        var hint;
        if (scan.modoPantalla === 'NAVEGACION_POR_ALUMNO') {
          hint = 'Tabla de resumen (' + matchedStudents + ' alumnos, ' + scan.columnas.length + ' columnas): las celdas abren la ficha individual del alumno al pulsar.';
        } else if (scan.modoPantalla === 'FICHA_ALUMNO') {
          hint = 'Ficha individual detectada para: ' + (scan.alumnoDetectadoEnFicha || '') + '.';
        } else if (matchedStudents > 0 && clickableCellsCount > 0 && openInputsCount === 0) {
          hint = 'Detectados ' + matchedStudents + ' alumnos en modo click-para-editar (' + clickableCellsCount + ' celdas).';
        } else if (matchedStudents > 0 && openInputsCount > 0) {
          hint = 'Detectados ' + matchedStudents + ' alumnos con ' + openInputsCount + ' casillas abiertas.';
        } else if (collected.blockedFrames > 0) {
          hint = 'Hay ' + collected.blockedFrames + ' iframe(s) bloqueados por origen distinto.';
        } else {
          hint = 'No se detectaron nombres del alumnado en las filas de esta pantalla.';
        }
        var colsTxt = scan.columnas.map(function(c) { return c.indice + ': ' + c.titulo; }).join(' | ');
        var lines = [
          'URL: ' + String(window.location && window.location.href || ''),
          'Modo detectado: ' + scan.modoPantalla,
          'Frames/Roots accesibles: ' + collected.roots.length + ' (bloqueados: ' + collected.blockedFrames + ')',
          'Tablas/Rejillas: ' + tablesSet.length + ' | Filas totales: ' + allRows.length,
          'Alumnos encontrados: ' + matchedStudents + '/' + CFG.alumnos.length,
          'Casillas abiertas: ' + openInputsCount + ' | Celdas clicables: ' + clickableCellsCount,
          'Columnas de nota (' + scan.columnas.length + '): ' + (colsTxt || '(ninguna)'),
          'Diagnóstico: ' + hint
        ];
        if (unmatchedSample.length > 0) {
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
