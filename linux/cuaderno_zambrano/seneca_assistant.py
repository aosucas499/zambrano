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
    mensaje_error: str = ""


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
    return _build_injector_script(payload_json)


def parsear_resultado_volcado(raw_result: object) -> SenecaVolcadoResultado:
    if raw_result is None:
        return SenecaVolcadoResultado(
            ok=False,
            mensaje_error="No se recibió respuesta de la página actual.",
        )
    try:
        if isinstance(raw_result, dict):
            data = raw_result
        else:
            txt = str(raw_result).strip()
            if not txt or txt == "null":
                return SenecaVolcadoResultado(
                    ok=False,
                    mensaje_error="No se recibió respuesta de la página actual.",
                )
            data = json.loads(txt)
            if isinstance(data, str):
                data = json.loads(data)
        return SenecaVolcadoResultado(
            ok=bool(data.get("ok", False)),
            total_con_nota=int(data.get("totalConNota", 0)),
            rellenados=int(data.get("rellenados", 0)),
            sin_nota_local=int(data.get("sinNotaLocal", 0)),
            no_encontrados=[str(x) for x in data.get("noEncontrados", [])],
            multiples_columnas=bool(data.get("multiplesColumnas", False)),
            max_columnas_detectadas=int(data.get("maxColumnasDetectadas", 0)),
            filas_tabla_detectadas=int(data.get("filasTablaDetectadas", 0)),
            mensaje_error=str(data.get("mensajeError") or ""),
        )
    except Exception as exc:
        return SenecaVolcadoResultado(
            ok=False,
            mensaje_error=f"Error interpretando el resultado: {exc}",
        )


