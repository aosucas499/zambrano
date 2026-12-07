package com.example.util

import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import com.example.data.model.NotaEvaluacion
import org.json.JSONArray
import org.json.JSONObject
import java.util.Locale
import kotlin.math.roundToInt

enum class FormatoNotaSeneca(val etiqueta: String, val ejemplo: String) {
    COMA("Coma (8,5)", "8,5"),
    PUNTO("Punto (8.5)", "8.5"),
    ENTERO("Entero (9)", "9")
}

data class AlumnoNotaVolcado(
    val alumno: Alumno,
    val nombreSeneca: String,
    val notasPorCriterio: Map<String, String>
)

data class SenecaVolcadoResultado(
    val ok: Boolean = false,
    val totalConNota: Int = 0,
    val rellenados: Int = 0,
    val sinNotaLocal: Int = 0,
    val noEncontrados: List<String> = emptyList(),
    val multiplesColumnas: Boolean = false,
    val maxColumnasDetectadas: Int = 0,
    val filasTablaDetectadas: Int = 0,
    val mensajeError: String? = null
)

object SenecaWebAssistantHelper {

    const val URL_SENECA_PORTAL = "https://www.juntadeandalucia.es/educacion/senecav2/"
    const val URL_PORTAL_DOCENTE = "https://portaldocente.juntadeandalucia.es/portaldocente/"
    const val CRITERIO_TODOS = "__ALL__"

    fun formatearNota(valor: Double, formato: FormatoNotaSeneca): String {
        return when (formato) {
            FormatoNotaSeneca.COMA -> String.format(Locale.US, "%.1f", valor).replace('.', ',')
            FormatoNotaSeneca.PUNTO -> String.format(Locale.US, "%.1f", valor)
            FormatoNotaSeneca.ENTERO -> valor.roundToInt().coerceIn(1, 10).toString()
        }
    }

    fun nombreSenecaDe(al: Alumno): String {
        return when {
            al.primerApellido.isNotBlank() -> {
                val apellidos = if (al.segundoApellido.isNotBlank()) {
                    "${al.primerApellido} ${al.segundoApellido}"
                } else {
                    al.primerApellido
                }
                "$apellidos, ${al.nombre}".trim()
            }
            else -> al.nombreCompleto
        }
    }

    fun ordenarAlumnosSeneca(alumnos: List<Alumno>): List<Alumno> {
        return alumnos.sortedWith(
            compareBy<Alumno> { it.primerApellido.lowercase() }
                .thenBy { it.segundoApellido.lowercase() }
                .thenBy { it.nombre.lowercase() }
        )
    }

    fun construirFilasVolcado(
        alumnos: List<Alumno>,
        actividad: ActividadEvaluacion,
        criteriosActividad: List<String>,
        notas: List<NotaEvaluacion>,
        formato: FormatoNotaSeneca
    ): List<AlumnoNotaVolcado> {
        val ordenados = ordenarAlumnosSeneca(alumnos)
        return ordenados.map { al ->
            val mapCrit = linkedMapOf<String, String>()
            criteriosActividad.forEach { cod ->
                val nota = notas.filter { n ->
                    n.alumnoNombre.equals(al.nombreCompleto, ignoreCase = true) &&
                        n.actividadId == actividad.id &&
                        n.criterioCodigo == cod
                }.maxByOrNull { it.id }
                val valor = nota?.valor
                if (valor != null) {
                    mapCrit[cod] = formatearNota(valor, formato)
                }
            }
            AlumnoNotaVolcado(
                alumno = al,
                nombreSeneca = nombreSenecaDe(al),
                notasPorCriterio = mapCrit
            )
        }
    }

    fun construirTextoColumnaCriterio(
        filas: List<AlumnoNotaVolcado>,
        criterioSeleccionado: String,
        criteriosActividad: List<String>
    ): String {
        val cols = if (criterioSeleccionado == CRITERIO_TODOS) {
            criteriosActividad
        } else {
            listOf(criterioSeleccionado)
        }
        val sb = StringBuilder()
        sb.append((listOf("Apellidos, Nombre") + cols).joinToString("\t")).append("\n")
        filas.forEach { fila ->
            val valores = cols.map { cod -> fila.notasPorCriterio[cod] ?: "" }
            sb.append((listOf(fila.nombreSeneca) + valores).joinToString("\t")).append("\n")
        }
        return sb.toString()
    }

