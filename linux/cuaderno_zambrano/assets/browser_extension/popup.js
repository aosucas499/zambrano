const BRIDGE_URL = "http://127.0.0.1:18492/payload.json";
const ext = typeof browser !== "undefined" ? browser : chrome;

let currentPayload = null;
let currentMeta = null;
let detectedColumns = [];
let detectedMode = "NO_DETECTADO";
let guiaIdx = 0;

const badgeEstado = document.getElementById("badgeEstado");
const infoCard = document.getElementById("infoCard");
const colRow = document.getElementById("colRow");
const colSelect = document.getElementById("colSelect");
const btnDetectarCols = document.getElementById("btnDetectarCols");
const navGuide = document.getElementById("navGuide");
const navGuideText = document.getElementById("navGuideText");
const btnPrevAlumno = document.getElementById("btnPrevAlumno");
const btnNextAlumno = document.getElementById("btnNextAlumno");
const btnAbrirAlumno = document.getElementById("btnAbrirAlumno");
const btnVolcar = document.getElementById("btnVolcar");
const btnDiagnostico = document.getElementById("btnDiagnostico");
const btnRefrescar = document.getElementById("btnRefrescar");
const resultBox = document.getElementById("resultBox");
const diagPanel = document.getElementById("diagPanel");
const diagText = document.getElementById("diagText");
const btnCopiarDiag = document.getElementById("btnCopiarDiag");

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

function showDiagnostic(text) {
  diagText.textContent = text || "Sin información de diagnóstico.";
  diagPanel.className = "diag-panel visible";
}

function clearDiagnostic() {
  diagPanel.className = "diag-panel";
  diagText.textContent = "";
}

function getSelectedColumnIndex() {
  const selVal = Number(colSelect && colSelect.value ? colSelect.value : 0);
  if (!Number.isNaN(selVal) && selVal > 0) return selVal;
  return Number((currentPayload && currentPayload.columnaIndice) || 0);
}

function getAlumnosConNota() {
  if (!currentPayload || !Array.isArray(currentPayload.alumnos)) return [];
  const crit = currentPayload.criterioSeleccionado || "";
  const crits = Array.isArray(currentPayload.criteriosActividad) ? currentPayload.criteriosActividad : [];
  if (crit === "__ALL__") {
    return currentPayload.alumnos.filter((a) => crits.some((c) => a.notas && a.notas[c]));
  }
  return currentPayload.alumnos.filter((a) => a.notas && a.notas[crit]);
}

function populateColumnSelect(cols) {
  detectedColumns = Array.isArray(cols) ? cols : [];
  const prevVal = Number(colSelect.value || (currentPayload && currentPayload.columnaIndice) || 0);
  colSelect.innerHTML = "";

  const sugerida = detectedColumns.find((c) => c.coincideSugerido);
  const autoOpt = document.createElement("option");
  autoOpt.value = "0";
  autoOpt.textContent = sugerida
    ? `Auto (★ ${sugerida.indice}. ${sugerida.titulo})`
    : "Auto (por cabecera o única)";
  colSelect.appendChild(autoOpt);

  if (detectedColumns.length > 0) {
    detectedColumns.forEach((c) => {
      const tipo = c.tipo === "EDITABLE_ABIERTA" ? "Abierta" : (c.tipo === "NAVEGACION" ? "Ficha" : "Clic");
      const opt = document.createElement("option");
      opt.value = String(c.indice);
      opt.textContent = `${c.indice}. ${c.titulo} [${tipo}]${c.coincideSugerido ? " ★" : ""}`;
      colSelect.appendChild(opt);
    });
  } else {
    for (let i = 1; i <= 12; i++) {
      const opt = document.createElement("option");
      opt.value = String(i);
      opt.textContent = `Columna ${i}`;
      colSelect.appendChild(opt);
    }
  }

  const hasPrev = Array.from(colSelect.options).some((o) => Number(o.value) === prevVal);
  colSelect.value = hasPrev ? String(prevVal) : "0";
}

function updateNavGuide() {
  const conNota = getAlumnosConNota();
  if (detectedMode !== "NAVEGACION_POR_ALUMNO" || conNota.length === 0) {
    navGuide.className = "nav-guide";
    return;
  }
  if (guiaIdx >= conNota.length || guiaIdx < 0) guiaIdx = 0;
  const al = conNota[guiaIdx];
  const crit = currentPayload.criterioSeleccionado || "";
  const crits = Array.isArray(currentPayload.criteriosActividad) ? currentPayload.criteriosActividad : [];
  const nota = crit === "__ALL__"
    ? (crits.map((c) => al.notas && al.notas[c]).find(Boolean) || "—")
    : ((al.notas && al.notas[crit]) || "—");
  navGuideText.innerHTML =
    `<strong>Modo ficha (${guiaIdx + 1}/${conNota.length}):</strong> ${escapeHtml(al.nombreSeneca)} · Nota: <strong>${escapeHtml(nota)}</strong>`;
  navGuide.className = "nav-guide visible";
}

async function escanearColumnasPestana() {
  if (!currentPayload) return;
  try {
    const tabs = await ext.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id) return;
    const injected = await ext.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      func: ejecutarAccionEnFrame,
      args: [{ mode: "SCAN_COLUMNS", cfg: currentPayload }]
    });
    const scans = (injected || []).map((r) => r && r.result).filter(Boolean);
    if (scans.length === 0) return;
    scans.sort((a, b) =>
      ((b.columnas ? b.columnas.length : 0) - (a.columnas ? a.columnas.length : 0)) ||
      ((b.alumnosEnTabla || 0) - (a.alumnosEnTabla || 0))
    );
    const best = scans[0];
    detectedMode = best.modoPantalla || "NO_DETECTADO";
    if (Array.isArray(best.columnas) && best.columnas.length > 0) {
      populateColumnSelect(best.columnas);
    }
    updateNavGuide();
  } catch (e) {}
}