def _build_injector_script(payload_json: str) -> str:
    return f"""(function() {{
  try {{
    var CFG = {payload_json};
    function norm(s) {{
      return String(s || '')
        .normalize('NFD')
        .replace(/[\\u0300-\\u036f]/g, '')
        .toLowerCase()
        .replace(/[^a-z0-9\\s]/g, ' ')
        .replace(/\\s+/g, ' ')
        .trim();
    }}
    function tokens(s) {{
      return norm(s).split(' ').filter(function(t) {{ return t.length >= 2; }});
    }}
    function collectDocs(win, out, seen) {{
      try {{
        if (!win || !win.document || seen.indexOf(win.document) !== -1) return;
        seen.push(win.document);
        out.push(win.document);
        var frames = win.document.querySelectorAll('iframe, frame');
        for (var i = 0; i < frames.length; i++) {{
          try {{
            if (frames[i].contentWindow) collectDocs(frames[i].contentWindow, out, seen);
          }} catch (e) {{}}
        }}
      }} catch (e) {{}}
    }}
    function isEditableControl(el) {{
      if (!el || el.disabled || el.readOnly) return false;
      var tag = (el.tagName || '').toLowerCase();
      if (tag === 'input') {{
        var tp = (el.getAttribute('type') || 'text').toLowerCase();
        if (['hidden', 'checkbox', 'radio', 'button', 'submit', 'reset', 'image', 'file'].indexOf(tp) !== -1) {{
          return false;
        }}
      }} else if (tag !== 'select' && tag !== 'textarea') {{
        return false;
      }}
      try {{
        var cs = (el.ownerDocument.defaultView || window).getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') return false;
        if (el.offsetWidth === 0 && el.offsetHeight === 0) return false;
      }} catch (e) {{}}
      return true;
    }}
    function getRowInputs(row) {{
      var raw = row.querySelectorAll('input, select, textarea');
      var list = [];
      for (var i = 0; i < raw.length; i++) {{
        if (isEditableControl(raw[i])) list.push(raw[i]);
      }}
      return list;
    }}
    function setControlValue(el, val) {{
      var doc = el.ownerDocument;
      var win = doc.defaultView || window;
      var tag = (el.tagName || '').toLowerCase();
      el.focus();
      if (tag === 'select') {{
        var opts = el.options || [];
        var targetDot = String(val).replace(',', '.');
        var targetComma = String(val).replace('.', ',');
        var targetInt = String(Math.round(parseFloat(targetDot)));
        var matched = false;
        for (var i = 0; i < opts.length; i++) {{
          var txt = (opts[i].text || '').trim();
          var oval = (opts[i].value || '').trim();
          if (txt === val || oval === val || txt === targetDot || oval === targetDot ||
              txt === targetComma || oval === targetComma || txt === targetInt || oval === targetInt) {{
            el.selectedIndex = i;
            matched = true;
            break;
          }}
        }}
        if (!matched) return false;
      }} else {{
        var proto = tag === 'textarea' ? win.HTMLTextAreaElement.prototype : win.HTMLInputElement.prototype;
        var desc = Object.getOwnPropertyDescriptor(proto, 'value');
        if (desc && desc.set) {{
          desc.set.call(el, String(val));
        }} else {{
          el.value = String(val);
        }}
      }}
      el.dispatchEvent(new win.Event('input', {{ bubbles: true }}));
      el.dispatchEvent(new win.Event('change', {{ bubbles: true }}));
      el.dispatchEvent(new win.Event('keyup', {{ bubbles: true }}));
      el.dispatchEvent(new win.Event('blur', {{ bubbles: true }}));
      el.style.backgroundColor = '#DCFCE7';
      el.style.outline = '2px solid #16A34A';
      el.style.color = '#14532D';
      return true;
    }}
    function matchStudentInRow(rowTextNorm, rowRawText, al) {{
      var nie = String(al.nie || '').trim();
      if (nie.length >= 4 && rowRawText.indexOf(nie) !== -1) return true;
      var n1 = norm(al.nombreSeneca);
      var n2 = norm(al.nombreCompleto);
      if (n1 && rowTextNorm.indexOf(n1) !== -1) return true;
      if (n2 && rowTextNorm.indexOf(n2) !== -1) return true;
      var toks = tokens(al.nombreSeneca);
      if (toks.length >= 2) {{
        var hits = 0;
        for (var i = 0; i < toks.length; i++) {{
          if (rowTextNorm.indexOf(toks[i]) !== -1) hits++;
        }}
        if (hits === toks.length) return true;
      }}
      return false;
    }}
    function headerMatchesCriterion(headerNorm, critCode) {{
      var cn = norm(critCode);
      if (!cn) return false;
      if (headerNorm.indexOf(cn) !== -1) return true;
      var compactH = headerNorm.replace(/\\s+/g, '');
      var compactC = cn.replace(/\\s+/g, '');
      return compactH.indexOf(compactC) !== -1;
    }}
    function mapHeaderToInputIndices(row, inputs) {{
      var table = row.closest('table');
      if (!table) return [];
      var headers = [];
      var ths = table.querySelectorAll('thead th, thead td');
      if (!ths || ths.length === 0) {{
        var firstTr = table.querySelector('tr');
        if (firstTr && firstTr !== row) {{
          ths = firstTr.querySelectorAll('th, td');
        }}
      }}
      for (var i = 0; i < ths.length; i++) {{
        headers.push(norm(ths[i].innerText || ths[i].textContent || ''));
      }}
      var res = [];
      var cells = row.querySelectorAll('td, th');
      var colCursor = 0;
      for (var c = 0; c < cells.length; c++) {{
        var cell = cells[c];
        var cellInputs = getRowInputs(cell);
        var hText = colCursor < headers.length ? headers[colCursor] : '';
        for (var k = 0; k < cellInputs.length; k++) {{
          res.push({{ input: cellInputs[k], headerNorm: hText }});
        }}
        colCursor += (cell.colSpan || 1);
      }}
      return res;
    }}

    var docs = [];
    collectDocs(window, docs, []);
    var candidateRows = [];
    for (var d = 0; d < docs.length; d++) {{
      var rows = docs[d].querySelectorAll('tr, [role="row"]');
      for (var r = 0; r < rows.length; r++) {{
        var row = rows[r];
        if (row.querySelector('tr')) continue;
        var rowInputs = getRowInputs(row);
        if (rowInputs.length > 0) {{
          candidateRows.push({{
            row: row,
            inputs: rowInputs,
            rawText: String(row.innerText || row.textContent || ''),
            normText: norm(row.innerText || row.textContent || '')
          }});
        }}
      }}
    }}

    var totalConNota = 0;
    var sinNotaLocal = 0;
    var rellenados = 0;
    var noEncontrados = [];
    var multiplesColumnas = false;
    var maxCols = 0;
    for (var x = 0; x < candidateRows.length; x++) {{
      if (candidateRows[x].inputs.length > maxCols) maxCols = candidateRows[x].inputs.length;
    }}

    var isAll = CFG.criterioSeleccionado === '__ALL__';
    for (var a = 0; a < CFG.alumnos.length; a++) {{
      var al = CFG.alumnos[a];
      var notasMap = al.notas || {{}};
      var hasAny = false;
      if (isAll) {{
        for (var ci = 0; ci < CFG.criteriosActividad.length; ci++) {{
          if (notasMap[CFG.criteriosActividad[ci]]) {{ hasAny = true; break; }}
        }}
      }} else {{
        hasAny = Boolean(notasMap[CFG.criterioSeleccionado]);
      }}
      if (!hasAny) {{
        sinNotaLocal++;
        continue;
      }}
      totalConNota++;

      var matchedRow = null;
      for (var cr = 0; cr < candidateRows.length; cr++) {{
        if (matchStudentInRow(candidateRows[cr].normText, candidateRows[cr].rawText, al)) {{
          matchedRow = candidateRows[cr];
          break;
        }}
      }}
      if (!matchedRow) {{
        noEncontrados.push(al.nombreSeneca);
        continue;
      }}

      var inputs = matchedRow.inputs;
      if (isAll) {{
        var mapped = mapHeaderToInputIndices(matchedRow.row, inputs);
        var filledAnyForStudent = false;
        for (var ci2 = 0; ci2 < CFG.criteriosActividad.length; ci2++) {{
          var cod = CFG.criteriosActividad[ci2];
          var valCrit = notasMap[cod];
          if (!valCrit) continue;
          var targetInput = null;
          for (var m = 0; m < mapped.length; m++) {{
            if (headerMatchesCriterion(mapped[m].headerNorm, cod)) {{
              targetInput = mapped[m].input;
              break;
            }}
          }}
          if (!targetInput && inputs.length === CFG.criteriosActividad.length) {{
            targetInput = inputs[ci2];
          }}
          if (targetInput && setControlValue(targetInput, valCrit)) {{
            filledAnyForStudent = true;
          }}
        }}
        if (filledAnyForStudent) rellenados++;
        else noEncontrados.push(al.nombreSeneca + ' (sin columna)');
      }} else {{
        var valSingle = notasMap[CFG.criterioSeleccionado];
        var target = null;
        if (CFG.columnaIndice > 0) {{
          if (CFG.columnaIndice <= inputs.length) {{
            target = inputs[CFG.columnaIndice - 1];
          }}
        }} else if (inputs.length === 1) {{
          target = inputs[0];
        }} else {{
          var mappedSingle = mapHeaderToInputIndices(matchedRow.row, inputs);
          for (var ms = 0; ms < mappedSingle.length; ms++) {{
            if (headerMatchesCriterion(mappedSingle[ms].headerNorm, CFG.criterioSeleccionado)) {{
              target = mappedSingle[ms].input;
              break;
            }}
          }}
          if (!target && CFG.actividadNombre) {{
            var actNorm = norm(CFG.actividadNombre);
            for (var ma = 0; ma < mappedSingle.length; ma++) {{
              if (mappedSingle[ma].headerNorm && mappedSingle[ma].headerNorm.indexOf(actNorm) !== -1) {{
                target = mappedSingle[ma].input;
                break;
              }}
            }}
          }}
          if (!target) {{
            multiplesColumnas = true;
          }}
        }}
        if (target && setControlValue(target, valSingle)) {{
          rellenados++;
        }} else if (!multiplesColumnas) {{
          noEncontrados.push(al.nombreSeneca);
        }}
      }}
    }}

    var result = {{
      ok: rellenados > 0,
      totalConNota: totalConNota,
      rellenados: rellenados,
      sinNotaLocal: sinNotaLocal,
      noEncontrados: noEncontrados,
      multiplesColumnas: multiplesColumnas,
      maxColumnasDetectadas: maxCols,
      filasTablaDetectadas: candidateRows.length
    }};

    if (CFG.mostrarToastEnPagina) {{
      var prev = document.getElementById('cz-seneca-toast');
      if (prev) prev.remove();
      var box = document.createElement('div');
      box.id = 'cz-seneca-toast';
      box.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:999999;background:#0F172A;color:#F8FAFC;padding:12px 16px;border-radius:10px;font-family:sans-serif;font-size:13px;box-shadow:0 8px 24px rgba(0,0,0,0.3);max-width:340px;';
      box.innerText = multiplesColumnas
        ? ('Cuaderno de Zambrano: detectadas ' + maxCols + ' columnas en cada fila. Selecciona el número de columna destino.')
        : ('Cuaderno de Zambrano: ' + rellenados + '/' + totalConNota + ' notas rellenadas. Revisa y pulsa Guardar en Séneca.');
      document.body.appendChild(box);
      setTimeout(function() {{ if (box.parentNode) box.remove(); }}, 7000);
    }}

    return JSON.stringify(result);
  }} catch (err) {{
    return JSON.stringify({{
      ok: false,
      totalConNota: 0,
      rellenados: 0,
      sinNotaLocal: 0,
      noEncontrados: [],
      multiplesColumnas: false,
      maxColumnasDetectadas: 0,
      filasTablaDetectadas: 0,
      mensajeError: String(err && err.message ? err.message : err)
    }});
  }}
}})();"""
