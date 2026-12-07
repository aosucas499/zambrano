const BRIDGE_URL = "http://127.0.0.1:18492/payload.json";
const ext = typeof browser !== "undefined" ? browser : chrome;

let currentPayload = null;
let currentMeta = null;

const badgeEstado = document.getElementById("badgeEstado");
const infoCard = document.getElementById("infoCard");
const btnVolcar = document.getElementById("btnVolcar");
const btnRefrescar = document.getElementById("btnRefrescar");
const resultBox = document.getElementById("resultBox");

function escapeHtml(txt) {
  return String(txt || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function showResult(kind, text) {
  resultBox.className = `result ${kind}`;
  resultBox.textContent = text;
}

function clearResult() {
  resultBox.className = "result";
  resultBox.textContent = "";
}

async function cargarPayload() {
  clearResult();
  badgeEstado.className = "badge badge-err";
  badgeEstado.textContent = "Conectando…";
  btnVolcar.disabled = true;

  try {
    const resp = await fetch(BRIDGE_URL, { cache: "no-store" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    if (!data || !data.ok) throw new Error("Respuesta no válida");

    currentPayload = data.payload || {};
    currentMeta = data.meta || {};

    const alumnos = Array.isArray(currentPayload.alumnos) ? currentPayload.alumnos : [];
    const conNota = Number(currentMeta.conNota || 0);
    const critLabel = currentPayload.criterioSeleccionado === "__ALL__"
      ? "Todos los criterios"
      : (currentPayload.criterioSeleccionado || "—");

    badgeEstado.className = "badge badge-ok";
    badgeEstado.textContent = "Conectado";

    if (!currentPayload.actividadNombre || alumnos.length === 0 || conNota === 0) {
      infoCard.innerHTML = `
        <div class="row"><strong>Actividad:</strong> ${escapeHtml(currentPayload.actividadNombre || "Ninguna")}</div>
        <div class="row"><strong>Notas listas:</strong> ${conNota} / ${alumnos.length}</div>
        <div class="row">Elige una actividad y criterios con notas en Cuaderno de Zambrano.</div>
      `;
      btnVolcar.disabled = true;
      return;
    }

    infoCard.innerHTML = `
      <div class="row"><strong>Actividad:</strong> ${escapeHtml(currentPayload.actividadNombre)}</div>
      <div class="row"><strong>Criterio:</strong> ${escapeHtml(critLabel)}</div>
      <div class="row"><strong>Formato:</strong> ${escapeHtml(currentMeta.formato || "—")} &nbsp;·&nbsp; <strong>Columna:</strong> ${currentPayload.columnaIndice > 0 ? currentPayload.columnaIndice : "Auto"}</div>
      <div class="row"><strong>Alumnado listo:</strong> ${conNota} / ${alumnos.length} con nota</div>
    `;
    btnVolcar.disabled = false;
  } catch (err) {
    currentPayload = null;
    badgeEstado.className = "badge badge-err";
    badgeEstado.textContent = "Sin conexión";
    infoCard.innerHTML =
      "No se detectó el Asistente de Séneca abierto en <b>Cuaderno de Zambrano</b> (<code>127.0.0.1:18492</code>). " +
      "Abre 'Volcar a Séneca' en la aplicación de escritorio y pulsa ↻.";
    btnVolcar.disabled = true;
  }
}

/**
 * Función autocontenida inyectada en cada frame de la pestaña activa de Séneca.
 * Bypassea CSP restrictivas al ejecutarse via browser/chrome.scripting.executeScript.
 */
function inyectarVolcadoEnFrame(CFG) {
  try {
    function norm(s) {
      return String(s || "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .replace(/[^a-z0-9\s]/g, " ")
        .replace(/\s+/g, " ")
        .trim();
    }
    function tokens(s) {
      return norm(s).split(" ").filter(function (t) { return t.length >= 2; });
    }
    function isEditableControl(el) {
      if (!el || el.disabled || el.readOnly) return false;
      var tag = (el.tagName || "").toLowerCase();
      if (tag === "input") {
        var tp = (el.getAttribute("type") || "text").toLowerCase();
        if (["hidden", "checkbox", "radio", "button", "submit", "reset", "image", "file"].indexOf(tp) !== -1) {
          return false;
        }
      } else if (tag !== "select" && tag !== "textarea") {
        return false;
      }
      try {
        var cs = window.getComputedStyle(el);
        if (cs.display === "none" || cs.visibility === "hidden") return false;
        if (el.offsetWidth === 0 && el.offsetHeight === 0) return false;
      } catch (e) {}
      return true;
    }
    function getRowInputs(row) {
      var raw = row.querySelectorAll("input, select, textarea");
      var list = [];
      for (var i = 0; i < raw.length; i++) {
        if (isEditableControl(raw[i])) list.push(raw[i]);
      }
      return list;
    }
    function setControlValue(el, val) {
      var tag = (el.tagName || "").toLowerCase();
      el.focus();
      if (tag === "select") {
        var opts = el.options || [];
        var targetDot = String(val).replace(",", ".");
        var targetComma = String(val).replace(".", ",");
        var targetInt = String(Math.round(parseFloat(targetDot)));
        var matched = false;
        for (var i = 0; i < opts.length; i++) {
          var txt = (opts[i].text || "").trim();
          var oval = (opts[i].value || "").trim();
          if (txt === val || oval === val || txt === targetDot || oval === targetDot ||
              txt === targetComma || oval === targetComma || txt === targetInt || oval === targetInt) {
            el.selectedIndex = i;
            matched = true;
            break;
          }
        }
        if (!matched) return false;
      } else {
        var proto = tag === "textarea" ? window.HTMLTextAreaElement.prototype : window.HTMLInputElement.prototype;
        var desc = Object.getOwnPropertyDescriptor(proto, "value");
        if (desc && desc.set) {
          desc.set.call(el, String(val));
        } else {
          el.value = String(val);
        }
      }
      el.dispatchEvent(new window.Event("input", { bubbles: true }));
      el.dispatchEvent(new window.Event("change", { bubbles: true }));
      el.dispatchEvent(new window.Event("keyup", { bubbles: true }));
      el.dispatchEvent(new window.Event("blur", { bubbles: true }));
      el.style.backgroundColor = "#DCFCE7";
      el.style.outline = "2px solid #16A34A";
      el.style.color = "#14532D";
      return true;
    }
    function matchStudentInRow(rowTextNorm, rowRawText, al) {
      var nie = String(al.nie || "").trim();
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
      var compactH = headerNorm.replace(/\s+/g, "");
      var compactC = cn.replace(/\s+/g, "");
      return compactH.indexOf(compactC) !== -1;
    }
    function mapHeaderToInputIndices(row) {
      var table = row.closest("table");
      if (!table) return [];
      var headers = [];
      var ths = table.querySelectorAll("thead th, thead td");
      if (!ths || ths.length === 0) {
        var firstTr = table.querySelector("tr");
        if (firstTr && firstTr !== row) {
          ths = firstTr.querySelectorAll("th, td");
        }
      }
      for (var i = 0; i < ths.length; i++) {
        headers.push(norm(ths[i].innerText || ths[i].textContent || ""));
      }
      var res = [];
      var cells = row.querySelectorAll("td, th");
      var colCursor = 0;
      for (var c = 0; c < cells.length; c++) {
        var cell = cells[c];
        var cellInputs = getRowInputs(cell);
        var hText = colCursor < headers.length ? headers[colCursor] : "";
        for (var k = 0; k < cellInputs.length; k++) {
          res.push({ input: cellInputs[k], headerNorm: hText });
        }
        colCursor += (cell.colSpan || 1);
      }
      return res;
    }

    var candidateRows = [];
    var rows = document.querySelectorAll('tr, [role="row"]');
    for (var r = 0; r < rows.length; r++) {
      var row = rows[r];
      if (row.querySelector("tr")) continue;
      var rowInputs = getRowInputs(row);
      if (rowInputs.length > 0) {
        candidateRows.push({
          row: row,
          inputs: rowInputs,
          rawText: String(row.innerText || row.textContent || ""),
          normText: norm(row.innerText || row.textContent || "")
        });
      }
    }

    if (candidateRows.length === 0) {
      return {
        ok: false,
        totalConNota: 0,
        rellenados: 0,
        sinNotaLocal: 0,
        noEncontrados: [],
        multiplesColumnas: false,
        maxColumnasDetectadas: 0,
        filasTablaDetectadas: 0
      };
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

    var isAll = CFG.criterioSeleccionado === "__ALL__";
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
        var mapped = mapHeaderToInputIndices(matchedRow.row);
        var filledAny = false;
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
            filledAny = true;
          }
        }
        if (filledAny) rellenados++;
        else noEncontrados.push(al.nombreSeneca + " (sin columna)");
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
          var mappedSingle = mapHeaderToInputIndices(matchedRow.row);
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

    if (rellenados > 0) {
      var prev = document.getElementById("cz-seneca-toast");
      if (prev) prev.remove();
      var box = document.createElement("div");
      box.id = "cz-seneca-toast";
      box.style.cssText =
        "position:fixed;bottom:18px;right:18px;z-index:999999;background:#0F172A;color:#F8FAFC;" +
        "padding:12px 16px;border-radius:10px;font-family:sans-serif;font-size:13px;" +
        "box-shadow:0 8px 24px rgba(0,0,0,0.3);max-width:340px;";
      box.innerText =
        "Cuaderno de Zambrano: " + rellenados + "/" + totalConNota +
        " notas volcadas. Revisa y pulsa Guardar en Séneca.";
      if (document.body) {
        document.body.appendChild(box);
        setTimeout(function () { if (box.parentNode) box.remove(); }, 7000);
      }
    }

    return {
      ok: rellenados > 0,
      totalConNota: totalConNota,
      rellenados: rellenados,
      sinNotaLocal: sinNotaLocal,
      noEncontrados: noEncontrados,
      multiplesColumnas: multiplesColumnas,
      maxColumnasDetectadas: maxCols,
      filasTablaDetectadas: candidateRows.length
    };
  } catch (err) {
    return {
      ok: false,
      totalConNota: 0,
      rellenados: 0,
      sinNotaLocal: 0,
      noEncontrados: [],
      multiplesColumnas: false,
      maxColumnasDetectadas: 0,
      filasTablaDetectadas: 0,
      mensajeError: String(err && err.message ? err.message : err)
    };
  }
}

async function volcarEnPestanaActiva() {
  if (!currentPayload) return;
  clearResult();
  btnVolcar.disabled = true;
  try {
    const tabs = await ext.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id) {
      showResult("err", "No se encontró ninguna pestaña activa.");
      return;
    }
    const injected = await ext.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      func: inyectarVolcadoEnFrame,
      args: [currentPayload]
    });

    const frameResults = (injected || []).map((r) => r && r.result).filter(Boolean);
    const conTabla = frameResults.filter((r) => r.filasTablaDetectadas > 0);
    if (conTabla.length === 0) {
      const errRes = frameResults.find((r) => r.mensajeError);
      if (errRes) {
        showResult("err", `Error en la página: ${errRes.mensajeError}`);
      } else {
        showResult("err", "No se detectó una tabla editable de calificaciones en esta pestaña.");
      }
      return;
    }

    // Prioriza el frame donde se rellenaron notas; si ninguno, el de mayor número de filas.
    conTabla.sort((a, b) => (b.rellenados - a.rellenados) || (b.filasTablaDetectadas - a.filasTablaDetectadas));
    const best = conTabla[0];

    if (best.multiplesColumnas) {
      showResult(
        "warn",
        `Detectadas ${best.maxColumnasDetectadas} columnas por fila. Selecciona el número de 'Columna destino' en Cuaderno de Zambrano y pulsa ↻ aquí.`
      );
      return;
    }

    if (best.noEncontrados && best.noEncontrados.length > 0) {
      const muestra = best.noEncontrados.slice(0, 4).join(", ");
      const extra = best.noEncontrados.length > 4 ? ` (+${best.noEncontrados.length - 4})` : "";
      showResult(
        best.rellenados > 0 ? "warn" : "err",
        `Volcadas ${best.rellenados}/${best.totalConNota} notas. Sin coincidencia: ${muestra}${extra}.`
      );
      return;
    }

    showResult(
      "ok",
      `¡Listo! ${best.rellenados}/${best.totalConNota} notas volcadas en verde. Revisa y pulsa Guardar en Séneca.`
    );
  } catch (err) {
    showResult(
      "err",
      `No se pudo inyectar en esta pestaña (${err && err.message ? err.message : err}). Asegúrate de estar en una página web de Séneca.`
    );
  } finally {
    btnVolcar.disabled = !currentPayload;
  }
}

btnRefrescar.addEventListener("click", cargarPayload);
btnVolcar.addEventListener("click", volcarEnPestanaActiva);
document.addEventListener("DOMContentLoaded", cargarPayload);