    fun generarScriptVolcado(
        filas: List<AlumnoNotaVolcado>,
        actividadNombre: String,
        criterioSeleccionado: String,
        criteriosActividad: List<String>,
        columnaIndice: Int = 0,
        mostrarToastEnPagina: Boolean = false
    ): String {
        val alumnosJson = JSONArray()
        filas.forEach { f ->
            val obj = JSONObject()
            obj.put("nombreSeneca", f.nombreSeneca)
            obj.put("nombreCompleto", f.alumno.nombreCompleto)
            obj.put("nie", f.alumno.nie)
            val notasObj = JSONObject()
            f.notasPorCriterio.forEach { (k, v) -> notasObj.put(k, v) }
            obj.put("notas", notasObj)
            alumnosJson.put(obj)
        }

        val criteriosJson = JSONArray()
        criteriosActividad.forEach { criteriosJson.put(it) }

        val config = JSONObject()
        config.put("actividadNombre", actividadNombre)
        config.put("criterioSeleccionado", criterioSeleccionado)
        config.put("criteriosActividad", criteriosJson)
        config.put("columnaIndice", columnaIndice)
        config.put("mostrarToastEnPagina", mostrarToastEnPagina)
        config.put("alumnos", alumnosJson)

        val payload = config.toString()
        return buildInjectorScript(payload)
    }

    fun parsearResultadoVolcado(rawJsResult: String?): SenecaVolcadoResultado {
        if (rawJsResult.isNullOrBlank() || rawJsResult == "null") {
            return SenecaVolcadoResultado(
                ok = false,
                mensajeError = "No se pudo leer respuesta de la página actual."
            )
        }
        return try {
            var cleaned = rawJsResult.trim()
            if (cleaned.startsWith("\"") && cleaned.endsWith("\"")) {
                cleaned = org.json.JSONTokener(cleaned).nextValue().toString()
            }
            val json = JSONObject(cleaned)
            val missing = mutableListOf<String>()
            val arr = json.optJSONArray("noEncontrados")
            if (arr != null) {
                for (i in 0 until arr.length()) {
                    missing.add(arr.optString(i))
                }
            }
            SenecaVolcadoResultado(
                ok = json.optBoolean("ok", false),
                totalConNota = json.optInt("totalConNota", 0),
                rellenados = json.optInt("rellenados", 0),
                sinNotaLocal = json.optInt("sinNotaLocal", 0),
                noEncontrados = missing,
                multiplesColumnas = json.optBoolean("multiplesColumnas", false),
                maxColumnasDetectadas = json.optInt("maxColumnasDetectadas", 0),
                filasTablaDetectadas = json.optInt("filasTablaDetectadas", 0),
                mensajeError = json.optString("mensajeError", "").ifBlank { null }
            )
        } catch (e: Exception) {
            SenecaVolcadoResultado(
                ok = false,
                mensajeError = "Error analizando resultado: ${e.message ?: "desconocido"}"
            )
        }
    }

