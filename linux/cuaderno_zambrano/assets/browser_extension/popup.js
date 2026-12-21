const BRIDGE_URL = "http://127.0.0.1:18492/payload.json";
const ext = typeof browser !== "undefined" ? browser : chrome;

let currentPayload = null;
let currentMeta = null;
let detectedColumns = [];
let detectedMode = "NO_DETECTADO";
let detectedStudentInFicha = null;
let hasNextInModal = false;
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
const fichaModalBar = document.getElementById("fichaModalBar");
const fichaModalText = document.getElementById("fichaModalText");
const btnSiguienteModal = document.getElementById("btnSiguienteModal");
const btnAutoVolcarModal = document.getElementById("btnAutoVolcarModal");
const btnVolcar = document.getElementById("btnVolcar");
const btnCancelarVolcado = document.getElementById("btnCancelarVolcado");
const btnDiagnostico = document.getElementById("btnDiagnostico");
const btnRefrescar = document.getElementById("btnRefrescar");
const resultBox = document.getElementById("resultBox");
let autoJobTimer = null;
let autoJobActive = false;
let autoJobTicks = 0;
let autoPollInFlight = false;
let autoJobFrameId = null;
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
  if (detectedMode === "FICHA_ALUMNO") {
    navGuide.className = "nav-guide";
    fichaModalText.innerHTML =
      `<strong>Ficha abierta:</strong> ${escapeHtml(detectedStudentInFicha || "Alumno actual")}`;
    btnSiguienteModal.disabled = !hasNextInModal || autoJobActive;
    btnSiguienteModal.title = hasNextInModal
      ? "Pulsa > en la ficha y rellena la nota del siguiente alumno"
      : "No hay botón siguiente (>) activo en esta ficha";
    if (btnAutoVolcarModal) btnAutoVolcarModal.disabled = autoJobActive || conNota.length === 0;
    fichaModalBar.className = "nav-guide visible";
    return;
  }

  fichaModalBar.className = "nav-guide";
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
    const modeRank = (m) => (m === "FICHA_ALUMNO" ? 3 : (m === "NAVEGACION_POR_ALUMNO" ? 2 : (m === "MULTI_ALUMNO" ? 1 : 0)));
    scans.sort((a, b) =>
      (modeRank(b.modoPantalla) - modeRank(a.modoPantalla)) ||
      ((b.columnas ? b.columnas.length : 0) - (a.columnas ? a.columnas.length : 0)) ||
      ((b.alumnosEnTabla || 0) - (a.alumnosEnTabla || 0))
    );
    const best = scans[0];
    detectedMode = best.modoPantalla || "NO_DETECTADO";
    detectedStudentInFicha = best.alumnoDetectadoEnFicha || null;
    hasNextInModal = Boolean(best.puedeAvanzarEnFicha);
    if (Array.isArray(best.columnas) && best.columnas.length > 0) {
      populateColumnSelect(best.columnas);
    }
    updateNavGuide();
  } catch (e) {}
}