async function cargarPayload() {
  clearResult();
  clearDiagnostic();
  badgeEstado.className = "badge badge-err";
  badgeEstado.textContent = "Conectando…";
  btnVolcar.disabled = true;
  btnDiagnostico.disabled = true;
  colRow.className = "col-row";
  navGuide.className = "nav-guide";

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
    btnDiagnostico.disabled = alumnos.length === 0;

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
      <div class="row"><strong>Formato:</strong> ${escapeHtml(currentMeta.formato || "—")} · <strong>Listas:</strong> ${conNota}/${alumnos.length}</div>
    `;
    colRow.className = currentPayload.criterioSeleccionado === "__ALL__" ? "col-row" : "col-row visible";
    populateColumnSelect([]);
    btnVolcar.disabled = false;
    await escanearColumnasPestana();
  } catch (err) {
    currentPayload = null;
    badgeEstado.className = "badge badge-err";
    badgeEstado.textContent = "Sin conexión";
    infoCard.innerHTML =
      "No se detectó el Asistente de Séneca abierto en <b>Cuaderno de Zambrano</b> (<code>127.0.0.1:18492</code>). " +
      "Abre 'Volcar a Séneca' en la aplicación de escritorio y pulsa ↻.";
    btnVolcar.disabled = true;
    btnDiagnostico.disabled = true;
  }
}

/**
 * Función autocontenida inyectada en cada frame de la pestaña activa de Séneca.
 * Soporta mode = "FILL", "SCAN_COLUMNS", "OPEN_STUDENT" y "DIAGNOSE".
 */
function ejecutarAccionEnFrame(REQ) {
  try {
    var CFG = (REQ && REQ.cfg) || {};
    var MODE = (REQ && REQ.mode) || "FILL";

    function norm(s) {
      return String(s || "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .replace(/[^a-z0-9\s]/g, " ")
        .replace(/\s+/g, " ")
        .trim();
    }
    function cleanRawLabel(s) {
      return String(s || "").replace(/\s+/g, " ").trim();
    }
    function tokens(s) {
      return norm(s).split(" ").filter(function (t) { return t.length >= 2; });
    }
    function isVisible(el) {
      if (!el || el.nodeType !== 1) return false;
      try {
        var win = (el.ownerDocument && el.ownerDocument.defaultView) || window;
        var cs = win.getComputedStyle(el);
        if (cs && (cs.display === "none" || cs.visibility === "hidden")) return false;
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
          var all = rootNode.querySelectorAll ? rootNode.querySelectorAll("*") : [];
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
          var frames = win.document.querySelectorAll("iframe, frame");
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
      if ((el.getAttribute("type") || "").toLowerCase() === "search") return true;
      var meta = norm(
        (el.getAttribute("placeholder") || "") + " " +
        (el.getAttribute("aria-label") || "") + " " +
        (el.getAttribute("name") || "") + " " +
        (el.getAttribute("id") || "")
      );
      return meta.indexOf("busc") !== -1 || meta.indexOf("filtr") !== -1;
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
        if (String((el.getAttribute && el.getAttribute("contenteditable")) || "").toLowerCase() !== "true") {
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
      return String(row.innerText || row.textContent || "");
    }
    function matchStudentInText(textNorm, textRaw, al) {
      var nie = String(al.nie || "").trim();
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
      var thead = table.querySelector("thead");
      if (thead) {
        headerRows = thead.querySelectorAll("tr");
      } else {
        var firstTr = table.querySelector("tr");
        if (firstTr && firstTr.querySelector("th")) headerRows = [firstTr];
      }
      if (headerRows.length === 0) {
        var roleCols = table.querySelectorAll('[role="columnheader"]');
        var rc = [];
        for (var r = 0; r < roleCols.length; r++) {
          var rawR = cleanRawLabel(roleCols[r].innerText || roleCols[r].textContent || "");
          rc.push({ raw: rawR, norm: norm(rawR) });
        }
        return rc;
      }
      var gridRaw = [];
      var gridNorm = [];
      for (var rIdx = 0; rIdx < headerRows.length; rIdx++) {
        gridRaw[rIdx] = gridRaw[rIdx] || [];
        gridNorm[rIdx] = gridNorm[rIdx] || [];
        var cells = headerRows[rIdx].querySelectorAll("th, td");
        var col = 0;
        for (var c = 0; c < cells.length; c++) {
          while (gridNorm[rIdx][col] !== undefined) col++;
          var cell = cells[c];
          var rawTxt = cleanRawLabel(cell.innerText || cell.textContent || cell.getAttribute("title") || cell.getAttribute("aria-label") || "");
          var normTxt = norm(rawTxt);
          var rs = parseInt(cell.getAttribute("rowspan") || "1", 10) || 1;
          var cs = parseInt(cell.getAttribute("colspan") || "1", 10) || 1;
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
          raw: partsRaw.join(" · ").trim(),
          norm: partsNorm.join(" ").trim()
        });
      }
      return combined;
    }
    function headerMatchesCriterion(headerNorm, critCode) {
      var cn = norm(critCode);
      if (!cn) return false;
      if (headerNorm.indexOf(cn) !== -1) return true;
      var compactH = headerNorm.replace(/\s+/g, "");
      var compactC = cn.replace(/\s+/g, "");
      if (compactH.indexOf(compactC) !== -1) return true;
      var parts = cn.split(" ").filter(function (p) { return p.length > 0; });
      if (parts.length >= 2) {
        var tail = parts.slice(-2).join("");
        if (compactH.indexOf(tail) !== -1) return true;
      }
      return false;
    }
    function headerMatchesActivity(headerNorm, actividadNombre) {
      if (!headerNorm || !actividadNombre) return false;
      var actNorm = norm(actividadNombre);
      if (!actNorm) return false;
      if (headerNorm.indexOf(actNorm) !== -1 || actNorm.indexOf(headerNorm) !== -1) return true;
      var toks = actNorm.split(" ").filter(function (t) { return t.length >= 2 || /^\d+$/.test(t); });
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
          if (row.querySelector("tr")) continue;
          if (row.closest("thead")) continue;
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
      var ri = rEl.getAttribute("data-ri") || rEl.getAttribute("data-p-index") || rEl.getAttribute("aria-rowindex");
      var container = rEl.closest('.p-datatable, .ui-datatable, [role="grid"], .mat-mdc-table, .table-responsive') || (nameRowObj.table && nameRowObj.table.parentElement);
      if (container) {
        var siblings = allRows.filter(function (o) {
          return o.row !== rEl && container.contains(o.row);
        });
        if (ri) {
          for (var i = 0; i < siblings.length; i++) {
            var sri = siblings[i].row.getAttribute("data-ri") || siblings[i].row.getAttribute("data-p-index") || siblings[i].row.getAttribute("aria-rowindex");
            if (sri === ri && siblings[i].cells.length > 0) return siblings[i];
          }
        }
        var sameTable = nameRowObj.table ? allRows.filter(function (o) { return o.table === nameRowObj.table; }) : [];
        var idxInTable = sameTable.indexOf(nameRowObj);
        var otherTables = [];
        for (var j = 0; j < siblings.length; j++) {
          if (siblings[j].table && siblings[j].table !== nameRowObj.table && otherTables.indexOf(siblings[j].table) === -1) {
            otherTables.push(siblings[j].table);
          }
        }
        for (var t = 0; t < otherTables.length; t++) {
          var rowsInOther = allRows.filter(function (o) { return o.table === otherTables[t]; });
          if (idxInTable >= 0 && idxInTable < rowsInOther.length) {
            return rowsInOther[idxInTable];
          }
        }
      }
      return null;
    }
    function isNonGradeHeader(hFull) {
      return (
        hFull.indexOf("observ") !== -1 ||
        hFull.indexOf("coment") !== -1 ||
        hFull.indexOf("anotac") !== -1 ||
        hFull.indexOf("alumno") !== -1 ||
        hFull.indexOf("apellid") !== -1 ||
        hFull.indexOf("nombre") !== -1 ||
        hFull.indexOf("nie") !== -1 ||
        hFull.indexOf("foto") !== -1 ||
        hFull.indexOf("avatar") !== -1 ||
        hFull.indexOf("unidad") !== -1 ||
        hFull.indexOf("grupo") !== -1 ||
        hFull.indexOf("seguim") !== -1 ||
        hFull.indexOf("asisten") !== -1 ||
        hFull.indexOf("faltas") !== -1 ||
        hFull.indexOf("retras") !== -1 ||
        hFull.indexOf("justif") !== -1 ||
        hFull.indexOf("accion") !== -1
      );
    }
    function isExplicitNavigationCell(cell) {
      if (!cell) return false;
      if (cell.querySelector(".p-cell-editor, .ui-cell-editor, .p-editable-column, [contenteditable], input, select, textarea")) {
        return false;
      }
      var link = cell.querySelector('a, [href], [role="link"]');
      if (link) return true;
      var oc = String(cell.getAttribute("onclick") || "");
      if (/jsfcljs|PrimeFaces\.ab|Adf|location|submit|naveg|detalle|irA/i.test(oc)) return true;
      var innerWithOc = cell.querySelector("[onclick]");
      if (innerWithOc) {
        var ioc = String(innerWithOc.getAttribute("onclick") || "");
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
      if (cell.querySelector("img") && !nCell && !cell.querySelector(".p-cell-editor, .ui-cell-editor")) return true;
      var btns = cell.querySelectorAll("button, a");
      if (btns.length > 0 && !nCell && !cell.querySelector(".p-cell-editor, .ui-cell-editor")) {
        var lbl = norm((btns[0].getAttribute("aria-label") || "") + " " + (btns[0].getAttribute("title") || ""));
        if (lbl.indexOf("elimin") !== -1 || lbl.indexOf("borr") !== -1 || lbl.indexOf("detalle") !== -1) return true;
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
        var cs = parseInt(cell.getAttribute("colspan") || "1", 10) || 1;
        var hEntry = colCursor < headerInfo.length ? headerInfo[colCursor] : { raw: "", norm: "" };
        var raw = getRowText(cell);
        var ctrls = getEditableControls(cell);
        var extraRaw = cleanRawLabel(
          (cell.getAttribute("aria-label") || "") + " " +
          (cell.getAttribute("title") || "") + " " +
          (cell.getAttribute("data-title") || "") + " " +
          (cell.getAttribute("data-label") || "") + " " +
          (cell.getAttribute("data-field") || "")
        );
        var extraNorm = norm(extraRaw);
        var hFull = (hEntry.norm + " " + extraNorm).trim();
        var hRawFull = (hEntry.raw || extraRaw || ("Columna " + (list.length + 1))).trim();
        if (!isVisible(cell)) {
          colCursor += cs;
          continue;
        }
        if (ctrls.length > 0) {
          for (var k = 0; k < ctrls.length; k++) {
            var cEl = ctrls[k];
            var ctrlMeta = norm(
              (cEl.getAttribute("aria-label") || "") + " " +
              (cEl.getAttribute("placeholder") || "") + " " +
              (cEl.getAttribute("name") || "") + " " +
              (cEl.getAttribute("id") || "")
            );
            var hItem = (hFull + " " + ctrlMeta).trim();
            if (hItem.indexOf("observ") !== -1 || hItem.indexOf("coment") !== -1 || hItem.indexOf("busc") !== -1 || hItem.indexOf("seguim") !== -1) continue;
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
            hFull.indexOf("nota") !== -1 ||
            hFull.indexOf("calif") !== -1 ||
            hFull.indexOf("valor") !== -1 ||
            hFull.indexOf("punt") !== -1 ||
            hFull.indexOf("criter") !== -1 ||
            hFull.indexOf("situacion") !== -1 ||
            hFull.indexOf("actividad") !== -1 ||
            /\d/.test(hFull)
          );
          var hasEditorClass = Boolean(
            cell.querySelector(".p-cell-editor, .ui-cell-editor, .p-editable-column, [contenteditable], input, select") ||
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
    function buildDetectedColumnsList(sampleGradeCells, cfgObj) {
      var cols = [];
      for (var i = 0; i < sampleGradeCells.length; i++) {
        var gc = sampleGradeCells[i];
        var suggested = false;
        if (cfgObj.criterioSeleccionado && cfgObj.criterioSeleccionado !== "__ALL__") {
          suggested = headerMatchesCriterion(gc.headerNorm, cfgObj.criterioSeleccionado);
        }
        if (!suggested && cfgObj.actividadNombre) {
          suggested = headerMatchesActivity(gc.headerNorm, cfgObj.actividadNombre);
        }
        cols.push({
          indice: i + 1,
          titulo: cleanRawLabel(gc.headerRaw || ("Columna " + (i + 1))),
          headerNorm: gc.headerNorm || "",
          tipo: gc.control ? "EDITABLE_ABIERTA" : (gc.navLike ? "NAVEGACION" : "EDITOR_CLIC"),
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
      parts.push(ctrl.getAttribute("aria-label") || "");
      parts.push(ctrl.getAttribute("placeholder") || "");
      parts.push(ctrl.getAttribute("title") || "");
      parts.push(ctrl.getAttribute("name") || "");
      var box = ctrl.closest('tr, .form-group, .mat-mdc-form-field, .p-field, .ui-g, li, [role="row"], td');
      if (box) parts.push(getRowText(box));
      return norm(parts.join(" "));
    }
    function scanSenecaScreen(cfgObj) {
      var collected = collectRoots();
      var allRows = collectAllRows(collected.roots);
      var alumnos = Array.isArray(cfgObj.alumnos) ? cfgObj.alumnos : [];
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
      var columnas = buildDetectedColumnsList(bestSampleCells, cfgObj);
      var singleStudent = matchedStudents <= 1 ? findSingleStudentOnPage(collected.roots, alumnos) : null;
      var pageEditControls = 0;
      for (var rIdx = 0; rIdx < collected.roots.length; rIdx++) {
        var ctrls = getEditableControls(collected.roots[rIdx]);
        for (var ci = 0; ci < ctrls.length; ci++) {
          if (!isSearchOrFilterControl(ctrls[ci])) pageEditControls++;
        }
      }
      var modo = "NO_DETECTADO";
      if (matchedStudents >= 2) {
        if (anyOpenControls === 0 && anyExplicitNav > 0 && anyExplicitNav >= anyClickable) {
          modo = "NAVEGACION_POR_ALUMNO";
        } else if (anyOpenControls > 0 || anyClickable > 0) {
          modo = "MULTI_ALUMNO";
        }
      } else if (singleStudent && pageEditControls > 0) {
        modo = "FICHA_ALUMNO";
      } else if (matchedStudents === 1 && (anyOpenControls > 0 || anyClickable > 0)) {
        if (anyOpenControls === 0 && anyExplicitNav > 0) {
          modo = pageEditControls > 0 ? "FICHA_ALUMNO" : "NAVEGACION_POR_ALUMNO";
        } else {
          modo = "MULTI_ALUMNO";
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
    function pickSingleTarget(gradeCells, cfgObj) {
      if (!gradeCells || gradeCells.length === 0) return { target: null, ambiguous: false };
      if (cfgObj.columnaIndice > 0) {
        if (cfgObj.columnaIndice <= gradeCells.length) {
          return { target: gradeCells[cfgObj.columnaIndice - 1], ambiguous: false };
        }
        return { target: null, ambiguous: false };
      }
      if (gradeCells.length === 1) {
        return { target: gradeCells[0], ambiguous: false };
      }
      for (var i = 0; i < gradeCells.length; i++) {
        if (headerMatchesCriterion(gradeCells[i].headerNorm, cfgObj.criterioSeleccionado)) {
          return { target: gradeCells[i], ambiguous: false };
        }
      }
      if (cfgObj.actividadNombre) {
        var actMatches = [];
        for (var j = 0; j < gradeCells.length; j++) {
          if (headerMatchesActivity(gradeCells[j].headerNorm, cfgObj.actividadNombre)) {
            actMatches.push(gradeCells[j]);
          }
        }
        if (actMatches.length === 1) {
          return { target: actMatches[0], ambiguous: false };
        }
      }
      var notaCandidates = gradeCells.filter(function (gc) {
        return gc.headerNorm.indexOf("nota") !== -1 || gc.headerNorm.indexOf("calif") !== -1;
      });
      if (notaCandidates.length === 1) {
        return { target: notaCandidates[0], ambiguous: false };
      }
      return { target: null, ambiguous: true };
    }
    function normalizeValueForInput(el, val) {
      var raw = String(val);
      if ((el.tagName || "").toLowerCase() === "input") {
        var tp = (el.getAttribute("type") || "text").toLowerCase();
        if (tp === "number") return raw.replace(",", ".");
      }
      return raw;
    }
    function applyControlValue(el, val, cellForStyle) {
      var doc = el.ownerDocument || document;
      var win = doc.defaultView || window;
      var tag = (el.tagName || "").toLowerCase();
      var finalVal = normalizeValueForInput(el, val);
      try { el.focus(); } catch (e) {}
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
      } else if (String((el.getAttribute && el.getAttribute("contenteditable")) || "").toLowerCase() === "true") {
        el.textContent = finalVal;
      } else {
        var proto = tag === "textarea" ? win.HTMLTextAreaElement.prototype : win.HTMLInputElement.prototype;
        var desc = Object.getOwnPropertyDescriptor(proto, "value");
        if (desc && desc.set) desc.set.call(el, finalVal);
        else el.value = finalVal;
      }
      try { el.dispatchEvent(new win.Event("input", { bubbles: true })); } catch (e) {}
      try { el.dispatchEvent(new win.Event("change", { bubbles: true })); } catch (e) {}
      try { el.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
      try { el.dispatchEvent(new win.KeyboardEvent("keyup", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
      try { el.dispatchEvent(new win.Event("blur", { bubbles: true })); } catch (e) {}
      var paintTarget = cellForStyle || el;
      try {
        el.style.backgroundColor = "#DCFCE7";
        el.style.outline = "2px solid #16A34A";
        el.style.color = "#14532D";
        if (paintTarget && paintTarget !== el) {
          paintTarget.style.backgroundColor = "#DCFCE7";
          paintTarget.style.outline = "2px solid #16A34A";
        }
      } catch (e) {}
      return true;
    }
    function dispatchClickSequence(target, useDblClick) {
      if (!target) return;
      var doc = target.ownerDocument || document;
      var win = doc.defaultView || window;
      try {
        if (typeof target.scrollIntoView === "function") {
          target.scrollIntoView({ block: "nearest", inline: "nearest" });
        }
      } catch (e) {}
      var evts = ["pointerdown", "mousedown", "pointerup", "mouseup", "click"];
      if (useDblClick) evts.push("dblclick");
      for (var i = 0; i < evts.length; i++) {
        try {
          var EvtCtor = evts[i].indexOf("pointer") === 0 && win.PointerEvent ? win.PointerEvent : win.MouseEvent;
          target.dispatchEvent(new EvtCtor(evts[i], { bubbles: true, cancelable: true, view: win }));
        } catch (e) {
          try { target.dispatchEvent(new win.Event(evts[i], { bubbles: true })); } catch (e2) {}
        }
      }
      try { if (typeof target.click === "function") target.click(); } catch (e) {}
      try { if (typeof target.focus === "function") target.focus(); } catch (e) {}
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
      var innerClickable = cell.querySelector(".p-cell-editor, .ui-cell-editor, input, select, button, a, span, div") || cell;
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
          var targetDot = String(val).replace(",", ".");
          var targetComma = String(val).replace(".", ",");
          var targetInt = String(Math.round(parseFloat(targetDot)));
          for (var li = 0; li < listItems.length; li++) {
            if (!isVisible(listItems[li])) continue;
            var txt = (listItems[li].innerText || listItems[li].textContent || "").trim();
            if (txt === val || txt === targetDot || txt === targetComma || txt === targetInt) {
              dispatchClickSequence(listItems[li], false);
              try {
                cell.style.backgroundColor = "#DCFCE7";
                cell.style.outline = "2px solid #16A34A";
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
        var prev = document.getElementById("cz-seneca-toast");
        if (prev) prev.remove();
        var box = document.createElement("div");
        box.id = "cz-seneca-toast";
        box.style.cssText =
          "position:fixed;bottom:18px;right:18px;z-index:999999;background:#0F172A;color:#F8FAFC;" +
          "padding:12px 16px;border-radius:10px;font-family:sans-serif;font-size:13px;" +
          "box-shadow:0 8px 24px rgba(0,0,0,0.3);max-width:360px;";
        box.innerText = msg;
        if (document.body) {
          document.body.appendChild(box);
          setTimeout(function () { if (box.parentNode) box.remove(); }, 7000);
        }
      } catch (e) {}
    }

    if (MODE === "SCAN_COLUMNS") {
      var s = scanSenecaScreen(CFG);
      return {
        modoPantalla: s.modoPantalla,
        columnas: s.columnas,
        alumnosEnTabla: s.alumnosEnTabla,
        alumnoDetectadoEnFicha: s.alumnoDetectadoEnFicha
      };
    }

    if (MODE === "OPEN_STUDENT") {
      var sOpen = scanSenecaScreen(CFG);
      var allRowsOpen = sOpen._allRows;
      var targetName = norm(CFG.targetStudentName || "");
      var alumnosOpen = Array.isArray(CFG.alumnos) ? CFG.alumnos : [];
      var chosenAl = null;
      for (var oi = 0; oi < alumnosOpen.length; oi++) {
        if (!targetName || norm(alumnosOpen[oi].nombreSeneca) === targetName || norm(alumnosOpen[oi].nombreCompleto) === targetName) {
          chosenAl = alumnosOpen[oi];
          break;
        }
      }
      if (!chosenAl) return { ok: false, mensajeError: "No se encontró al alumno seleccionado." };
      var rowObj = null;
      for (var ro = 0; ro < allRowsOpen.length; ro++) {
        if (matchStudentInText(allRowsOpen[ro].normText, allRowsOpen[ro].rawText, chosenAl)) {
          rowObj = allRowsOpen[ro];
          break;
        }
      }
      if (!rowObj) return { ok: false, mensajeError: "No aparece " + chosenAl.nombreSeneca + " en la tabla." };
      var gcOpen = getStudentGradeCells(rowObj, allRowsOpen, chosenAl);
      var pickedOpen = pickSingleTarget(gcOpen, CFG);
      if (!pickedOpen.target) {
        return { ok: false, mensajeError: "Elige la columna concreta antes de abrir la ficha." };
      }
      var cellOpen = pickedOpen.target.cell;
      var linkOrTarget = cellOpen.querySelector('a, [href], button, [role="link"], [onclick], span, div') || cellOpen;
      dispatchClickSequence(linkOrTarget, false);
      return { ok: true, openedStudent: chosenAl.nombreSeneca };
    }

    if (MODE === "DIAGNOSE") {
      var scanD = scanSenecaScreen(CFG);
      var collectedD = scanD._collected;
      var allRowsD = scanD._allRows;
      var tablesSet = [];
      var openInputsCount = 0;
      var clickableCellsCount = 0;
      var headersSample = [];
      for (var i = 0; i < allRowsD.length; i++) {
        if (allRowsD[i].table && tablesSet.indexOf(allRowsD[i].table) === -1) {
          tablesSet.push(allRowsD[i].table);
          var hInfo = buildTableHeaderInfo(allRowsD[i].table);
          for (var hi = 0; hi < hInfo.length; hi++) {
            if (hInfo[hi].norm && headersSample.indexOf(hInfo[hi].norm) === -1 && headersSample.length < 20) {
              headersSample.push(hInfo[hi].norm);
            }
          }
        }
      }
      var alumnosD = Array.isArray(CFG.alumnos) ? CFG.alumnos : [];
      var matchedStudents = 0;
      var unmatchedSample = [];
      for (var a = 0; a < alumnosD.length; a++) {
        var alD = alumnosD[a];
        var foundRow = null;
        for (var r = 0; r < allRowsD.length; r++) {
          if (matchStudentInText(allRowsD[r].normText, allRowsD[r].rawText, alD)) {
            foundRow = allRowsD[r];
            break;
          }
        }
        if (foundRow) {
          matchedStudents++;
          var gCells = getStudentGradeCells(foundRow, allRowsD, alD);
          for (var g = 0; g < gCells.length; g++) {
            if (gCells[g].control) openInputsCount++;
            else clickableCellsCount++;
          }
        } else if (unmatchedSample.length < 8) {
          unmatchedSample.push(alD.nombreSeneca);
        }
      }
      var hint;
      if (scanD.modoPantalla === "NAVEGACION_POR_ALUMNO") {
        hint = "Tabla resumen (" + matchedStudents + " alumnos, " + scanD.columnas.length + " columnas): al pulsar abre ficha individual.";
      } else if (scanD.modoPantalla === "FICHA_ALUMNO") {
        hint = "Ficha individual detectada para: " + (scanD.alumnoDetectadoEnFicha || "") + ".";
      } else if (matchedStudents > 0 && clickableCellsCount > 0 && openInputsCount === 0) {
        hint = "Detectados " + matchedStudents + " alumnos en modo click-para-editar (" + clickableCellsCount + " celdas clicables).";
      } else if (matchedStudents > 0 && openInputsCount > 0) {
        hint = "Detectados " + matchedStudents + " alumnos con " + openInputsCount + " casillas abiertas.";
      } else if (collectedD.blockedFrames > 0) {
        hint = "Hay " + collectedD.blockedFrames + " iframe(s) bloqueados por origen distinto.";
      } else {
        hint = "No se detectaron nombres del alumnado en las filas de este frame.";
      }
      var colsTxt = scanD.columnas.map(function (c) { return c.indice + ": " + c.titulo; }).join(" | ");
      var lines = [
        "URL: " + String((window.location && window.location.href) || ""),
        "Modo detectado: " + scanD.modoPantalla,
        "Roots accesibles: " + collectedD.roots.length + " (bloqueados: " + collectedD.blockedFrames + ")",
        "Tablas/Rejillas: " + tablesSet.length + " | Filas totales: " + allRowsD.length,
        "Alumnos encontrados: " + matchedStudents + "/" + alumnosD.length,
        "Casillas abiertas: " + openInputsCount + " | Celdas clicables: " + clickableCellsCount,
        "Columnas de nota (" + scanD.columnas.length + "): " + (colsTxt || "(ninguna)"),
        "Diagnóstico: " + hint
      ];
      if (unmatchedSample.length > 0) {
        lines.push("No encontrados (muestra): " + unmatchedSample.join(", "));
      }
      return {
        ok: scanD.modoPantalla !== "NO_DETECTADO",
        url: String((window.location && window.location.href) || ""),
        docsCount: collectedD.roots.length,
        blockedFrames: collectedD.blockedFrames,
        tablesCount: tablesSet.length,
        rowsMatchedStudents: matchedStudents,
        openInputsCount: openInputsCount,
        clickableCellsCount: clickableCellsCount,
        modoPantalla: scanD.modoPantalla,
        alumnoDetectadoEnFicha: scanD.alumnoDetectadoEnFicha,
        columnasDetectadas: scanD.columnas,
        headersSample: headersSample,
        unmatchedSample: unmatchedSample,
        summaryText: lines.join("\n")
      };
    }

    // MODE === "FILL"
    var scanFill = scanSenecaScreen(CFG);
    if (scanFill.modoPantalla === "FICHA_ALUMNO") {
      var alF = scanFill._singleStudentObj;
      var notasF = (alF && alF.notas) || {};
      var isAllF = CFG.criterioSeleccionado === "__ALL__";
      var valF = isAllF ? null : notasF[CFG.criterioSeleccionado];
      if (isAllF) {
        var cListF = Array.isArray(CFG.criteriosActividad) ? CFG.criteriosActividad : [];
        for (var cf = 0; cf < cListF.length; cf++) {
          if (notasF[cListF[cf]]) { valF = notasF[cListF[cf]]; break; }
        }
      }
      if (!valF) {
        return {
          ok: false, totalConNota: 0, rellenados: 0, sinNotaLocal: 1, noEncontrados: [],
          multiplesColumnas: false, maxColumnasDetectadas: 0, filasTablaDetectadas: 1, celdasActivadas: 0,
          modoPantalla: "FICHA_ALUMNO", alumnoDetectadoEnFicha: alF.nombreSeneca,
          columnasDetectadas: scanFill.columnas,
          mensajeError: alF.nombreSeneca + " no tiene nota local para este criterio."
        };
      }
      var rootsF = scanFill._collected.roots;
      var allCtrls = [];
      for (var rf = 0; rf < rootsF.length; rf++) {
        var cArr = getEditableControls(rootsF[rf]);
        for (var cfIdx = 0; cfIdx < cArr.length; cfIdx++) {
          var ctrlItem = cArr[cfIdx];
          if (isSearchOrFilterControl(ctrlItem)) continue;
          var ctx = getControlContextText(ctrlItem);
          if (ctx.indexOf("observ") !== -1 || ctx.indexOf("coment") !== -1 || ctx.indexOf("anotac") !== -1) continue;
          allCtrls.push({ control: ctrlItem, ctx: ctx });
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
          var notaCtrls = allCtrls.filter(function (item) {
            return item.ctx.indexOf("nota") !== -1 || item.ctx.indexOf("calif") !== -1;
          });
          if (notaCtrls.length === 1) targetCtrl = notaCtrls[0].control;
        }
      }
      var okF = Boolean(targetCtrl && applyControlValue(targetCtrl, valF, targetCtrl.closest("td, .form-group, .p-field")));
      if (okF) {
        showPageToast("Cuaderno de Zambrano: " + alF.nombreSeneca + " -> " + valF + ". Pulsa Guardar en Séneca.");
      }
      return {
        ok: okF,
        totalConNota: 1,
        rellenados: okF ? 1 : 0,
        sinNotaLocal: 0,
        noEncontrados: okF ? [] : [alF.nombreSeneca],
        multiplesColumnas: !okF && allCtrls.length > 1,
        maxColumnasDetectadas: allCtrls.length,
        filasTablaDetectadas: 1,
        celdasActivadas: 0,
        modoPantalla: "FICHA_ALUMNO",
        alumnoDetectadoEnFicha: alF.nombreSeneca,
        notaEnFicha: valF,
        columnasDetectadas: scanFill.columnas,
        mensajeError: okF ? null : ("Ficha de " + alF.nombreSeneca + " detectada, pero no se identificó la casilla exacta.")
      };
    }

    if (scanFill.modoPantalla === "NAVEGACION_POR_ALUMNO") {
      return {
        ok: false,
        totalConNota: (CFG.alumnos || []).length,
        rellenados: 0,
        sinNotaLocal: 0,
        noEncontrados: [],
        multiplesColumnas: false,
        maxColumnasDetectadas: scanFill.columnas.length,
        filasTablaDetectadas: scanFill.alumnosEnTabla,
        celdasActivadas: 0,
        modoPantalla: "NAVEGACION_POR_ALUMNO",
        columnasDetectadas: scanFill.columnas
      };
    }

    return new Promise(function (resolve) {
      var allRows = scanFill._allRows;
      var alumnos = Array.isArray(CFG.alumnos) ? CFG.alumnos : [];
      var criteriosAct = Array.isArray(CFG.criteriosActividad) ? CFG.criteriosActividad : [];
      var isAll = CFG.criterioSeleccionado === "__ALL__";
      var totalConNota = 0;
      var sinNotaLocal = 0;
      var noEncontrados = [];
      var maxCols = 0;
      var filasTablaDetectadas = 0;
      var tasks = [];
      var ambiguousCount = 0;

      for (var a = 0; a < alumnos.length; a++) {
        var al = alumnos[a];
        var notasMap = al.notas || {};
        var hasAny = false;
        if (isAll) {
          for (var ci = 0; ci < criteriosAct.length; ci++) {
            if (notasMap[criteriosAct[ci]]) { hasAny = true; break; }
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
          for (var ci2 = 0; ci2 < criteriosAct.length; ci2++) {
            var cod = criteriosAct[ci2];
            var valCrit = notasMap[cod];
            if (!valCrit) continue;
            var targetCell = null;
            for (var m = 0; m < gradeCells.length; m++) {
              if (headerMatchesCriterion(gradeCells[m].headerNorm, cod)) {
                targetCell = gradeCells[m];
                break;
              }
            }
            if (!targetCell && gradeCells.length === criteriosAct.length) {
              targetCell = gradeCells[ci2];
            }
            if (targetCell) ops.push({ cellInfo: targetCell, val: valCrit });
          }
          if (ops.length > 0) {
            tasks.push({ al: al, ops: ops });
          } else {
            noEncontrados.push(al.nombreSeneca + " (sin columna)");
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
      var rellenados = 0;
      var celdasActivadas = 0;
      var resolved = false;

      function finish(forcedMode) {
        if (resolved) return;
        resolved = true;
        if (rellenados > 0) {
          showPageToast(
            "Cuaderno de Zambrano: " + rellenados + "/" + totalConNota +
            " notas volcadas. Revisa y pulsa Guardar en Séneca."
          );
        }
        resolve({
          ok: rellenados > 0,
          totalConNota: totalConNota,
          rellenados: rellenados,
          sinNotaLocal: sinNotaLocal,
          noEncontrados: noEncontrados,
          multiplesColumnas: multiplesColumnas,
          maxColumnasDetectadas: maxCols,
          filasTablaDetectadas: filasTablaDetectadas,
          celdasActivadas: celdasActivadas,
          modoPantalla: forcedMode || (filasTablaDetectadas > 0 ? "MULTI_ALUMNO" : "NO_DETECTADO"),
          columnasDetectadas: scanFill.columnas
        });
      }

      if (tasks.length === 0) {
        finish();
        return;
      }

      var allSync = tasks.every(function (t) {
        return t.ops.every(function (op) { return Boolean(op.cellInfo.control); });
      });
      if (allSync) {
        for (var ti = 0; ti < tasks.length; ti++) {
          var filledStu = false;
          for (var oi = 0; oi < tasks[ti].ops.length; oi++) {
            if (applyControlValue(tasks[ti].ops[oi].cellInfo.control, tasks[ti].ops[oi].val, tasks[ti].ops[oi].cellInfo.cell)) {
              filledStu = true;
            }
          }
          if (filledStu) rellenados++;
          else noEncontrados.push(tasks[ti].al.nombreSeneca);
        }
        finish("MULTI_ALUMNO");
        return;
      }

      setTimeout(function () { finish(); }, 25000);
      var tIdx = 0;
      var consecutiveMisses = 0;
      function processNextTask() {
        if (resolved) return;
        if (tIdx >= tasks.length) {
          finish("MULTI_ALUMNO");
          return;
        }
        var task = tasks[tIdx++];
        var oIdx = 0;
        var filledForStudent = false;
        function processNextOp() {
          if (resolved) return;
          if (oIdx >= task.ops.length) {
            if (filledForStudent) {
              rellenados++;
              consecutiveMisses = 0;
            } else {
              noEncontrados.push(task.al.nombreSeneca);
              consecutiveMisses++;
              if (rellenados === 0 && consecutiveMisses >= 2) {
                finish("NAVEGACION_POR_ALUMNO");
                return;
              }
            }
            setTimeout(processNextTask, 20);
            return;
          }
          var op = task.ops[oIdx++];
          activateAndFillCell(op.cellInfo, op.val, function (ok, activated) {
            if (activated) celdasActivadas++;
            if (ok) filledForStudent = true;
            setTimeout(processNextOp, activated ? 25 : 0);
          });
        }
        processNextOp();
      }
      processNextTask();
    });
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
      celdasActivadas: 0,
      modoPantalla: "NO_DETECTADO",
      mensajeError: String(err && err.message ? err.message : err)
    };
  }
}

async function volcarEnPestanaActiva() {
  if (!currentPayload) return;
  clearResult();
  btnVolcar.disabled = true;
  btnDiagnostico.disabled = true;
  showResult("info", "Detectando pantalla y rellenando notas...");
  try {
    const tabs = await ext.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id) {
      showResult("err", "No se encontró ninguna pestaña activa.");
      return;
    }
    const cfgToSend = Object.assign({}, currentPayload, {
      columnaIndice: getSelectedColumnIndex()
    });
    const injected = await ext.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      func: ejecutarAccionEnFrame,
      args: [{ mode: "FILL", cfg: cfgToSend }]
    });

    const frameResults = (injected || []).map((r) => r && r.result).filter(Boolean);
    const withCols = frameResults.find((r) => Array.isArray(r.columnasDetectadas) && r.columnasDetectadas.length > 0);
    if (withCols) populateColumnSelect(withCols.columnasDetectadas);

    const fichaOk = frameResults.find((r) => r.modoPantalla === "FICHA_ALUMNO" && r.ok);
    if (fichaOk) {
      detectedMode = "FICHA_ALUMNO";
      updateNavGuide();
      showResult(
        "ok",
        `Ficha de ${fichaOk.alumnoDetectadoEnFicha || "alumno"} rellenada (${fichaOk.notaEnFicha || ""}). Pulsa Guardar en Séneca y vuelve para el siguiente.`
      );
      return;
    }

    const navMode = frameResults.find((r) => r.modoPantalla === "NAVEGACION_POR_ALUMNO");
    const conTabla = frameResults.filter((r) => r.filasTablaDetectadas > 0);
    if (conTabla.length === 0 && !navMode) {
      const errRes = frameResults.find((r) => r.mensajeError);
      if (errRes) {
        showResult("err", `Error en la página: ${errRes.mensajeError}`);
      } else {
        showResult("err", "No se detectó tabla editable ni ficha de alumno en esta pestaña. Pulsa '🩺 Diag.' para inspeccionarla.");
      }
      return;
    }

    if (navMode && !frameResults.some((r) => r.rellenados > 0)) {
      detectedMode = "NAVEGACION_POR_ALUMNO";
      updateNavGuide();
      showResult(
        "warn",
        "Esta tabla abre la ficha de cada alumno al pulsar. Elige arriba el nombre de la columna y pulsa 'Abrir ficha en Séneca', o entra en una ficha y pulsa Volcar."
      );
      return;
    }

    conTabla.sort((a, b) => (b.rellenados - a.rellenados) || (b.filasTablaDetectadas - a.filasTablaDetectadas));
    const best = conTabla[0];
    detectedMode = best.modoPantalla || "MULTI_ALUMNO";
    updateNavGuide();
    const clicadasTxt = best.celdasActivadas > 0 ? ` (${best.celdasActivadas} clicadas)` : "";

    if (best.multiplesColumnas) {
      showResult(
        "warn",
        `Detectadas ${best.maxColumnasDetectadas} columnas. Elige arriba el nombre exacto de la columna y vuelve a pulsar Volcar.`
      );
      return;
    }

    if (best.noEncontrados && best.noEncontrados.length > 0) {
      const muestra = best.noEncontrados.slice(0, 4).join(", ");
      const extra = best.noEncontrados.length > 4 ? ` (+${best.noEncontrados.length - 4})` : "";
      showResult(
        best.rellenados > 0 ? "warn" : "err",
        `Volcadas ${best.rellenados}/${best.totalConNota} notas${clicadasTxt}. Sin coincidencia: ${muestra}${extra}.`
      );
      return;
    }

    showResult(
      "ok",
      `¡Listo! ${best.rellenados}/${best.totalConNota} notas volcadas en verde${clicadasTxt}. Revisa y pulsa Guardar en Séneca.`
    );
  } catch (err) {
    showResult(
      "err",
      `No se pudo inyectar en esta pestaña (${err && err.message ? err.message : err}). Asegúrate de estar en una página web de Séneca.`
    );
  } finally {
    const alumnos = currentPayload && Array.isArray(currentPayload.alumnos) ? currentPayload.alumnos : [];
    btnDiagnostico.disabled = alumnos.length === 0;
    btnVolcar.disabled = !currentPayload || Number((currentMeta && currentMeta.conNota) || 0) === 0;
  }
}

async function abrirAlumnoActualEnPestana() {
  const conNota = getAlumnosConNota();
  if (!currentPayload || conNota.length === 0) return;
  if (guiaIdx >= conNota.length || guiaIdx < 0) guiaIdx = 0;
  const al = conNota[guiaIdx];
  try {
    const tabs = await ext.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id) return;
    const cfgOpen = Object.assign({}, currentPayload, {
      columnaIndice: getSelectedColumnIndex(),
      targetStudentName: al.nombreSeneca
    });
    const injected = await ext.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      func: ejecutarAccionEnFrame,
      args: [{ mode: "OPEN_STUDENT", cfg: cfgOpen }]
    });
    const results = (injected || []).map((r) => r && r.result).filter(Boolean);
    const opened = results.find((r) => r.ok);
    if (opened) {
      if (guiaIdx + 1 < conNota.length) guiaIdx++;
      updateNavGuide();
      showResult("info", `Abriendo ficha de ${al.nombreSeneca}. Cuando cargue, pulsa 'Volcar notas'.`);
      setTimeout(escanearColumnasPestana, 900);
    } else {
      const errMsg = (results.find((r) => r.mensajeError) || {}).mensajeError || "Elige arriba la columna concreta antes de abrir la ficha.";
      showResult("warn", errMsg);
    }
  } catch (err) {
    showResult("err", `No se pudo abrir la ficha (${err && err.message ? err.message : err}).`);
  }
}

async function diagnosticarPestanaActiva() {
  if (!currentPayload) return;
  btnDiagnostico.disabled = true;
  try {
    const tabs = await ext.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id) {
      showDiagnostic("No se encontró ninguna pestaña activa.");
      return;
    }
    const cfgDiag = Object.assign({}, currentPayload, {
      columnaIndice: getSelectedColumnIndex()
    });
    const injected = await ext.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      func: ejecutarAccionEnFrame,
      args: [{ mode: "DIAGNOSE", cfg: cfgDiag }]
    });
    const frameResults = (injected || []).map((r) => r && r.result).filter(Boolean);
    if (frameResults.length === 0) {
      showDiagnostic("No se recibió respuesta de los frames de esta pestaña.");
      return;
    }
    frameResults.sort((a, b) =>
      (b.rowsMatchedStudents - a.rowsMatchedStudents) ||
      ((b.openInputsCount + b.clickableCellsCount) - (a.openInputsCount + a.clickableCellsCount)) ||
      (b.tablesCount - a.tablesCount)
    );
    const best = frameResults[0];
    if (Array.isArray(best.columnasDetectadas) && best.columnasDetectadas.length > 0) {
      populateColumnSelect(best.columnasDetectadas);
    }
    if (best.modoPantalla) {
      detectedMode = best.modoPantalla;
      updateNavGuide();
    }
    const header = frameResults.length > 1
      ? `Frames analizados: ${frameResults.length} (mostrando el más relevante)\n`
      : "";
    showDiagnostic(header + (best.summaryText || JSON.stringify(best, null, 2)));
  } catch (err) {
    showDiagnostic(`Error ejecutando diagnóstico: ${err && err.message ? err.message : err}`);
  } finally {
    const alumnos = currentPayload && Array.isArray(currentPayload.alumnos) ? currentPayload.alumnos : [];
    btnDiagnostico.disabled = alumnos.length === 0;
  }
}

btnCopiarDiag.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(diagText.textContent || "");
    btnCopiarDiag.textContent = "Copiado";
    setTimeout(() => { btnCopiarDiag.textContent = "Copiar"; }, 1600);
  } catch (e) {}
});

btnDetectarCols.addEventListener("click", escanearColumnasPestana);
btnPrevAlumno.addEventListener("click", () => {
  const n = getAlumnosConNota().length;
  if (n > 0) {
    guiaIdx = (guiaIdx - 1 + n) % n;
    updateNavGuide();
  }
});
btnNextAlumno.addEventListener("click", () => {
  const n = getAlumnosConNota().length;
  if (n > 0) {
    guiaIdx = (guiaIdx + 1) % n;
    updateNavGuide();
  }
});
btnAbrirAlumno.addEventListener("click", abrirAlumnoActualEnPestana);
btnRefrescar.addEventListener("click", cargarPayload);
btnVolcar.addEventListener("click", volcarEnPestanaActiva);
btnDiagnostico.addEventListener("click", diagnosticarPestanaActiva);
document.addEventListener("DOMContentLoaded", cargarPayload);
