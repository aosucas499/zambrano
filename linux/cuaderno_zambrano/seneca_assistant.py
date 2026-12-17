from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum

from .models import ActividadEvaluacion, Alumno, NotaEvaluacion

URL_SENECA_PORTAL = "https://seneca.juntadeandalucia.es"
URL_PORTAL_DOCENTE = "https://portaldocente.juntadeandalucia.es/portaldocente/"
CRITERIO_TODOS = "__ALL__"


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
) -> dict:
    return {
        "actividadNombre": actividad_nombre,
        "criterioSeleccionado": criterio_seleccionado,
        "criteriosActividad": list(criterios_actividad),
        "columnaIndice": int(columna_indice),
        "mostrarToastEnPagina": bool(mostrar_toast_en_pagina),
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


def _dict_to_resultado(data: dict) -> SenecaVolcadoResultado:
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
        mensaje_error=str(data.get("mensajeError") or ""),
    )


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
        return SenecaDiagnosticoResultado(
            ok=bool(data.get("ok", False)),
            url=str(data.get("url") or ""),
            docs_count=int(data.get("docsCount", 0)),
            blocked_frames=int(data.get("blockedFrames", 0)),
            tables_count=int(data.get("tablesCount", 0)),
            rows_matched_students=int(data.get("rowsMatchedStudents", 0)),
            open_inputs_count=int(data.get("openInputsCount", 0)),
            clickable_cells_count=int(data.get("clickableCellsCount", 0)),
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
      function buildTableHeaderCols(table) {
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
            rc.push(norm(roleCols[r].innerText || roleCols[r].textContent || ''));
          }
          return rc;
        }
        var grid = [];
        for (var rIdx = 0; rIdx < headerRows.length; rIdx++) {
          grid[rIdx] = grid[rIdx] || [];
          var cells = headerRows[rIdx].querySelectorAll('th, td');
          var col = 0;
          for (var c = 0; c < cells.length; c++) {
            while (grid[rIdx][col] !== undefined) col++;
            var cell = cells[c];
            var txt = norm(cell.innerText || cell.textContent || cell.getAttribute('title') || cell.getAttribute('aria-label') || '');
            var rs = parseInt(cell.getAttribute('rowspan') || '1', 10) || 1;
            var cs = parseInt(cell.getAttribute('colspan') || '1', 10) || 1;
            for (var dr = 0; dr < rs; dr++) {
              grid[rIdx + dr] = grid[rIdx + dr] || [];
              for (var dc = 0; dc < cs; dc++) {
                grid[rIdx + dr][col + dc] = txt;
              }
            }
            col += cs;
          }
        }
        var maxLen = 0;
        for (var g = 0; g < grid.length; g++) {
          if (grid[g] && grid[g].length > maxLen) maxLen = grid[g].length;
        }
        var combined = [];
        for (var ci = 0; ci < maxLen; ci++) {
          var parts = [];
          for (var ri = 0; ri < grid.length; ri++) {
            var val = grid[ri] && grid[ri][ci];
            if (val && parts.indexOf(val) === -1) parts.push(val);
          }
          combined.push(parts.join(' ').trim());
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
        var headerCols = buildTableHeaderCols(rowObj.table);
        var cells = rowObj.cells;
        var list = [];
        var colCursor = 0;
        for (var i = 0; i < cells.length; i++) {
          var cell = cells[i];
          var cs = parseInt(cell.getAttribute('colspan') || '1', 10) || 1;
          var hBase = colCursor < headerCols.length ? headerCols[colCursor] : '';
          var raw = getRowText(cell);
          var ctrls = getEditableControls(cell);
          var extraAttr = norm(
            (cell.getAttribute('aria-label') || '') + ' ' +
            (cell.getAttribute('title') || '') + ' ' +
            (cell.getAttribute('data-title') || '') + ' ' +
            (cell.getAttribute('data-label') || '') + ' ' +
            (cell.getAttribute('data-field') || '')
          );
          var hFull = (hBase + ' ' + extraAttr).trim();
          var isTextObs = (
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
            hFull.indexOf('grupo') !== -1
          );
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
              if (hItem.indexOf('observ') !== -1 || hItem.indexOf('coment') !== -1 || hItem.indexOf('busc') !== -1) continue;
              list.push({
                cell: cell,
                control: cEl,
                headerNorm: hItem,
                colIndex: colCursor,
                clickable: false
              });
            }
          } else if (!isTextObs && !isIgnorableActionOrOrdinalCell(cell, raw, al)) {
            var looksGradeHeader = (
              hFull.indexOf('nota') !== -1 ||
              hFull.indexOf('calif') !== -1 ||
              hFull.indexOf('valor') !== -1 ||
              hFull.indexOf('punt') !== -1 ||
              hFull.indexOf('criter') !== -1 ||
              /\d/.test(hFull)
            );
            var hasEditorClass = Boolean(
              cell.querySelector('.p-cell-editor, .ui-cell-editor, .p-editable-column, [contenteditable], input, select') ||
              (cell.className && /editable|calif|nota|grade|cell/i.test(String(cell.className)))
            );
            var looksEmptyOrNumeric = !raw.trim() || /^[-—–\s]+$/.test(raw.trim()) || /^\d{1,2}([.,]\d{1,2})?$/.test(raw.trim());
            if (looksGradeHeader || hasEditorClass || looksEmptyOrNumeric) {
              list.push({
                cell: cell,
                control: null,
                headerNorm: hFull,
                colIndex: colCursor,
                clickable: true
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
          var actNorm = norm(CFG.actividadNombre);
          for (var j = 0; j < gradeCells.length; j++) {
            if (gradeCells[j].headerNorm && gradeCells[j].headerNorm.indexOf(actNorm) !== -1) {
              return { target: gradeCells[j], ambiguous: false };
            }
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
      function diagnoseSenecaDom(CFG) {
        var collected = collectRoots();
        var allRows = collectAllRows(collected.roots);
        var tablesSet = [];
        var openInputsCount = 0;
        var clickableCellsCount = 0;
        var headersSample = [];
        for (var i = 0; i < allRows.length; i++) {
          if (allRows[i].table && tablesSet.indexOf(allRows[i].table) === -1) {
            tablesSet.push(allRows[i].table);
            var hCols = buildTableHeaderCols(allRows[i].table);
            for (var hi = 0; hi < hCols.length; hi++) {
              if (hCols[hi] && headersSample.indexOf(hCols[hi]) === -1 && headersSample.length < 15) {
                headersSample.push(hCols[hi]);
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
        if (matchedStudents > 0 && clickableCellsCount > 0 && openInputsCount === 0) {
          hint = 'Detectados ' + matchedStudents + ' alumnos en modo click-para-editar (' + clickableCellsCount + ' celdas clicables).';
        } else if (matchedStudents > 0 && openInputsCount > 0) {
          hint = 'Detectados ' + matchedStudents + ' alumnos con ' + openInputsCount + ' casillas abiertas.';
        } else if (matchedStudents > 0) {
          hint = 'Alumnos detectados pero sin celdas de nota visibles en sus filas.';
        } else if (collected.blockedFrames > 0) {
          hint = 'Hay ' + collected.blockedFrames + ' iframe(s) bloqueados por origen distinto.';
        } else {
          hint = 'No se detectaron nombres del alumnado en las filas de esta pantalla.';
        }
        var lines = [
          'URL: ' + String(window.location && window.location.href || ''),
          'Frames/Roots accesibles: ' + collected.roots.length + ' (bloqueados: ' + collected.blockedFrames + ')',
          'Tablas/Rejillas: ' + tablesSet.length + ' | Filas totales: ' + allRows.length,
          'Alumnos encontrados: ' + matchedStudents + '/' + CFG.alumnos.length,
          'Casillas abiertas: ' + openInputsCount + ' | Celdas clicables: ' + clickableCellsCount,
          'Cabeceras: ' + (headersSample.length ? headersSample.join(' | ') : '(ninguna)'),
          'Diagnóstico: ' + hint
        ];
        if (unmatchedSample.length > 0) {
          lines.push('No encontrados (muestra): ' + unmatchedSample.join(', '));
        }
        return {
          ok: matchedStudents > 0 && (openInputsCount + clickableCellsCount) > 0,
          url: String(window.location && window.location.href || ''),
          docsCount: collected.roots.length,
          blockedFrames: collected.blockedFrames,
          tablesCount: tablesSet.length,
          rowsMatchedStudents: matchedStudents,
          openInputsCount: openInputsCount,
          clickableCellsCount: clickableCellsCount,
          headersSample: headersSample,
          unmatchedSample: unmatchedSample,
          summaryText: lines.join('\n')
        };
      }
      function startVolcadoJob(CFG) {
        var collected = collectRoots();
        var allRows = collectAllRows(collected.roots);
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

        function finishJob() {
          var result = {
            ok: state.rellenados > 0,
            totalConNota: totalConNota,
            rellenados: state.rellenados,
            sinNotaLocal: sinNotaLocal,
            noEncontrados: noEncontrados,
            multiplesColumnas: multiplesColumnas,
            maxColumnasDetectadas: maxCols,
            filasTablaDetectadas: filasTablaDetectadas,
            celdasActivadas: state.celdasActivadas
          };
          state.done = true;
          state.result = result;
          state.progressText = 'Completado';
          if (CFG.mostrarToastEnPagina) {
            showPageToast(
              multiplesColumnas
                ? ('Cuaderno de Zambrano: detectadas ' + maxCols + ' columnas. Elige el número de Columna destino.')
                : ('Cuaderno de Zambrano: ' + result.rellenados + '/' + totalConNota + ' notas rellenadas. Revisa y pulsa Guardar en Séneca.')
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
          finishJob();
          return state;
        }

        var tIdx = 0;
        function processNextTask() {
          if (window.__CZ_SENECA_JOB__ !== state) return;
          if (tIdx >= tasks.length) {
            finishJob();
            return;
          }
          var task = tasks[tIdx++];
          var oIdx = 0;
          var filledForStudent = false;
          function processNextOp() {
            if (oIdx >= task.ops.length) {
              if (filledForStudent) state.rellenados++;
              else noEncontrados.push(task.al.nombreSeneca);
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