    private fun buildInjectorScript(payloadJson: String): String {
        return """
        (function() {
          try {
            var CFG = $payloadJson;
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
            function collectDocs(win, out, seen) {
              try {
                if (!win || !win.document || seen.indexOf(win.document) !== -1) return;
                seen.push(win.document);
                out.push(win.document);
                var frames = win.document.querySelectorAll('iframe, frame');
                for (var i = 0; i < frames.length; i++) {
                  try {
                    if (frames[i].contentWindow) collectDocs(frames[i].contentWindow, out, seen);
                  } catch (e) {}
                }
              } catch (e) {}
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
                return false;
              }
              try {
                var cs = (el.ownerDocument.defaultView || window).getComputedStyle(el);
                if (cs.display === 'none' || cs.visibility === 'hidden') return false;
                if (el.offsetWidth === 0 && el.offsetHeight === 0) return false;
              } catch (e) {}
              return true;
            }
            function getRowInputs(row) {
              var raw = row.querySelectorAll('input, select, textarea');
              var list = [];
              for (var i = 0; i < raw.length; i++) {
                if (isEditableControl(raw[i])) list.push(raw[i]);
              }
              return list;
            }
            function setControlValue(el, val) {
              var doc = el.ownerDocument;
              var win = doc.defaultView || window;
              var tag = (el.tagName || '').toLowerCase();
              el.focus();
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
              } else {
                var proto = tag === 'textarea' ? win.HTMLTextAreaElement.prototype : win.HTMLInputElement.prototype;
                var desc = Object.getOwnPropertyDescriptor(proto, 'value');
                if (desc && desc.set) {
                  desc.set.call(el, String(val));
                } else {
                  el.value = String(val);
                }
              }
              el.dispatchEvent(new win.Event('input', { bubbles: true }));
              el.dispatchEvent(new win.Event('change', { bubbles: true }));
              el.dispatchEvent(new win.Event('keyup', { bubbles: true }));
              el.dispatchEvent(new win.Event('blur', { bubbles: true }));
              el.style.backgroundColor = '#DCFCE7';
              el.style.outline = '2px solid #16A34A';
              el.style.color = '#14532D';
              return true;
            }
            function matchStudentInRow(rowTextNorm, rowRawText, al) {
              var nie = String(al.nie || '').trim();
              if (nie.length >= 4 && rowRawText.indexOf(nie) !== -1) return true;
              var n1 = norm(al.nombreSeneca);
              var n2 = norm(al.nombreCompleto);
              if (n1 && rowTextNorm.indexOf(n1) !== -1) return true;
              if (n2 && rowTextNorm.indexOf(n2) !== -1) return true;
              var toks = tokens(al.nombreSeneca);
              if (toks.length >= 2) {
                var hits = 0;
                for (var i = 0; i < toks.length; i++) {
                  if (rowTextNorm.indexOf(toks[i]) !== -1) hits++;
                }
                if (hits === toks.length) return true;
              }
              return false;
            }
            function headerMatchesCriterion(headerNorm, critCode) {
              var cn = norm(critCode);
              if (!cn) return false;
              if (headerNorm.indexOf(cn) !== -1) return true;
              var compactH = headerNorm.replace(/\s+/g, '');
              var compactC = cn.replace(/\s+/g, '');
              return compactH.indexOf(compactC) !== -1;
            }
            function mapHeaderToInputIndices(row, inputs) {
              var table = row.closest('table');
              if (!table) return [];
              var headers = [];
              var ths = table.querySelectorAll('thead th, thead td');
              if (!ths || ths.length === 0) {
                var firstTr = table.querySelector('tr');
                if (firstTr && firstTr !== row) {
                  ths = firstTr.querySelectorAll('th, td');
                }
              }
              for (var i = 0; i < ths.length; i++) {
                headers.push(norm(ths[i].innerText || ths[i].textContent || ''));
              }
              var res = [];
              var cells = row.querySelectorAll('td, th');
              var colCursor = 0;
              for (var c = 0; c < cells.length; c++) {
                var cell = cells[c];
                var cellInputs = getRowInputs(cell);
                var hText = colCursor < headers.length ? headers[colCursor] : '';
                for (var k = 0; k < cellInputs.length; k++) {
                  res.push({ input: cellInputs[k], headerNorm: hText });
                }
                colCursor += (cell.colSpan || 1);
              }
              return res;
            }

            var docs = [];
            collectDocs(window, docs, []);
            var candidateRows = [];
            for (var d = 0; d < docs.length; d++) {
              var rows = docs[d].querySelectorAll('tr, [role="row"]');
              for (var r = 0; r < rows.length; r++) {
                var row = rows[r];
                if (row.querySelector('tr')) continue;
                var rowInputs = getRowInputs(row);
                if (rowInputs.length > 0) {
                  candidateRows.push({
                    row: row,
                    inputs: rowInputs,
                    rawText: String(row.innerText || row.textContent || ''),
                    normText: norm(row.innerText || row.textContent || '')
                  });
                }
              }
            }

            var totalConNota = 0;
            var sinNotaLocal = 0;
            var rellenados = 0;
            var noEncontrados = [];
            var multiplesColumnas = false;
            var maxCols = 0;
            for (var x = 0; x < candidateRows.length; x++) {
              if (candidateRows[x].inputs.length > maxCols) maxCols = candidateRows[x].inputs.length;
            }

            var isAll = CFG.criterioSeleccionado === '__ALL__';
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
              for (var cr = 0; cr < candidateRows.length; cr++) {
                if (matchStudentInRow(candidateRows[cr].normText, candidateRows[cr].rawText, al)) {
                  matchedRow = candidateRows[cr];
                  break;
                }
              }
              if (!matchedRow) {
                noEncontrados.push(al.nombreSeneca);
                continue;
              }

              var inputs = matchedRow.inputs;
              if (isAll) {
                var mapped = mapHeaderToInputIndices(matchedRow.row, inputs);
                var filledAnyForStudent = false;
                for (var ci2 = 0; ci2 < CFG.criteriosActividad.length; ci2++) {
                  var cod = CFG.criteriosActividad[ci2];
                  var valCrit = notasMap[cod];
                  if (!valCrit) continue;
                  var targetInput = null;
                  for (var m = 0; m < mapped.length; m++) {
                    if (headerMatchesCriterion(mapped[m].headerNorm, cod)) {
                      targetInput = mapped[m].input;
                      break;
                    }
                  }
                  if (!targetInput && inputs.length === CFG.criteriosActividad.length) {
                    targetInput = inputs[ci2];
                  }
                  if (targetInput && setControlValue(targetInput, valCrit)) {
                    filledAnyForStudent = true;
                  }
                }
                if (filledAnyForStudent) rellenados++;
                else noEncontrados.push(al.nombreSeneca + ' (sin columna)');
              } else {
                var valSingle = notasMap[CFG.criterioSeleccionado];
                var target = null;
                if (CFG.columnaIndice > 0) {
                  if (CFG.columnaIndice <= inputs.length) {
                    target = inputs[CFG.columnaIndice - 1];
                  }
                } else if (inputs.length === 1) {
                  target = inputs[0];
                } else {
                  var mappedSingle = mapHeaderToInputIndices(matchedRow.row, inputs);
                  for (var ms = 0; ms < mappedSingle.length; ms++) {
                    if (headerMatchesCriterion(mappedSingle[ms].headerNorm, CFG.criterioSeleccionado)) {
                      target = mappedSingle[ms].input;
                      break;
                    }
                  }
                  if (!target && CFG.actividadNombre) {
                    var actNorm = norm(CFG.actividadNombre);
                    for (var ma = 0; ma < mappedSingle.length; ma++) {
                      if (mappedSingle[ma].headerNorm && mappedSingle[ma].headerNorm.indexOf(actNorm) !== -1) {
                        target = mappedSingle[ma].input;
                        break;
                      }
                    }
                  }
                  if (!target) {
                    multiplesColumnas = true;
                  }
                }
                if (target && setControlValue(target, valSingle)) {
                  rellenados++;
                } else if (!multiplesColumnas) {
                  noEncontrados.push(al.nombreSeneca);
                }
              }
            }

            var result = {
              ok: rellenados > 0,
              totalConNota: totalConNota,
              rellenados: rellenados,
              sinNotaLocal: sinNotaLocal,
              noEncontrados: noEncontrados,
              multiplesColumnas: multiplesColumnas,
              maxColumnasDetectadas: maxCols,
              filasTablaDetectadas: candidateRows.length
            };

            if (CFG.mostrarToastEnPagina) {
              var prev = document.getElementById('cz-seneca-toast');
              if (prev) prev.remove();
              var box = document.createElement('div');
              box.id = 'cz-seneca-toast';
              box.style.cssText = 'position:fixed;bottom:18px;right:18px;z-index:999999;background:#0F172A;color:#F8FAFC;padding:12px 16px;border-radius:10px;font-family:sans-serif;font-size:13px;box-shadow:0 8px 24px rgba(0,0,0,0.3);max-width:340px;';
              box.innerText = multiplesColumnas
                ? ('Cuaderno de Zambrano: detectadas ' + maxCols + ' columnas en cada fila. Selecciona el número de columna destino.')
                : ('Cuaderno de Zambrano: ' + rellenados + '/' + totalConNota + ' notas rellenadas. Revisa y pulsa Guardar en Séneca.');
              document.body.appendChild(box);
              setTimeout(function() { if (box.parentNode) box.remove(); }, 7000);
            }

            return JSON.stringify(result);
          } catch (err) {
            return JSON.stringify({
              ok: false,
              totalConNota: 0,
              rellenados: 0,
              sinNotaLocal: 0,
              noEncontrados: [],
              multiplesColumnas: false,
              maxColumnasDetectadas: 0,
              filasTablaDetectadas: 0,
              mensajeError: String(err && err.message ? err.message : err)
            });
          }
        })();
        """.trimIndent()
    }
}