async function cargarPayload() {
  stopAutoPoll();
  clearResult();
  clearDiagnostic();
  badgeEstado.className = "badge badge-err";
  badgeEstado.textContent = "Conectando…";
  btnVolcar.disabled = true;
  btnDiagnostico.disabled = true;
  colRow.className = "col-row";
  navGuide.className = "nav-guide";
  fichaModalBar.className = "nav-guide";
  detectedMode = "NO_DETECTADO";
  detectedStudentInFicha = null;
  hasNextInModal = false;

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
    colRow.className = "col-row visible";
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
 * Soporta mode = "FILL", "SCAN_COLUMNS", "OPEN_STUDENT", "NEXT_AND_FILL_MODAL" y "DIAGNOSE".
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
    function isVisibleFast(el) {
      if (!el || el.nodeType !== 1) return false;
      if (el.hidden) return false;
      var st = el.style;
      if (st && (st.display === "none" || st.visibility === "hidden")) return false;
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
        if (cs && (cs.display === "none" || cs.visibility === "hidden")) return false;
      } catch (e) {}
      return true;
    }
    function getVisibleActiveText(rootEl) {
      if (!rootEl) return "";
      var parts = [];
      function walk(node) {
        if (!node) return;
        if (node.nodeType === 3) {
          if (node.nodeValue) parts.push(node.nodeValue);
          return;
        }
        if (node.nodeType !== 1) return;
        var tag = (node.tagName || "").toLowerCase();
        if (tag === "script" || tag === "style" || tag === "datalist" || tag === "template") return;
        if (!isVisibleFast(node)) return;
        if (tag === "select") {
          var idx = node.selectedIndex;
          if (idx >= 0 && node.options && node.options[idx]) {
            parts.push(node.options[idx].text || node.options[idx].label || "");
          }
          return;
        }
        if (tag === "input" || tag === "textarea") {
          var tp = (node.getAttribute("type") || "text").toLowerCase();
          if (["hidden", "checkbox", "radio", "button", "submit", "reset", "image", "file", "password"].indexOf(tp) === -1) {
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
      return cleanRawLabel(parts.join(" "));
    }
    function collectRoots(includeShadows) {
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
          if (includeShadows) {
            walkElementShadows(win.document);
          }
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
    function prepareStudentsCache(alumnos) {
      if (!Array.isArray(alumnos)) return [];
      for (var i = 0; i < alumnos.length; i++) {
        var al = alumnos[i];
        if (!al || al._czNormReady) continue;
        al._nieTrim = String(al.nie || "").trim();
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
        al._nieTrim = String(al.nie || "").trim();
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
      var rawTxt = "";
      if (modalEl.querySelector) {
        var s2Cont = modalEl.querySelector('#select2-selecbuscadoralumnado-container, [id*="selecbuscadoralumnado-container"]');
        if (s2Cont && isVisibleFast(s2Cont)) {
          rawTxt = cleanRawLabel(s2Cont.textContent || s2Cont.innerText || "");
        }
        if (!rawTxt) {
          var sel = modalEl.querySelector('#selecbuscadoralumnado, select[id*="alumn"]');
          if (sel && sel.options && sel.selectedIndex >= 0 && sel.options[sel.selectedIndex]) {
            rawTxt = cleanRawLabel(sel.options[sel.selectedIndex].text || sel.options[sel.selectedIndex].label || "");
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
      var tag = (el.tagName || "").toLowerCase();
      var meta = norm(
        (el.getAttribute("aria-label") || "") + " " +
        (el.getAttribute("placeholder") || "") + " " +
        (el.getAttribute("title") || "") + " " +
        (el.getAttribute("name") || "") + " " +
        (el.getAttribute("id") || "") + " " +
        (el.className || "")
      );
      if (
        meta.indexOf("alumn") !== -1 ||
        meta.indexOf("estudiant") !== -1 ||
        meta.indexOf("selecbuscadoralumnado") !== -1 ||
        meta.indexOf("select2") !== -1 ||
        String(el.getAttribute("aria-autocomplete") || "").toLowerCase() === "list"
      ) return true;
      var list = Array.isArray(alumnos) ? alumnos : [];
      if (tag === "select") {
        var opts = el.options || [];
        var optMatches = 0;
        for (var i = 0; i < opts.length; i++) {
          var oRaw = String(opts[i].text || opts[i].label || "").trim();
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
        var valRaw = String(el.value !== undefined ? el.value : (el.textContent || "")).trim();
        if (valRaw) {
          var valNorm = norm(valRaw);
          for (var b = 0; b < list.length; b++) {
            if (matchStudentInText(valNorm, valRaw, list[b])) return true;
          }
        }
        var combo = el.closest ? el.closest('[role="combobox"], .p-dropdown, .ui-selectonemenu') : null;
        if (combo) {
          var lbl = combo.querySelector(".p-dropdown-label, .ui-selectonemenu-label, .select2-selection__rendered");
          var lRaw = lbl ? getVisibleActiveText(lbl) : "";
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
          var s2Raw = cleanRawLabel(s2Cont.textContent || s2Cont.innerText || "");
          if (s2Raw) {
            var s2Norm = norm(s2Raw);
            for (var sa = 0; sa < alumnos.length; sa++) {
              if (matchStudentInText(s2Norm, s2Raw, alumnos[sa])) {
                return { student: alumnos[sa], selectorEl: s2Cont };
              }
            }
          }
        }
        var selects = scopeEl.querySelectorAll("select");
        for (var s = 0; s < selects.length; s++) {
          var sel = selects[s];
          var isSenecaStuSel = sel.id && String(sel.id).indexOf("selecbuscadoralumnado") !== -1;
          if ((!isVisible(sel) && !isSenecaStuSel) || !isStudentSelectorControl(sel, alumnos)) continue;
          var idx = sel.selectedIndex;
          var opt = (idx >= 0 && sel.options && sel.options[idx]) ? sel.options[idx] : null;
          var optRaw = opt ? cleanRawLabel(opt.text || opt.label || "") : "";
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
          var cRaw = cleanRawLabel(ce.value !== undefined && String(ce.tagName || "").toLowerCase() === "input" ? ce.value : getVisibleActiveText(ce));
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
      if (String(btn.getAttribute("aria-disabled") || "").toLowerCase() === "true") return true;
      var cls = String(btn.className || "");
      if (/\b(disabled|p-disabled|ui-state-disabled|is-disabled)\b/i.test(cls)) return true;
      return false;
    }
    function collectButtonIconMeta(btn) {
      var chunks = [String(btn.className || "")];
      try {
        var icons = btn.querySelectorAll("i, span, svg, img");
        for (var i = 0; i < icons.length; i++) {
          if (icons[i].className && typeof icons[i].className === "string") chunks.push(icons[i].className);
          else if (icons[i].getAttribute && icons[i].getAttribute("class")) chunks.push(icons[i].getAttribute("class"));
          if (icons[i].getAttribute) {
            chunks.push(icons[i].getAttribute("alt") || "");
            chunks.push(icons[i].getAttribute("aria-label") || "");
            chunks.push(icons[i].getAttribute("data-icon") || "");
          }
        }
      } catch (e) {}
      return chunks.join(" ");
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
        var txt = cleanRawLabel(btn.innerText || btn.textContent || btn.value || "");
        var meta = norm(
          (btn.getAttribute("aria-label") || "") + " " +
          (btn.getAttribute("title") || "") + " " +
          (btn.getAttribute("data-original-title") || "") + " " +
          (btn.getAttribute("data-bs-original-title") || "") + " " +
          (btn.getAttribute("id") || "") + " " +
          (btn.getAttribute("name") || "")
        );
        if (/cerrar|close|borr|limpi|eraser|rubric|guard|save|acept|cancel|anterior|prev|atras|back|ultima|last/.test(meta)) continue;
        var iconMeta = collectButtonIconMeta(btn);
        var isNextTxt = (txt === ">" || txt === "\u203a" || txt === "\u25b6" || txt === "\u2192");
        var isNextMeta = (meta.indexOf("siguiente") !== -1 || meta.indexOf("next") !== -1 || meta.indexOf("adelante") !== -1);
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
        if (row.querySelector("tr") || (row.closest && row.closest("thead"))) continue;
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
          var win = root.defaultView || window;
          for (var b = 0; b < bodyEl.children.length; b++) {
            var ch = bodyEl.children[b];
            if (seen.indexOf(ch) !== -1 || !isVisible(ch)) continue;
            try {
              var cs = win.getComputedStyle ? win.getComputedStyle(ch) : null;
              var pos = cs ? cs.position : (ch.style && ch.style.position);
              var z = parseInt((cs && cs.zIndex) || (ch.style && ch.style.zIndex) || "0", 10) || 0;
              if ((pos === "fixed" || pos === "absolute") && z >= 50) {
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
    function escapeRegExp(s) {
      return String(s).replace(/[.*+?^${}()|[\]\\]/g, function (m) { return "\\" + m; });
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
        found.push({ area: "", ciclo: ml[1], ce: ml[2], crit: ml[3] });
      }
      return found;
    }
    function headerMatchesCriterion(headerNorm, critCode) {
      var cn = norm(critCode);
      if (!cn || !headerNorm) return false;
      var reFull = new RegExp("(?:^|\\s)" + escapeRegExp(cn) + "(?:\\s|$)");
      if (reFull.test(headerNorm)) return true;
      var compactC = cn.replace(/\s+/g, "");
      if (compactC.length >= 3) {
        var reCompactTok = new RegExp("(?:^|\\s)" + escapeRegExp(compactC) + "(?:\\s|$)");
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
        var reCeCrit = new RegExp("(?:^|\\s)(?:[a-z]{2,5}\\s+)?" + mCeCrit[1] + "\\s+" + mCeCrit[2] + "(?:\\s|$)");
        if (reCeCrit.test(headerNorm)) return true;
        var pairCompact = mCeCrit[1] + mCeCrit[2];
        if (pairCompact.length >= 3) {
          var rePairCompact = new RegExp("(?:^|\\s)" + escapeRegExp(pairCompact) + "(?:\\s|$)");
          if (rePairCompact.test(headerNorm)) return true;
        }
      }
      var strippedH = headerNorm.replace(/(^|\s)[a-z]{1,4}\s+(?=\d)/g, "$1").trim();
      var strippedC = cn.replace(/(^|\s)[a-z]{1,4}\s+(?=\d)/g, "$1").trim();
      if (strippedC.replace(/\s+/g, "").length >= 3) {
        var reSC = new RegExp("(?:^|\\s)" + escapeRegExp(strippedC) + "(?:\\s|$)");
        if (reSC.test(headerNorm) || reSC.test(strippedH)) return true;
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
      if (/jsfcljs|PrimeFaces\.ab|Adf|location|submit|naveg|detalle|irA|modal|dialog|evalua|calific|nota/i.test(oc)) return true;
      var innerWithOc = cell.querySelector("[onclick]");
      if (innerWithOc) {
        var ioc = String(innerWithOc.getAttribute("onclick") || "");
        if (/jsfcljs|PrimeFaces\.ab|Adf|location|submit|naveg|detalle|irA|modal|dialog|evalua|calific|nota/i.test(ioc)) return true;
      }
      var actionEls = cell.querySelectorAll('button, [role="button"], .btn, .p-button, .ui-button');
      for (var i = 0; i < actionEls.length; i++) {
        var btn = actionEls[i];
        if (!isVisible(btn)) continue;
        var bTxt = cleanRawLabel(btn.innerText || btn.textContent || "");
        var bMeta = norm((btn.getAttribute("aria-label") || "") + " " + (btn.getAttribute("title") || ""));
        var bCls = String(btn.className || "");
        if (/elimin|borr/.test(bMeta)) continue;
        if (
          bTxt === "+" ||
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
      var cellTxt = cleanRawLabel(cell.innerText || cell.textContent || "");
      if (cellTxt === "+") return true;
      return false;
    }
    function isIgnorableActionOrOrdinalCell(cell, cellRaw, al) {
      var nCell = norm(cellRaw);
      if (al && matchStudentInText(nCell, cellRaw, al)) return true;
      var ctrls = getEditableControls(cell);
      if (ctrls.length > 0) return false;
      if (/^\d{1,3}\.?$/.test(cellRaw.trim()) && parseInt(cellRaw.trim(), 10) > 10) return true;
      if (cell.querySelector("img") && !nCell && !cell.querySelector(".p-cell-editor, .ui-cell-editor") && !isExplicitNavigationCell(cell)) return true;
      var btns = cell.querySelectorAll("button, a");
      if (btns.length > 0 && !nCell && !cell.querySelector(".p-cell-editor, .ui-cell-editor")) {
        var lbl = norm((btns[0].getAttribute("aria-label") || "") + " " + (btns[0].getAttribute("title") || ""));
        if (lbl.indexOf("elimin") !== -1 || lbl.indexOf("borr") !== -1) return true;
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
        } else if (cfgObj.criterioSeleccionado === "__ALL__" && Array.isArray(cfgObj.criteriosActividad)) {
          for (var ci = 0; ci < cfgObj.criteriosActividad.length; ci++) {
            if (headerMatchesCriterion(gc.headerNorm, cfgObj.criteriosActividad[ci])) {
              suggested = true;
              break;
            }
          }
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
      if (!alumnos || alumnos.length === 0) return { student: null, selectorEl: null };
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
      if (ctrl.id && String(ctrl.id).indexOf("X_CRIEVACOMBAS_") === 0) {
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
          parts.push(pairedModalLabel.textContent || getVisibleActiveText(pairedModalLabel) || "");
        }
      }
      if (ctrl.id) {
        try {
          var lbl = doc.querySelector('label[for="' + String(ctrl.id).replace(/"/g, '\\"') + '"]');
          if (lbl) parts.push(lbl.textContent || getVisibleActiveText(lbl));
        } catch (e) {}
      }
      parts.push(ctrl.getAttribute("aria-label") || "");
      parts.push(ctrl.getAttribute("placeholder") || "");
      parts.push(ctrl.getAttribute("title") || "");
      parts.push(ctrl.getAttribute("name") || "");
      if (!pairedModalLabel) {
        var bestBox = null;
        var cur = ctrl.parentElement;
        for (var depth = 0; depth < 5 && cur; depth++) {
          if (cur.tagName === "BODY" || cur.tagName === "HTML") break;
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
      return norm(parts.join(" "));
    }
    function isCommentOrObservationControl(el) {
      if (!el) return false;
      var idStr = String(el.id || "");
      if (idStr.indexOf("X_CRIEVACOMBAS_") === 0) return false;
      var tag = (el.tagName || "").toLowerCase();
      if (tag === "textarea") return true;
      var ownMeta = norm(
        (el.getAttribute("aria-label") || "") + " " +
        (el.getAttribute("placeholder") || "") + " " +
        (el.getAttribute("title") || "") + " " +
        (el.getAttribute("name") || "") + " " +
        idStr
      );
      if (ownMeta.indexOf("observ") !== -1 || ownMeta.indexOf("coment") !== -1 || ownMeta.indexOf("anotac") !== -1) {
        return true;
      }
      if (idStr) {
        var doc = el.ownerDocument || document;
        try {
          var lbl = doc.querySelector('label[for="' + idStr.replace(/"/g, '\\"') + '"]');
          if (lbl) {
            var lNorm = norm(lbl.textContent || getVisibleActiveText(lbl) || "");
            if (lNorm && lNorm.length <= 35 && parseSenecaAreaCodes(lNorm).length === 0) {
              if (lNorm.indexOf("observ") !== -1 || lNorm.indexOf("coment") !== -1 || lNorm.indexOf("anotac") !== -1) {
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
      var senecaCri = rawCandidates.filter(function (item) {
        return item.control.id && String(item.control.id).indexOf("X_CRIEVACOMBAS_") === 0;
      });
      var finalList = senecaCri.length > 0 ? senecaCri : rawCandidates;
      var result = [];
      for (var j = 0; j < finalList.length; j++) {
        var ctrl = finalList[j].control;
        var ctx = getControlContextText(ctrl, finalList[j].scope, selectorEl, alumnos);
        var idLabel = ctrl.id ? ("#" + ctrl.id) : (ctrl.getAttribute("name") || (ctrl.tagName || "input").toLowerCase());
        result.push({
          control: ctrl,
          ctx: ctx,
          debugLabel: idLabel + (ctx ? (": " + ctx.slice(0, 40)) : "")
        });
      }
      return result;
    }
    function describeModalControls(ctrlItems) {
      if (!ctrlItems || ctrlItems.length === 0) return "(ninguna)";
      return ctrlItems.map(function (it, idx) {
        return (idx + 1) + ") " + it.debugLabel;
      }).join(" | ");
    }
    function scanSenecaScreen(cfgObj, includeShadows) {
      var collected = collectRoots(Boolean(includeShadows));
      var alumnos = prepareStudentsCache(Array.isArray(cfgObj.alumnos) ? cfgObj.alumnos : []);
      var activeModal = findActiveStudentModal(collected.roots, alumnos);
      if (activeModal) {
        return {
          modoPantalla: "FICHA_ALUMNO",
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
      var columnas = buildDetectedColumnsList(bestSampleCells, cfgObj);
      var singleInfo = matchedStudents <= 1 ? findSingleStudentOnPage(collected.roots, alumnos) : null;
      var singleStudent = singleInfo && singleInfo.student ? singleInfo.student : null;
      var selectorEl = singleInfo ? singleInfo.selectorEl : null;
      var pageEditControls = 0;
      for (var rIdx = 0; rIdx < collected.roots.length; rIdx++) {
        pageEditControls += countGradeControlsInScope(collected.roots[rIdx], alumnos);
      }
      var pageNextBtn = singleStudent ? findModalNextButton(collected.roots[0], selectorEl) : null;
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
        puedeAvanzarEnFicha: Boolean(modo === "FICHA_ALUMNO" && pageNextBtn),
        _collected: collected,
        _allRows: allRows,
        _singleStudentObj: singleStudent,
        _activeModalEl: null,
        _selectorEl: selectorEl,
        _nextBtn: pageNextBtn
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
    function applyControlValue(el, val, cellForStyle, skipEnter) {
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
        var desc = proto ? Object.getOwnPropertyDescriptor(proto, "value") : null;
        if (desc && desc.set) desc.set.call(el, finalVal);
        else el.value = finalVal;
      }
      try { el.dispatchEvent(new win.Event("input", { bubbles: true })); } catch (e) {}
      try { el.dispatchEvent(new win.Event("change", { bubbles: true })); } catch (e) {}
      if (!skipEnter) {
        try { el.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
        try { el.dispatchEvent(new win.KeyboardEvent("keyup", { key: "Enter", code: "Enter", keyCode: 13, which: 13, bubbles: true })); } catch (e) {}
      }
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
      var evts = ["pointerdown", "mousedown", "pointerup", "mouseup"];
      var hasNativeClick = (typeof target.click === "function");
      if (!hasNativeClick) evts.push("click");
      for (var i = 0; i < evts.length; i++) {
        try {
          var EvtCtor = evts[i].indexOf("pointer") === 0 && win.PointerEvent ? win.PointerEvent : win.MouseEvent;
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
          target.dispatchEvent(new DblCtor("dblclick", { bubbles: true, cancelable: true, view: win }));
        } catch (e) {}
      }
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
    function showPageToast(msg, isWarning) {
      try {
        var prev = document.getElementById("cz-seneca-toast");
        if (prev) prev.remove();
        var box = document.createElement("div");
        box.id = "cz-seneca-toast";
        var styleBg = isWarning
          ? "background:#92400E;color:#FEF3C7;border:2px solid #F59E0B;"
          : "background:#0F172A;color:#F8FAFC;";
        var duration = isWarning ? 12000 : 7000;
        box.style.cssText =
          "position:fixed;bottom:18px;right:18px;z-index:999999;" + styleBg +
          "padding:12px 16px;border-radius:10px;font-family:sans-serif;font-size:13px;" +
          "font-weight:" + (isWarning ? "700" : "500") + ";" +
          "box-shadow:0 8px 24px rgba(0,0,0,0.35);max-width:400px;line-height:1.4;";
        box.innerText = msg;
        if (document.body) {
          document.body.appendChild(box);
          setTimeout(function () { if (box.parentNode) box.remove(); }, duration);
        }
      } catch (e) {}
    }
    function fillSingleStudentScreen(scanObj, cfgObj) {
      var alF = scanObj._singleStudentObj;
      var alumnosF = Array.isArray(cfgObj.alumnos) ? cfgObj.alumnos : [];
      var notasF = (alF && alF.notas) || {};
      var isAllF = cfgObj.criterioSeleccionado === "__ALL__";
      var scopesF = scanObj._activeModalEl ? [scanObj._activeModalEl] : scanObj._collected.roots;
      var puedeAvanzar = Boolean(scanObj.puedeAvanzarEnFicha || scanObj._nextBtn);

      var allCtrls = collectModalGradeControls(scopesF, scanObj._activeModalEl, scanObj._selectorEl, alumnosF);
      var debugBoxes = describeModalControls(allCtrls);

      if (isAllF) {
        var criteriosActF = Array.isArray(cfgObj.criteriosActividad) ? cfgObj.criteriosActividad : [];
        var filledVals = [];
        var totalConNotaAll = 0;
        var usedCtrls = [];
        var pendingUnmatched = [];
        for (var ci = 0; ci < criteriosActF.length; ci++) {
          var cod = criteriosActF[ci];
          var v = notasF[cod];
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
            if (applyControlValue(matchedCtrl, v, matchedCtrl.closest ? matchedCtrl.closest("td, .form-group, .p-field, .criterio-row") : null, true)) {
              usedCtrls.push(matchedCtrl);
              filledVals.push(v);
            }
          } else {
            pendingUnmatched.push({ cod: cod, val: v, idxAct: ci });
          }
        }
        if (pendingUnmatched.length > 0) {
          var remainingCtrls = allCtrls.filter(function (item) {
            return usedCtrls.indexOf(item.control) === -1;
          });
          if (remainingCtrls.length === 1 && pendingUnmatched.length === 1 && allCtrls.length === 1) {
            var onlyCtrl = remainingCtrls[0].control;
            if (applyControlValue(onlyCtrl, pendingUnmatched[0].val, onlyCtrl.closest ? onlyCtrl.closest("td, .form-group, .p-field, .criterio-row") : null, true)) {
              usedCtrls.push(onlyCtrl);
              filledVals.push(pendingUnmatched[0].val);
            }
          } else if (allCtrls.length === criteriosActF.length && pendingUnmatched.length > 0) {
            for (var pm = 0; pm < pendingUnmatched.length; pm++) {
              var posCtrl = allCtrls[pendingUnmatched[pm].idxAct] ? allCtrls[pendingUnmatched[pm].idxAct].control : null;
              if (posCtrl && usedCtrls.indexOf(posCtrl) === -1 && applyControlValue(posCtrl, pendingUnmatched[pm].val, posCtrl.closest ? posCtrl.closest("td, .form-group, .p-field, .criterio-row") : null, true)) {
                usedCtrls.push(posCtrl);
                filledVals.push(pendingUnmatched[pm].val);
              }
            }
          } else if (remainingCtrls.length === pendingUnmatched.length) {
            for (var pm2 = 0; pm2 < pendingUnmatched.length; pm2++) {
              var ordCtrl = remainingCtrls[pm2].control;
              if (applyControlValue(ordCtrl, pendingUnmatched[pm2].val, ordCtrl.closest ? ordCtrl.closest("td, .form-group, .p-field, .criterio-row") : null, true)) {
                usedCtrls.push(ordCtrl);
                filledVals.push(pendingUnmatched[pm2].val);
              }
            }
          }
        }
        var okAll = filledVals.length > 0;
        if (okAll) {
          showPageToast("Cuaderno de Zambrano: " + alF.nombreSeneca + " -> " + filledVals.join(" · ") + ". Pulsa Guardar o cambia de alumno.");
        }
        return {
          ok: okAll,
          totalConNota: totalConNotaAll,
          rellenados: filledVals.length,
          sinNotaLocal: totalConNotaAll === 0 ? 1 : 0,
          noEncontrados: okAll ? [] : [alF.nombreSeneca],
          multiplesColumnas: !okAll && allCtrls.length > 1,
          maxColumnasDetectadas: allCtrls.length,
          filasTablaDetectadas: 1,
          celdasActivadas: 0,
          modoPantalla: "FICHA_ALUMNO",
          alumnoDetectadoEnFicha: alF.nombreSeneca,
          notaEnFicha: filledVals.join(" · ") || null,
          puedeAvanzarEnFicha: puedeAvanzar,
          columnasDetectadas: scanObj.columnas,
          mensajeError: totalConNotaAll === 0
            ? (alF.nombreSeneca + " no tiene notas locales para los criterios de esta actividad.")
            : (okAll ? null : ("Ficha de " + alF.nombreSeneca + " detectada, pero no se identificó la casilla de criterio (" + allCtrls.length + " detectada(s): " + debugBoxes + ")."))
        };
      }

      var valF = notasF[cfgObj.criterioSeleccionado];
      if (!valF) {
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
          modoPantalla: "FICHA_ALUMNO",
          alumnoDetectadoEnFicha: alF.nombreSeneca,
          puedeAvanzarEnFicha: puedeAvanzar,
          columnasDetectadas: scanObj.columnas,
          mensajeError: alF.nombreSeneca + " no tiene nota local para este criterio."
        };
      }

      var targetCtrl = null;
      if (allCtrls.length === 1) {
        targetCtrl = allCtrls[0].control;
      } else if (allCtrls.length > 1) {
        for (var k = 0; k < allCtrls.length; k++) {
          if (headerMatchesCriterion(allCtrls[k].ctx, cfgObj.criterioSeleccionado)) {
            targetCtrl = allCtrls[k].control;
            break;
          }
        }
        if (!targetCtrl && cfgObj.actividadNombre) {
          for (var k2 = 0; k2 < allCtrls.length; k2++) {
            if (headerMatchesActivity(allCtrls[k2].ctx, cfgObj.actividadNombre)) {
              targetCtrl = allCtrls[k2].control;
              break;
            }
          }
        }
        if (!targetCtrl) {
          var notaCtrls = allCtrls.filter(function (item) {
            return item.ctx.indexOf("nota") !== -1 || item.ctx.indexOf("calif") !== -1;
          });
          if (notaCtrls.length === 1) targetCtrl = notaCtrls[0].control;
        }
        if (!targetCtrl && cfgObj.columnaIndice > 0 && cfgObj.columnaIndice <= allCtrls.length) {
          targetCtrl = allCtrls[cfgObj.columnaIndice - 1].control;
        }
        if (!targetCtrl && Array.isArray(cfgObj.criteriosActividad) && allCtrls.length === cfgObj.criteriosActividad.length) {
          var critPos = cfgObj.criteriosActividad.indexOf(cfgObj.criterioSeleccionado);
          if (critPos >= 0 && critPos < allCtrls.length) {
            targetCtrl = allCtrls[critPos].control;
          }
        }
      }
      var okF = Boolean(targetCtrl && applyControlValue(targetCtrl, valF, targetCtrl.closest ? targetCtrl.closest("td, .form-group, .p-field") : null, true));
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
        puedeAvanzarEnFicha: puedeAvanzar,
        columnasDetectadas: scanObj.columnas,
        mensajeError: okF ? null : ("Ficha de " + alF.nombreSeneca + " detectada, pero no se identificó la casilla exacta de nota (" + allCtrls.length + " detectada(s): " + debugBoxes + ").")
      };
    }

    if (MODE === "SCAN_COLUMNS") {
      var s = scanSenecaScreen(CFG);
      return {
        modoPantalla: s.modoPantalla,
        columnas: s.columnas,
        alumnosEnTabla: s.alumnosEnTabla,
        alumnoDetectadoEnFicha: s.alumnoDetectadoEnFicha,
        puedeAvanzarEnFicha: Boolean(s.puedeAvanzarEnFicha)
      };
    }

    if (MODE === "OPEN_STUDENT") {
      var sOpen = scanSenecaScreen(CFG);
      if (sOpen.modoPantalla === "FICHA_ALUMNO") {
        return {
          ok: true,
          openedStudent: sOpen.alumnoDetectadoEnFicha,
          alreadyModal: true
        };
      }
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
      var linkOrTarget =
        cellOpen.querySelector('button, [role="button"], a, [href], [role="link"], [onclick]') ||
        cellOpen.querySelector("i, svg, span, div") ||
        cellOpen;
      dispatchClickSequence(linkOrTarget, false);
      return { ok: true, openedStudent: chosenAl.nombreSeneca };
    }

    if (MODE === "NEXT_AND_FILL_MODAL") {
      var scanNext = scanSenecaScreen(CFG);
      if (scanNext.modoPantalla !== "FICHA_ALUMNO" || !scanNext._nextBtn) {
        return {
          ok: false,
          totalConNota: 1,
          rellenados: 0,
          sinNotaLocal: 0,
          noEncontrados: [],
          multiplesColumnas: false,
          maxColumnasDetectadas: 0,
          filasTablaDetectadas: 0,
          celdasActivadas: 0,
          modoPantalla: scanNext.modoPantalla,
          alumnoDetectadoEnFicha: scanNext.alumnoDetectadoEnFicha,
          puedeAvanzarEnFicha: Boolean(scanNext.puedeAvanzarEnFicha),
          columnasDetectadas: scanNext.columnas,
          mensajeError: "No se detectó el botón siguiente (>) activo dentro de la ficha."
        };
      }
      var alumnosCache = prepareStudentsCache(Array.isArray(CFG.alumnos) ? CFG.alumnos : []);
      var prevStudent = scanNext.alumnoDetectadoEnFicha || "";
      var prevNorm = norm(prevStudent);
      var modalElNext = scanNext._activeModalEl || null;
      dispatchClickSequence(scanNext._nextBtn, false);
      return new Promise(function (resolve) {
        var elapsed = 0;
        var pollCount = 0;
        function pollNext() {
          elapsed += 250;
          pollCount++;
          var newName = "";
          var modalOpen = true;
          var fast = modalElNext ? readActiveModalStudentFast(modalElNext, alumnosCache) : { alive: false, needsFullScan: true };
          if (fast.alive && fast.student) {
            newName = fast.student.nombreSeneca || "";
          } else if (fast.needsFullScan || !fast.alive || pollCount % 3 === 0) {
            var sNow = scanSenecaScreen(CFG);
            modalOpen = sNow.modoPantalla === "FICHA_ALUMNO";
            if (sNow._activeModalEl) modalElNext = sNow._activeModalEl;
            newName = sNow.alumnoDetectadoEnFicha || "";
          }
          var changed = modalOpen && newName && norm(newName) !== prevNorm;
          if (changed) {
            setTimeout(function () {
              var sFinal = scanSenecaScreen(CFG);
              if (sFinal.modoPantalla === "FICHA_ALUMNO") {
                resolve(fillSingleStudentScreen(sFinal, CFG));
              } else {
                resolve({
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
                  mensajeError: "La ficha se cerró antes de poder rellenar la nota."
                });
              }
            }, 350);
            return;
          }
          if (elapsed >= 6000) {
            var sEnd = scanSenecaScreen(CFG);
            resolve({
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
              mensajeError: "No cambió al siguiente alumno al pulsar > (puede que sea el último de la lista)."
            });
            return;
          }
          setTimeout(pollNext, 250);
        }
        setTimeout(pollNext, 250);
      });
    }

    if (MODE === "POLL_JOB") {
      return window.__CZ_SENECA_JOB__ || null;
    }

    if (MODE === "CANCEL_JOB") {
      window.__CZ_SENECA_CANCEL__ = true;
      if (window.__CZ_SENECA_JOB__ && !window.__CZ_SENECA_JOB__.done) {
        window.__CZ_SENECA_JOB__.progressText = "Cancelando volcado...";
      }
      return { ok: true };
    }

    if (MODE === "AUTO_FILL_MODAL") {
      var scanAuto = scanSenecaScreen(CFG);
      if (scanAuto.modoPantalla !== "FICHA_ALUMNO") {
        return {
          done: true,
          processed: 0,
          total: 0,
          rellenados: 0,
          progressText: "Completado",
          result: {
            ok: false,
            totalConNota: 0,
            rellenados: 0,
            sinNotaLocal: 0,
            noEncontrados: [],
            multiplesColumnas: false,
            maxColumnasDetectadas: 0,
            filasTablaDetectadas: 0,
            celdasActivadas: 0,
            modoPantalla: scanAuto.modoPantalla,
            alumnoDetectadoEnFicha: scanAuto.alumnoDetectadoEnFicha,
            puedeAvanzarEnFicha: Boolean(scanAuto.puedeAvanzarEnFicha),
            esLoteFichas: true,
            guardadoModalPulsado: false,
            requiereConfirmacionTick: false,
            columnasDetectadas: scanAuto.columnas,
            mensajeError: "Abre primero la ficha modal del primer alumno en Séneca para usar el auto-volcado."
          }
        };
      }
      var alumnosArr = prepareStudentsCache(Array.isArray(CFG.alumnos) ? CFG.alumnos : []);
      var isAllAuto = CFG.criterioSeleccionado === "__ALL__";
      var critsAuto = Array.isArray(CFG.criteriosActividad) ? CFG.criteriosActividad : [];
      var totalConNotaCfg = 0;
      for (var ai = 0; ai < alumnosArr.length; ai++) {
        var nMapA = alumnosArr[ai].notas || {};
        if (isAllAuto) {
          for (var cj = 0; cj < critsAuto.length; cj++) {
            if (nMapA[critsAuto[cj]]) { totalConNotaCfg++; break; }
          }
        } else if (nMapA[CFG.criterioSeleccionado]) {
          totalConNotaCfg++;
        }
      }
      var selectOptsCount = 0;
      try {
        var selModalA = (scanAuto._activeModalEl && scanAuto._activeModalEl.querySelector("#selecbuscadoralumnado")) ||
          document.getElementById("selecbuscadoralumnado");
        if (selModalA && selModalA.options) {
          for (var oi = 0; oi < selModalA.options.length; oi++) {
            if (cleanRawLabel(selModalA.options[oi].text || selModalA.options[oi].label || "")) {
              selectOptsCount++;
            }
          }
        }
      } catch (e) {}
      var estTotal = selectOptsCount > 0 ? selectOptsCount : alumnosArr.length;
      window.__CZ_SENECA_CANCEL__ = false;
      var autoState = {
        id: Date.now() + "_auto_modal",
        done: false,
        processed: 0,
        total: estTotal,
        rellenados: 0,
        progressText: "Iniciando auto-volcado de fichas...",
        result: null
      };
      window.__CZ_SENECA_JOB__ = autoState;

      var seenKeys = {};
      var missingNames = [];
      var sinNotaCnt = 0;
      var lastErrorMsg = null;
      var lastStudentName = scanAuto.alumnoDetectadoEnFicha || "";
      var lastModalEl = scanAuto._activeModalEl || null;

      function finishAuto(extraErr, lastScan, savedClicked, exitClicked) {
        if (autoState.done) return;
        var curScan = lastScan || null;
        if (!curScan) {
          try {
            curScan = scanSenecaScreen(CFG);
          } catch (eScan) {
            curScan = { modoPantalla: "NO_DETECTADO", columnas: scanAuto.columnas || [], puedeAvanzarEnFicha: false };
          }
        }
        var finalErr = (autoState.rellenados === 0)
          ? (extraErr || lastErrorMsg || "No se pudo rellenar ninguna nota en las fichas recorridas.")
          : null;
        var tickWarn = autoState.rellenados > 0;
        var guardPulsado = Boolean(savedClicked);
        var salirPulsado = Boolean(exitClicked);
        if (CFG.mostrarToastEnPagina !== false && tickWarn) {
          try {
            var msgToast;
            if (guardPulsado && salirPulsado) {
              msgToast = "Cuaderno de Zambrano: " + autoState.rellenados + " ficha(s) rellenada(s). Se pulsó «Guardar y continuar» y «Salir» en el último alumno. IMPORTANTE: pulsa el botón del tick (✓) arriba a la derecha en la pantalla de alumnos y actividades o no se guardarán las notas.";
            } else if (guardPulsado) {
              msgToast = "Cuaderno de Zambrano: " + autoState.rellenados + " ficha(s) rellenada(s) y «Guardar y continuar» pulsado en el último alumno. IMPORTANTE: sal de la ficha si sigue abierta y pulsa el botón del tick (✓) arriba a la derecha o no se guardarán las notas.";
            } else {
              msgToast = "Cuaderno de Zambrano: " + autoState.rellenados + " ficha(s) rellenada(s). IMPORTANTE: pulsa «Guardar y continuar» y «Salir» en el último alumno, y después el tick (✓) arriba a la derecha o no se guardarán las notas.";
            }
            showPageToast(msgToast, true);
          } catch (eToast) {}
        }
        autoState.done = true;
        autoState.progressText = "Completado";
        autoState.result = {
          ok: autoState.rellenados > 0,
          totalConNota: Math.max(autoState.rellenados, totalConNotaCfg),
          rellenados: autoState.rellenados,
          sinNotaLocal: sinNotaCnt,
          noEncontrados: missingNames,
          multiplesColumnas: false,
          maxColumnasDetectadas: 0,
          filasTablaDetectadas: autoState.processed,
          celdasActivadas: 0,
          modoPantalla: (curScan && curScan.modoPantalla) || "NO_DETECTADO",
          alumnoDetectadoEnFicha: curScan && curScan.modoPantalla === "FICHA_ALUMNO"
            ? (curScan.alumnoDetectadoEnFicha || lastStudentName || null)
            : null,
          notaEnFicha: autoState.rellenados + "/" + autoState.processed + " fichas",
          puedeAvanzarEnFicha: Boolean(curScan && curScan.puedeAvanzarEnFicha),
          esLoteFichas: true,
          guardadoModalPulsado: guardPulsado,
          salirModalPulsado: salirPulsado,
          requiereConfirmacionTick: tickWarn,
          columnasDetectadas: (curScan && curScan.columnas) || scanAuto.columnas || [],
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
        if (autoState.done || window.__CZ_SENECA_JOB__ !== autoState) return;
        if (window.__CZ_SENECA_CANCEL__) {
          finishAuto("Auto-volcado cancelado por el usuario.", sAtEnd, false, false);
          return;
        }
        if (autoState.rellenados === 0) {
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
          autoState.progressText = "Guardando último alumno («Guardar y continuar»)...";
          dispatchClickSequence(saveBtn, false);
        } catch (eSave) {
          finishAuto(null, sAtEnd, false, false);
          return;
        }
        setTimeout(function () {
          if (autoState.done || window.__CZ_SENECA_JOB__ !== autoState) return;
          if (window.__CZ_SENECA_CANCEL__) {
            finishAuto("Auto-volcado cancelado por el usuario.", null, true, false);
            return;
          }
          try {
            var scopeAfter = findActiveDialogScope(null);
            if (!scopeAfter) {
              finishAuto(null, { modoPantalla: "NAVEGACION_POR_ALUMNO", columnas: scanAuto.columnas || [], puedeAvanzarEnFicha: false }, true, false);
              return;
            }
            var exitBtn = findModalExitButton(scopeAfter);
            if (!exitBtn) {
              finishAuto(null, null, true, false);
              return;
            }
            autoState.progressText = "Cerrando ficha («Salir»)...";
            dispatchClickSequence(exitBtn, false);
          } catch (eExit) {
            finishAuto(null, null, true, false);
            return;
          }
          var closeElapsed = 0;
          function pollModalExit() {
            if (autoState.done || window.__CZ_SENECA_JOB__ !== autoState) return;
            if (window.__CZ_SENECA_CANCEL__) {
              finishAuto("Auto-volcado cancelado por el usuario.", null, true, true);
              return;
            }
            try {
              closeElapsed += 250;
              var stillOpen = findActiveDialogScope(null);
              if (!stillOpen || closeElapsed >= 1500) {
                var fallbackAfterExit = !stillOpen
                  ? { modoPantalla: "NAVEGACION_POR_ALUMNO", columnas: scanAuto.columnas || [], puedeAvanzarEnFicha: false }
                  : null;
                finishAuto(null, fallbackAfterExit, true, true);
                return;
              }
            } catch (ePoll) {
              finishAuto(null, { modoPantalla: "NAVEGACION_POR_ALUMNO", columnas: scanAuto.columnas || [], puedeAvanzarEnFicha: false }, true, true);
              return;
            }
            setTimeout(pollModalExit, 250);
          }
          setTimeout(pollModalExit, 250);
        }, 650);
      }

      function stepAutoModal(preScanned) {
        if (autoState.done || window.__CZ_SENECA_JOB__ !== autoState) return;
        if (window.__CZ_SENECA_CANCEL__) {
          finishAuto("Auto-volcado cancelado por el usuario.", preScanned || null, false, false);
          return;
        }
        var sNow = preScanned || scanSenecaScreen(CFG);
        if (sNow.modoPantalla !== "FICHA_ALUMNO") {
          finishAuto("La ficha modal se cerró durante el auto-volcado.", sNow, false, false);
          return;
        }
        if (sNow._activeModalEl) lastModalEl = sNow._activeModalEl;
        var curName = sNow.alumnoDetectadoEnFicha || "";
        var curKey = norm(curName);
        if (curKey && seenKeys[curKey]) {
          saveLastAndExitThenFinish(sNow);
          return;
        }
        if (curKey) seenKeys[curKey] = true;
        if (curName) lastStudentName = curName;

        var rOne = fillSingleStudentScreen(sNow, Object.assign({}, CFG, { mostrarToastEnPagina: false }));
        autoState.processed++;
        if (rOne.ok) {
          autoState.rellenados++;
        } else if (rOne.sinNotaLocal > 0) {
          sinNotaCnt++;
        } else {
          if (curName) missingNames.push(curName);
          if (rOne.mensajeError) lastErrorMsg = rOne.mensajeError;
        }
        autoState.progressText = "Auto-volcando: " + autoState.processed +
          (estTotal > 0 ? ("/" + estTotal) : "") +
          (curName ? (" · " + curName) : "") +
          " (" + autoState.rellenados + " rellenadas)";

        if (window.__CZ_SENECA_CANCEL__) {
          finishAuto("Auto-volcado cancelado por el usuario.", sNow, false, false);
          return;
        }
        var nextBtn = sNow._nextBtn;
        if (!nextBtn || (estTotal > 0 && autoState.processed >= estTotal)) {
          saveLastAndExitThenFinish(sNow);
          return;
        }
        dispatchClickSequence(nextBtn, false);
        var waitElapsed = 0;
        var pollCount = 0;
        function pollNextAuto() {
          if (window.__CZ_SENECA_JOB__ !== autoState) return;
          if (window.__CZ_SENECA_CANCEL__) {
            finishAuto("Auto-volcado cancelado por el usuario.", null, false, false);
            return;
          }
          waitElapsed += 300;
          pollCount++;
          var nextName = "";
          var modalStillOpen = true;
          var fallbackScan = null;
          var fast = lastModalEl ? readActiveModalStudentFast(lastModalEl, alumnosArr) : { alive: false, needsFullScan: true };
          if (fast.alive && fast.student) {
            nextName = fast.student.nombreSeneca || "";
          } else if (fast.needsFullScan || !fast.alive || pollCount % 4 === 0) {
            fallbackScan = scanSenecaScreen(CFG);
            modalStillOpen = fallbackScan.modoPantalla === "FICHA_ALUMNO";
            if (fallbackScan._activeModalEl) lastModalEl = fallbackScan._activeModalEl;
            nextName = fallbackScan.alumnoDetectadoEnFicha || "";
          }
          var nextKey = norm(nextName);
          if (modalStillOpen && nextKey && nextKey !== curKey) {
            if (seenKeys[nextKey]) {
              saveLastAndExitThenFinish(fallbackScan || null);
              return;
            }
            setTimeout(function () { stepAutoModal(null); }, 600);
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

      setTimeout(function () { stepAutoModal(scanAuto); }, 150);
      return {
        id: autoState.id,
        done: autoState.done,
        processed: autoState.processed,
        total: autoState.total,
        rellenados: autoState.rellenados,
        progressText: autoState.progressText,
        result: autoState.result
      };
    }

    if (MODE === "DIAGNOSE") {
      var scanD = scanSenecaScreen(CFG, true);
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
      var alumnosD = prepareStudentsCache(Array.isArray(CFG.alumnos) ? CFG.alumnos : []);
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
      var modalCtrlsDiag = [];
      if (scanD.modoPantalla === "FICHA_ALUMNO") {
        var diagScopesD = scanD._activeModalEl ? [scanD._activeModalEl] : scanD._collected.roots;
        modalCtrlsDiag = collectModalGradeControls(diagScopesD, scanD._activeModalEl, scanD._selectorEl, alumnosD);
        openInputsCount = modalCtrlsDiag.length;
        matchedStudents = 1;
      }
      var hint;
      if (scanD.modoPantalla === "NAVEGACION_POR_ALUMNO") {
        hint = "Tabla de resumen (" + matchedStudents + " alumnos, " + scanD.columnas.length + " columnas): las celdas abren el modal individual del alumno al pulsar.";
      } else if (scanD.modoPantalla === "FICHA_ALUMNO") {
        hint = "Modal/ficha individual detectado para: " + (scanD.alumnoDetectadoEnFicha || "") + " (" + openInputsCount + " casilla(s) de nota).";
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
        "Modo detectado: " + scanD.modoPantalla + (scanD._activeModalEl ? " (Modal superpuesto)" : ""),
        "Alumno en ficha: " + (scanD.alumnoDetectadoEnFicha || "(ninguno)") + " | Siguiente (>): " + (scanD.puedeAvanzarEnFicha ? "Sí" : "No"),
        "Roots accesibles: " + collectedD.roots.length + " (bloqueados: " + collectedD.blockedFrames + ")",
        "Tablas/Rejillas: " + tablesSet.length + " | Filas totales: " + allRowsD.length,
        "Alumnos encontrados: " + matchedStudents + "/" + alumnosD.length,
        "Casillas abiertas: " + openInputsCount + " | Celdas clicables: " + clickableCellsCount,
        "Columnas de nota (" + scanD.columnas.length + "): " + (colsTxt || "(ninguna)"),
        "Diagnóstico: " + hint
      ];
      if (scanD.modoPantalla === "FICHA_ALUMNO") {
        lines.push("Casillas modal: " + describeModalControls(modalCtrlsDiag));
      }
      if (unmatchedSample.length > 0 && scanD.modoPantalla !== "FICHA_ALUMNO") {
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
        puedeAvanzarEnFicha: Boolean(scanD.puedeAvanzarEnFicha),
        columnasDetectadas: scanD.columnas,
        headersSample: headersSample,
        unmatchedSample: unmatchedSample,
        summaryText: lines.join("\n")
      };
    }

    // MODE === "FILL"
    var scanFill = scanSenecaScreen(CFG);
    if (scanFill.modoPantalla === "FICHA_ALUMNO") {
      return fillSingleStudentScreen(scanFill, CFG);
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
        puedeAvanzarEnFicha: false,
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
          puedeAvanzarEnFicha: false,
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
      puedeAvanzarEnFicha: false,
      mensajeError: String(err && err.message ? err.message : err)
    };
  }
}

function leerEstadoJobEnFrame() {
  try {
    return window.__CZ_SENECA_JOB__ || null;
  } catch (e) {
    return null;
  }
}

function cancelarJobEnFrame() {
  try {
    window.__CZ_SENECA_CANCEL__ = true;
    var j = window.__CZ_SENECA_JOB__;
    if (j && !j.done) {
      j.done = true;
      j.progressText = "Cancelado";
      var rel = Number(j.rellenados || 0);
      j.result = j.result || {
        ok: rel > 0,
        totalConNota: Math.max(rel, Number(j.total || 0)),
        rellenados: rel,
        sinNotaLocal: 0,
        noEncontrados: [],
        multiplesColumnas: false,
        maxColumnasDetectadas: 0,
        filasTablaDetectadas: Number(j.processed || 0),
        celdasActivadas: Number(j.celdasActivadas || 0),
        modoPantalla: "NO_DETECTADO",
        esLoteFichas: true,
        guardadoModalPulsado: false,
        salirModalPulsado: false,
        requiereConfirmacionTick: rel > 0,
        mensajeError: rel > 0 ? null : "Auto-volcado cancelado por el usuario."
      };
    }
    return { ok: true };
  } catch (e) {
    return { ok: false };
  }
}

function handleFichaModalResult(fichaRes) {
  detectedMode = "FICHA_ALUMNO";
  detectedStudentInFicha = fichaRes.alumnoDetectadoEnFicha || null;
  hasNextInModal = Boolean(fichaRes.puedeAvanzarEnFicha);
  updateNavGuide();
  if (fichaRes.ok) {
    showResult(
      "ok",
      `Ficha de ${fichaRes.alumnoDetectadoEnFicha || "alumno"} rellenada (${fichaRes.notaEnFicha || ""}). ` +
      (hasNextInModal
        ? "Pulsa 'Siguiente ▶ y volcar' o '⚡ Auto-volcar todos'."
        : "Sal de la ficha y pulsa el tick (✓) arriba a la derecha en Séneca para guardar.")
    );
  } else {
    showResult(
      "warn",
      fichaRes.mensajeError || `Ficha de ${fichaRes.alumnoDetectadoEnFicha || "alumno"} detectada, sin coincidencia automática.`
    );
  }
}

function stopAutoPoll() {
  if (autoJobTimer) {
    clearInterval(autoJobTimer);
    autoJobTimer = null;
  }
  autoJobActive = false;
  autoPollInFlight = false;
  autoJobFrameId = null;
  if (btnCancelarVolcado) btnCancelarVolcado.style.display = "none";
  if (btnVolcar) btnVolcar.style.display = "";
  const alumnos = currentPayload && Array.isArray(currentPayload.alumnos) ? currentPayload.alumnos : [];
  if (btnDiagnostico) btnDiagnostico.disabled = alumnos.length === 0;
  if (btnVolcar) btnVolcar.disabled = !currentPayload || Number((currentMeta && currentMeta.conNota) || 0) === 0;
  updateNavGuide();
}

function handleAutoLoteResult(res) {
  if (!res) {
    showResult("err", "No se recibió respuesta del auto-volcado.");
    return;
  }
  if (res.modoPantalla) {
    detectedMode = res.modoPantalla || "NO_DETECTADO";
    detectedStudentInFicha = res.modoPantalla === "FICHA_ALUMNO" ? (res.alumnoDetectadoEnFicha || null) : null;
    hasNextInModal = Boolean(res.puedeAvanzarEnFicha);
    updateNavGuide();
  }
  if (res.mensajeError) {
    showResult("err", res.mensajeError);
    return;
  }
  const omitTxt = res.sinNotaLocal > 0 ? ` (${res.sinNotaLocal} sin nota local)` : "";
  if (res.requiereConfirmacionTick) {
    let detalle;
    if (res.guardadoModalPulsado && res.salirModalPulsado) {
      detalle = "Se pulsó «Guardar y continuar» y «Salir» en el último alumno. IMPORTANTE: pulsa el botón del tick (✓) arriba a la derecha en la pantalla de alumnos y actividades o no se guardarán las notas.";
    } else if (res.guardadoModalPulsado) {
      detalle = "Se pulsó «Guardar y continuar» en el último alumno. IMPORTANTE: sal de la ficha si sigue abierta y pulsa el botón del tick (✓) arriba a la derecha o no se guardarán las notas.";
    } else {
      detalle = "IMPORTANTE: pulsa «Guardar y continuar» y «Salir» en el último alumno, y después el tick (✓) arriba a la derecha o no se guardarán las notas.";
    }
    showResult(
      "warn",
      `⚠️ ${res.rellenados}/${res.filasTablaDetectadas} fichas volcadas${omitTxt}. ${detalle}`
    );
    return;
  }
  showResult(
    "ok",
    `✅ ${res.rellenados}/${res.filasTablaDetectadas} fichas rellenadas${omitTxt}. Sal de la ficha y pulsa el tick (✓) arriba a la derecha para guardar.`
  );
}

async function autoVolcarEnModal() {
  if (!currentPayload || autoJobActive) return;
  clearResult();
  autoJobActive = true;
  autoPollInFlight = false;
  autoJobFrameId = null;
  autoJobTicks = 0;
  btnVolcar.style.display = "none";
  btnCancelarVolcado.style.display = "";
  btnDiagnostico.disabled = true;
  updateNavGuide();
  showResult("info", "Iniciando auto-volcado de fichas...");
  try {
    const tabs = await ext.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (!tab || !tab.id) {
      stopAutoPoll();
      showResult("err", "No se encontró ninguna pestaña activa.");
      return;
    }
    const cfgAuto = Object.assign({}, currentPayload, {
      columnaIndice: getSelectedColumnIndex(),
      mostrarToastEnPagina: true
    });
    const injected = await ext.scripting.executeScript({
      target: { tabId: tab.id, allFrames: true },
      func: ejecutarAccionEnFrame,
      args: [{ mode: "AUTO_FILL_MODAL", cfg: cfgAuto }]
    });
    const activeEntry = (injected || []).find((r) => r && r.result && r.result.done === false);
    const states = (injected || []).map((r) => r && r.result).filter(Boolean);
    const activeState = activeEntry ? activeEntry.result : null;
    if (!activeState) {
      const doneBest = states.find((s) => s.result && s.result.esLoteFichas) || states[0];
      stopAutoPoll();
      handleAutoLoteResult(doneBest && doneBest.result ? doneBest.result : doneBest);
      return;
    }
    autoJobFrameId = (typeof activeEntry.frameId === "number") ? activeEntry.frameId : null;
    showResult("info", activeState.progressText || "Auto-volcando fichas...");
    let nullPolls = 0;
    autoJobTimer = setInterval(async () => {
      if (!autoJobActive || autoPollInFlight) return;
      autoJobTicks++;
      if (autoJobTicks > 400) {
        stopAutoPoll();
        showResult("err", "Tiempo de espera agotado durante el auto-volcado.");
        return;
      }
      autoPollInFlight = true;
      try {
        const target = autoJobFrameId !== null
          ? { tabId: tab.id, frameIds: [autoJobFrameId] }
          : { tabId: tab.id, allFrames: true };
        const polled = await ext.scripting.executeScript({
          target,
          func: leerEstadoJobEnFrame
        });
        const jobs = (polled || []).map((r) => r && r.result).filter(Boolean);
        const targetJob = jobs.find((j) => j.id === activeState.id) || jobs[0];
        if (!targetJob) {
          nullPolls++;
          if (nullPolls >= 12) {
            stopAutoPoll();
            showResult("warn", "La pantalla de Séneca se recargó o cerró. Revisa las notas y pulsa el tick (✓) si procede.");
          }
          return;
        }
        nullPolls = 0;
        if (targetJob.progressText && !targetJob.done) {
          showResult("info", targetJob.progressText);
        }
        if (targetJob.done) {
          stopAutoPoll();
          handleAutoLoteResult(targetJob.result);
        }
      } catch (e) {
        nullPolls++;
        if (nullPolls >= 12) {
          stopAutoPoll();
          showResult("warn", "Se perdió la conexión con el frame de Séneca. Ya puedes volver a volcar.");
        }
      } finally {
        autoPollInFlight = false;
      }
    }, 450);
  } catch (err) {
    stopAutoPoll();
    showResult("err", `Error en auto-volcado: ${err && err.message ? err.message : err}`);
  }
}

async function cancelarVolcadoActivo() {
  try {
    const tabs = await ext.tabs.query({ active: true, currentWindow: true });
    const tab = tabs && tabs[0];
    if (tab && tab.id) {
      const target = autoJobFrameId !== null
        ? { tabId: tab.id, frameIds: [autoJobFrameId] }
        : { tabId: tab.id, allFrames: true };
      await ext.scripting.executeScript({
        target,
        func: cancelarJobEnFrame
      });
    }
  } catch (e) {
  } finally {
    stopAutoPoll();
    showResult("warn", "Volcado cancelado. Ya puedes volver a volcar.");
  }
}

async function volcarEnPestanaActiva() {
  if (!currentPayload) return;
  clearResult();
  btnVolcar.disabled = true;
  btnDiagnostico.disabled = true;
  btnSiguienteModal.disabled = true;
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

    const fichaRes = frameResults.find((r) => r.modoPantalla === "FICHA_ALUMNO" && r.ok)
      || frameResults.find((r) => r.modoPantalla === "FICHA_ALUMNO");
    if (fichaRes) {
      handleFichaModalResult(fichaRes);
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
      detectedStudentInFicha = null;
      hasNextInModal = false;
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
    detectedStudentInFicha = null;
    hasNextInModal = false;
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
    updateNavGuide();
  }
}

async function siguienteYVolcarEnModal() {
  if (!currentPayload) return;
  clearResult();
  btnVolcar.disabled = true;
  btnDiagnostico.disabled = true;
  btnSiguienteModal.disabled = true;
  showResult("info", "Pasando al siguiente alumno y volcando nota...");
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
      args: [{ mode: "NEXT_AND_FILL_MODAL", cfg: cfgToSend }]
    });
    const frameResults = (injected || []).map((r) => r && r.result).filter(Boolean);
    const best = frameResults.find((r) => r.modoPantalla === "FICHA_ALUMNO" && r.ok)
      || frameResults.find((r) => r.modoPantalla === "FICHA_ALUMNO")
      || frameResults[0];
    if (!best) {
      showResult("err", "No se recibió respuesta de la ficha en Séneca.");
      return;
    }
    if (best.modoPantalla === "FICHA_ALUMNO") {
      handleFichaModalResult(best);
    } else {
      detectedMode = best.modoPantalla || "NO_DETECTADO";
      detectedStudentInFicha = null;
      hasNextInModal = false;
      updateNavGuide();
      showResult("warn", best.mensajeError || "No se detectó la ficha abierta tras avanzar.");
    }
  } catch (err) {
    showResult("err", `Error pasando al siguiente alumno: ${err && err.message ? err.message : err}`);
  } finally {
    const alumnos = currentPayload && Array.isArray(currentPayload.alumnos) ? currentPayload.alumnos : [];
    btnDiagnostico.disabled = alumnos.length === 0;
    btnVolcar.disabled = !currentPayload || Number((currentMeta && currentMeta.conNota) || 0) === 0;
    updateNavGuide();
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
      setTimeout(escanearColumnasPestana, 700);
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
    const modeRank = (m) => (m === "FICHA_ALUMNO" ? 3 : (m === "NAVEGACION_POR_ALUMNO" ? 2 : (m === "MULTI_ALUMNO" ? 1 : 0)));
    frameResults.sort((a, b) =>
      (modeRank(b.modoPantalla) - modeRank(a.modoPantalla)) ||
      (b.rowsMatchedStudents - a.rowsMatchedStudents) ||
      ((b.openInputsCount + b.clickableCellsCount) - (a.openInputsCount + a.clickableCellsCount)) ||
      (b.tablesCount - a.tablesCount)
    );
    const best = frameResults[0];
    if (Array.isArray(best.columnasDetectadas) && best.columnasDetectadas.length > 0) {
      colRow.className = "col-row visible";
      populateColumnSelect(best.columnasDetectadas);
    }
    if (best.modoPantalla) {
      detectedMode = best.modoPantalla;
      detectedStudentInFicha = best.alumnoDetectadoEnFicha || null;
      hasNextInModal = Boolean(best.puedeAvanzarEnFicha);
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
btnSiguienteModal.addEventListener("click", siguienteYVolcarEnModal);
if (btnAutoVolcarModal) btnAutoVolcarModal.addEventListener("click", autoVolcarEnModal);
if (btnCancelarVolcado) btnCancelarVolcado.addEventListener("click", cancelarVolcadoActivo);
btnRefrescar.addEventListener("click", cargarPayload);
btnVolcar.addEventListener("click", volcarEnPestanaActiva);
btnDiagnostico.addEventListener("click", diagnosticarPestanaActiva);
document.addEventListener("DOMContentLoaded", cargarPayload);
