package com.example.ui.components

import android.annotation.SuppressLint
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.content.MutableContextWrapper
import android.graphics.Bitmap
import android.net.Uri
import android.net.http.SslError
import android.os.Message
import android.view.MotionEvent
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.JsPromptResult
import android.webkit.JsResult
import android.webkit.RenderProcessGoneDetail
import android.webkit.SslErrorHandler
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.OpenInNew
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.DeleteSweep
import androidx.compose.material.icons.filled.DesktopWindows
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Language
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Upload
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import com.example.data.model.CriterioEvaluacion
import com.example.data.model.NotaEvaluacion
import com.example.util.ActividadEdicionHelper
import com.example.util.FormatoNotaSeneca
import com.example.util.SenecaColumnaDetectada
import com.example.util.SenecaDiagnosticoResultado
import com.example.util.SenecaEscaneoPantalla
import com.example.util.SenecaVolcadoResultado
import com.example.util.SenecaWebAssistantHelper
import kotlinx.coroutines.delay
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume
import org.json.JSONArray
import org.json.JSONObject

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SenecaWebAssistantDialog(
    unidadSda: String,
    area: String,
    grupo: String,
    alumnos: List<Alumno>,
    actividades: List<ActividadEvaluacion>,
    criteriosCatalogo: List<CriterioEvaluacion>,
    notas: List<NotaEvaluacion>,
    onMensaje: (String) -> Unit,
    onDismiss: () -> Unit
) {
    val context = LocalContext.current
    val focusManager = LocalFocusManager.current

    var actividadSeleccionadaId by remember(actividades) {
        mutableStateOf(actividades.firstOrNull()?.id)
    }
    val actividadActual = remember(actividades, actividadSeleccionadaId) {
        actividades.firstOrNull { it.id == actividadSeleccionadaId } ?: actividades.firstOrNull()
    }

    val criteriosActividad = remember(actividadActual) {
        val raw = actividadActual?.criteriosCodigosJson ?: "[]"
        try {
            val arr = JSONArray(raw)
            List(arr.length()) { idx -> arr.getString(idx) }
        } catch (_: Exception) {
            emptyList()
        }
    }

    val conteosPorCriterio = remember(actividadActual?.id, criteriosActividad, notas) {
        val actId = actividadActual?.id ?: return@remember emptyMap<String, Int>()
        criteriosActividad.associateWith { cod ->
            notas.count { n -> n.actividadId == actId && n.criterioCodigo == cod && n.valor != null }
        }
    }

    var criterioSeleccionado by remember(actividadActual?.id, criteriosActividad, unidadSda) {
        val inicial = if (unidadSda == "GLOBAL") {
            criteriosActividad.firstOrNull { (conteosPorCriterio[it] ?: 0) > 0 }
                ?: criteriosActividad.firstOrNull()
                ?: SenecaWebAssistantHelper.CRITERIO_TODOS
        } else {
            criteriosActividad.firstOrNull() ?: SenecaWebAssistantHelper.CRITERIO_TODOS
        }
        mutableStateOf(inicial)
    }
    var formatoSeleccionado by remember { mutableStateOf(FormatoNotaSeneca.COMA) }
    var columnaIndice by remember { mutableIntStateOf(0) } // 0 = Auto

    var panelControlesAbierto by remember { mutableStateOf(true) }
    var mostrarPreviewDialog by remember { mutableStateOf(false) }
    var mostrarNoEncontradosDialog by remember { mutableStateOf(false) }
    var resultadoVolcado by remember { mutableStateOf<SenecaVolcadoResultado?>(null) }
    var jobVolcadoActivo by remember { mutableStateOf(false) }
    var progresoVolcadoTexto by remember { mutableStateOf("") }
    var diagnosticoResultado by remember { mutableStateOf<SenecaDiagnosticoResultado?>(null) }
    var mostrarDiagnosticoDialog by remember { mutableStateOf(false) }
    var ejecutandoDiagnostico by remember { mutableStateOf(false) }

    var urlTexto by remember { mutableStateOf(SenecaWebAssistantHelper.URL_SENECA_PORTAL) }
    var canGoBack by remember { mutableStateOf(false) }
    var canGoForward by remember { mutableStateOf(false) }
    var progressCarga by remember { mutableIntStateOf(0) }
    var webViewSeed by remember { mutableIntStateOf(0) }
    var webViewRef by remember { mutableStateOf<WebView?>(null) }
    var popupWebView by remember { mutableStateOf<WebView?>(null) }
    var popupUrlTexto by remember { mutableStateOf("") }
    var modoEscritorio by remember { mutableStateOf(false) }
    var errorCargaWeb by remember { mutableStateOf<String?>(null) }
    var jsDialogState by remember { mutableStateOf<SenecaJsDialogState?>(null) }

    var expandedActividad by remember { mutableStateOf(false) }
    var expandedCriterio by remember { mutableStateOf(false) }
    var expandedColumna by remember { mutableStateOf(false) }
    var columnasDetectadas by remember { mutableStateOf<List<SenecaColumnaDetectada>>(emptyList()) }
    var escaneoPantalla by remember { mutableStateOf<SenecaEscaneoPantalla?>(null) }
    var escaneandoColumnas by remember { mutableStateOf(false) }
    var alumnoGuiaIdx by remember { mutableIntStateOf(0) }

    val critDescMap = remember(actividadActual?.id, actividadActual?.area, actividadActual?.curso, actividadActual?.grupo, criteriosCatalogo) {
        val filtrados = actividadActual?.let {
            ActividadEdicionHelper.filtrarCriteriosParaActividad(it, criteriosCatalogo)
        } ?: criteriosCatalogo
        filtrados.associate { it.codigo to it.descripcion }
    }

    val filasVolcado = remember(alumnos, actividadActual, criteriosActividad, notas, formatoSeleccionado) {
        if (actividadActual == null) {
            emptyList()
        } else {
            SenecaWebAssistantHelper.construirFilasVolcado(
                alumnos = alumnos,
                actividad = actividadActual,
                criteriosActividad = criteriosActividad,
                notas = notas,
                formato = formatoSeleccionado
            )
        }
    }

    val filasConNota = remember(filasVolcado, criterioSeleccionado, criteriosActividad) {
        if (criterioSeleccionado == SenecaWebAssistantHelper.CRITERIO_TODOS) {
            filasVolcado.filter { fila ->
                criteriosActividad.any { cod -> !fila.notasPorCriterio[cod].isNullOrBlank() }
            }
        } else {
            filasVolcado.filter { !it.notasPorCriterio[criterioSeleccionado].isNullOrBlank() }
        }
    }
    val conNotaCount = filasConNota.size

    val escanearColumnasPantalla: () -> Unit = {
        val act = actividadActual
        val wv = webViewRef
        if (act != null && wv != null && !escaneandoColumnas && !jobVolcadoActivo) {
            escaneandoColumnas = true
            val js = SenecaWebAssistantHelper.generarScriptEscaneoColumnas(
                filas = filasVolcado,
                actividadNombre = act.nombre,
                criterioSeleccionado = criterioSeleccionado,
                criteriosActividad = criteriosActividad
            )
            wv.evaluateJavascript(js) { raw ->
                escaneandoColumnas = false
                val scan = SenecaWebAssistantHelper.parsearEscaneoPantalla(raw)
                if (scan != null) {
                    escaneoPantalla = scan
                    if (scan.columnas.isNotEmpty() || scan.modoPantalla != SenecaWebAssistantHelper.MODO_MULTI_ALUMNO) {
                        columnasDetectadas = scan.columnas
                    }
                    if (columnaIndice > scan.columnas.size && scan.columnas.isNotEmpty()) {
                        columnaIndice = 0
                    }
                }
            }
        }
    }
    val latestEscanearColumnas by rememberUpdatedState(escanearColumnasPantalla)

    LaunchedEffect(actividadActual?.id, criterioSeleccionado, webViewSeed) {
        resultadoVolcado = null
        jobVolcadoActivo = false
        progresoVolcadoTexto = ""
        diagnosticoResultado = null
        alumnoGuiaIdx = 0
        if (webViewRef != null && actividadActual != null) {
            latestEscanearColumnas()
        }
    }

    LaunchedEffect(jobVolcadoActivo, webViewRef) {
        if (!jobVolcadoActivo) return@LaunchedEffect
        val wv = webViewRef
        if (wv == null) {
            jobVolcadoActivo = false
            progresoVolcadoTexto = ""
            return@LaunchedEffect
        }
        val startMs = System.currentTimeMillis()
        var nullPolls = 0
        while (jobVolcadoActivo) {
            delay(450)
            if (!jobVolcadoActivo) break
            if (System.currentTimeMillis() - startMs > 180_000L) {
                jobVolcadoActivo = false
                progresoVolcadoTexto = ""
                resultadoVolcado = SenecaVolcadoResultado(
                    ok = false,
                    mensajeError = "Tiempo de espera agotado activando las celdas en Séneca."
                )
                break
            }
            val raw = suspendCancellableCoroutine<String?> { cont ->
                wv.evaluateJavascript(SenecaWebAssistantHelper.generarScriptEstadoVolcado()) { res ->
                    if (cont.isActive) cont.resume(res)
                }
            }
            if (!jobVolcadoActivo) break
            val state = SenecaWebAssistantHelper.parsearEstadoJobVolcado(raw)
            if (state == null) {
                nullPolls++
                if (nullPolls >= 12) {
                    jobVolcadoActivo = false
                    progresoVolcadoTexto = ""
                    onMensaje("La pantalla de Séneca se recargó o cerró. Revisa las notas y pulsa el tick (✓) si procede.")
                    break
                }
            } else {
                nullPolls = 0
                if (state.progressText.isNotBlank()) {
                    progresoVolcadoTexto = state.progressText
                }
                if (state.done) {
                    jobVolcadoActivo = false
                    progresoVolcadoTexto = ""
                    val parsedRes = state.result ?: SenecaWebAssistantHelper.parsearResultadoVolcado(raw)
                    resultadoVolcado = parsedRes
                    if (parsedRes.columnasDetectadas.isNotEmpty()) {
                        columnasDetectadas = parsedRes.columnasDetectadas
                    }
                    if (parsedRes.requiereConfirmacionTick && parsedRes.rellenados > 0) {
                        escaneoPantalla = SenecaEscaneoPantalla(
                            modoPantalla = parsedRes.modoPantalla,
                            columnas = parsedRes.columnasDetectadas.ifEmpty { columnasDetectadas },
                            alumnosEnTabla = parsedRes.filasTablaDetectadas,
                            alumnoDetectadoEnFicha = parsedRes.alumnoDetectadoEnFicha,
                            puedeAvanzarEnFicha = parsedRes.puedeAvanzarEnFicha
                        )
                        val toastTick = when {
                            parsedRes.guardadoModalPulsado && parsedRes.salirModalPulsado ->
                                "¡Pulsa el tick (✓) arriba a la derecha en Séneca para guardar!"
                            parsedRes.guardadoModalPulsado ->
                                "¡Sal de la ficha si sigue abierta y pulsa el tick (✓) arriba a la derecha para guardar!"
                            else ->
                                "IMPORTANTE: pulsa «Guardar y continuar», «Salir» y luego el tick (✓) arriba a la derecha en Séneca."
                        }
                        onMensaje(toastTick)
                    } else if (parsedRes.modoPantalla != SenecaWebAssistantHelper.MODO_NO_DETECTADO) {
                        escaneoPantalla = SenecaEscaneoPantalla(
                            modoPantalla = parsedRes.modoPantalla,
                            columnas = parsedRes.columnasDetectadas.ifEmpty { columnasDetectadas },
                            alumnosEnTabla = parsedRes.filasTablaDetectadas,
                            alumnoDetectadoEnFicha = parsedRes.alumnoDetectadoEnFicha,
                            puedeAvanzarEnFicha = parsedRes.puedeAvanzarEnFicha
                        )
                    }
                }
            }
        }
    }

    val lanzarAutoVolcadoModal: () -> Unit = {
        val act = actividadActual
        val wv = webViewRef
        if (act != null && wv != null && conNotaCount > 0 && !jobVolcadoActivo) {
            resultadoVolcado = null
            val js = SenecaWebAssistantHelper.generarScriptAutoModal(
                filas = filasVolcado,
                actividadNombre = act.nombre,
                criterioSeleccionado = criterioSeleccionado,
                criteriosActividad = criteriosActividad,
                columnaIndice = columnaIndice,
                mostrarToastEnPagina = true
            )
            wv.evaluateJavascript(js) { raw ->
                val jobState = SenecaWebAssistantHelper.parsearEstadoJobVolcado(raw)
                if (jobState != null && !jobState.done) {
                    progresoVolcadoTexto = jobState.progressText
                    jobVolcadoActivo = true
                } else {
                    jobVolcadoActivo = false
                    progresoVolcadoTexto = ""
                    val parsedRes = jobState?.result
                        ?: SenecaWebAssistantHelper.parsearResultadoVolcado(raw)
                    resultadoVolcado = parsedRes
                }
            }
        }
    }

    val ejecutarDiagnostico: () -> Unit = {
        val act = actividadActual
        val wv = webViewRef
        if (act != null && wv != null && !ejecutandoDiagnostico) {
            ejecutandoDiagnostico = true
            val js = SenecaWebAssistantHelper.generarScriptDiagnostico(
                filas = filasVolcado,
                actividadNombre = act.nombre,
                criterioSeleccionado = criterioSeleccionado,
                criteriosActividad = criteriosActividad,
                columnaIndice = columnaIndice
            )
            wv.evaluateJavascript(js) { raw ->
                ejecutandoDiagnostico = false
                val diag = SenecaWebAssistantHelper.parsearDiagnostico(raw)
                diagnosticoResultado = diag
                if (diag.columnasDetectadas.isNotEmpty()) {
                    columnasDetectadas = diag.columnasDetectadas
                }
                if (diag.modoPantalla != SenecaWebAssistantHelper.MODO_NO_DETECTADO) {
                    escaneoPantalla = SenecaEscaneoPantalla(
                        modoPantalla = diag.modoPantalla,
                        columnas = diag.columnasDetectadas.ifEmpty { columnasDetectadas },
                        alumnosEnTabla = diag.rowsMatchedStudents,
                        alumnoDetectadoEnFicha = diag.alumnoDetectadoEnFicha,
                        puedeAvanzarEnFicha = diag.puedeAvanzarEnFicha
                    )
                }
                mostrarDiagnosticoDialog = true
            }
        }
    }

    DisposableEffect(Unit) {
        onDispose {
            try {
                CookieManager.getInstance().flush()
            } catch (_: Exception) {
            }
            popupWebView?.destroy()
            popupWebView = null
            SenecaWebViewSession.release(webViewRef)
            webViewRef = null
        }
    }

    BackHandler {
        val popup = popupWebView
        val wv = webViewRef
        when {
            popup != null && popup.canGoBack() -> popup.goBack()
            popup != null -> {
                popup.destroy()
                popupWebView = null
                popupUrlTexto = ""
            }
            wv != null && wv.canGoBack() -> wv.goBack()
            else -> onDismiss()
        }
    }

    Surface(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
            .windowInsetsPadding(WindowInsets.safeDrawing)
            .imePadding(),
        color = MaterialTheme.colorScheme.background
    ) {
        Column(modifier = Modifier.fillMaxSize()) {
            // --- 1. CABECERA DEL ASISTENTE ---
            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                tonalElevation = 2.dp
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        imageVector = Icons.Default.Language,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(22.dp)
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Asistente Web de Séneca",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onPrimaryContainer,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        val sdaHeader = if (unidadSda == "GLOBAL") {
                            "Registro Global (Criterios)"
                        } else {
                            unidadSda.replace("SA", "SdA ")
                        }
                        Text(
                            text = "$sdaHeader · $area · ${grupo.ifBlank { "Grupo" }}",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.8f),
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    IconButton(
                        onClick = { panelControlesAbierto = !panelControlesAbierto },
                        modifier = Modifier.testTag("btn_toggle_panel_seneca")
                    ) {
                        Icon(
                            imageVector = if (panelControlesAbierto) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                            contentDescription = if (panelControlesAbierto) "Ocultar opciones" else "Mostrar opciones"
                        )
                    }
                    IconButton(
                        onClick = onDismiss,
                        modifier = Modifier.testTag("btn_cerrar_asistente_seneca")
                    ) {
                        Icon(
                            imageVector = Icons.Default.Close,
                            contentDescription = "Cerrar asistente de Séneca"
                        )
                    }
                }
            }

            // --- 2. PANEL PLEGABLE DE CONFIGURACIÓN DE VOLCADO ---
            AnimatedVisibility(visible = panelControlesAbierto) {
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 12.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        if (actividades.isEmpty()) {
                            Text(
                                text = if (unidadSda == "GLOBAL") {
                                    "No hay criterios evaluables cargados para esta área."
                                } else {
                                    "No hay actividades creadas en esta SdA todavía. Crea una actividad y califica al alumnado antes de volcar en Séneca."
                                },
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.error
                            )
                        } else {
                            // Selectores Actividad + Criterio
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                ExposedDropdownMenuBox(
                                    expanded = expandedActividad,
                                    onExpandedChange = { expandedActividad = it },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    OutlinedTextField(
                                        value = actividadActual?.nombre ?: "",
                                        onValueChange = {},
                                        readOnly = true,
                                        label = { Text("Actividad") },
                                        trailingIcon = {
                                            ExposedDropdownMenuDefaults.TrailingIcon(expanded = expandedActividad)
                                        },
                                        singleLine = true,
                                        textStyle = MaterialTheme.typography.bodySmall,
                                        modifier = Modifier
                                            .menuAnchor()
                                            .fillMaxWidth()
                                    )
                                    ExposedDropdownMenu(
                                        expanded = expandedActividad,
                                        onDismissRequest = { expandedActividad = false }
                                    ) {
                                        actividades.forEach { act ->
                                            DropdownMenuItem(
                                                text = { Text(act.nombre) },
                                                onClick = {
                                                    actividadSeleccionadaId = act.id
                                                    expandedActividad = false
                                                }
                                            )
                                        }
                                    }
                                }

                                ExposedDropdownMenuBox(
                                    expanded = expandedCriterio,
                                    onExpandedChange = { expandedCriterio = it },
                                    modifier = Modifier.weight(1f)
                                ) {
                                    val labelCriterio = if (criterioSeleccionado == SenecaWebAssistantHelper.CRITERIO_TODOS) {
                                        "Todos (${criteriosActividad.size})"
                                    } else {
                                        criterioSeleccionado
                                    }
                                    OutlinedTextField(
                                        value = labelCriterio,
                                        onValueChange = {},
                                        readOnly = true,
                                        label = { Text("Criterio") },
                                        trailingIcon = {
                                            ExposedDropdownMenuDefaults.TrailingIcon(expanded = expandedCriterio)
                                        },
                                        singleLine = true,
                                        textStyle = MaterialTheme.typography.bodySmall,
                                        modifier = Modifier
                                            .menuAnchor()
                                            .fillMaxWidth()
                                    )
                                    ExposedDropdownMenu(
                                        expanded = expandedCriterio,
                                        onDismissRequest = { expandedCriterio = false }
                                    ) {
                                        criteriosActividad.forEach { cod ->
                                            val desc = critDescMap[cod].orEmpty()
                                            val cnt = conteosPorCriterio[cod] ?: 0
                                            val tituloItem = if (unidadSda == "GLOBAL") "$cod ($cnt notas)" else cod
                                            DropdownMenuItem(
                                                text = {
                                                    Column {
                                                        Text(tituloItem, fontWeight = FontWeight.Bold)
                                                        if (desc.isNotBlank()) {
                                                            Text(
                                                                text = desc,
                                                                style = MaterialTheme.typography.labelSmall,
                                                                maxLines = 2,
                                                                overflow = TextOverflow.Ellipsis
                                                            )
                                                        }
                                                    }
                                                },
                                                onClick = {
                                                    criterioSeleccionado = cod
                                                    expandedCriterio = false
                                                }
                                            )
                                        }
                                        if (criteriosActividad.size > 1) {
                                            HorizontalDivider()
                                            DropdownMenuItem(
                                                text = {
                                                    Text(
                                                        "Todos los criterios (por columnas)",
                                                        fontWeight = FontWeight.SemiBold
                                                    )
                                                },
                                                onClick = {
                                                    criterioSeleccionado = SenecaWebAssistantHelper.CRITERIO_TODOS
                                                    expandedCriterio = false
                                                }
                                            )
                                        }
                                    }
                                }
                            }

                            // Formato numérico
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .horizontalScroll(rememberScrollState()),
                                horizontalArrangement = Arrangement.spacedBy(6.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = "Formato:",
                                    style = MaterialTheme.typography.labelSmall,
                                    fontWeight = FontWeight.Bold
                                )
                                FormatoNotaSeneca.entries.forEach { fmt ->
                                    FilterChip(
                                        selected = formatoSeleccionado == fmt,
                                        onClick = { formatoSeleccionado = fmt },
                                        label = { Text(fmt.etiqueta, style = MaterialTheme.typography.labelSmall) }
                                    )
                                }
                            }

                            // Selector dinámico de columna/actividad real detectada en Séneca
                            run {
                                val colSeleccionadaObj = columnasDetectadas.firstOrNull { it.indice == columnaIndice }
                                val colSugeridaObj = columnasDetectadas.firstOrNull { it.coincideSugerido }
                                val esTodosCriterios = criterioSeleccionado == SenecaWebAssistantHelper.CRITERIO_TODOS
                                val etiquetaColumnaActual = when {
                                    columnaIndice <= 0 -> if (colSugeridaObj != null) {
                                        "Auto (★ ${colSugeridaObj.indice}. ${colSugeridaObj.titulo})"
                                    } else {
                                        "Auto (por cabecera o única)"
                                    }
                                    colSeleccionadaObj != null -> "${colSeleccionadaObj.indice}. ${colSeleccionadaObj.titulo}"
                                    else -> "Columna $columnaIndice"
                                }
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    ExposedDropdownMenuBox(
                                        expanded = expandedColumna,
                                        onExpandedChange = { expandedColumna = it },
                                        modifier = Modifier
                                            .weight(1f)
                                            .testTag("selector_columna_seneca")
                                    ) {
                                        OutlinedTextField(
                                            value = etiquetaColumnaActual,
                                            onValueChange = {},
                                            readOnly = true,
                                            label = {
                                                Text(
                                                    when {
                                                        columnasDetectadas.isNotEmpty() && esTodosCriterios ->
                                                            "Actividad/columna en Séneca (${columnasDetectadas.size} detectadas)"
                                                        columnasDetectadas.isNotEmpty() ->
                                                            "Columna en Séneca (${columnasDetectadas.size} detectadas)"
                                                        esTodosCriterios ->
                                                            "Actividad/columna destino en Séneca"
                                                        else ->
                                                            "Columna destino en Séneca"
                                                    }
                                                )
                                            },
                                            trailingIcon = {
                                                ExposedDropdownMenuDefaults.TrailingIcon(expanded = expandedColumna)
                                            },
                                            singleLine = true,
                                            textStyle = MaterialTheme.typography.bodySmall,
                                            modifier = Modifier
                                                .menuAnchor()
                                                .fillMaxWidth()
                                        )
                                        ExposedDropdownMenu(
                                            expanded = expandedColumna,
                                            onDismissRequest = { expandedColumna = false }
                                        ) {
                                            DropdownMenuItem(
                                                text = {
                                                    Text(
                                                        "Auto (por cabecera o única)",
                                                        fontWeight = FontWeight.SemiBold
                                                    )
                                                },
                                                onClick = {
                                                    columnaIndice = 0
                                                    expandedColumna = false
                                                }
                                            )
                                            if (columnasDetectadas.isNotEmpty()) {
                                                HorizontalDivider()
                                                columnasDetectadas.forEach { col ->
                                                    val tipoLabel = when (col.tipo) {
                                                        "EDITABLE_ABIERTA" -> "Casilla abierta"
                                                        "NAVEGACION" -> "Abre ficha del alumno"
                                                        else -> "Clic para editar"
                                                    }
                                                    val sufijoSug = if (col.coincideSugerido) " · ★ Sugerida" else ""
                                                    DropdownMenuItem(
                                                        text = {
                                                            Column {
                                                                Text(
                                                                    "${col.indice}. ${col.titulo}",
                                                                    fontWeight = if (col.coincideSugerido) FontWeight.Bold else FontWeight.Medium,
                                                                    maxLines = 2,
                                                                    overflow = TextOverflow.Ellipsis
                                                                )
                                                                Text(
                                                                    "$tipoLabel$sufijoSug",
                                                                    style = MaterialTheme.typography.labelSmall,
                                                                    color = if (col.coincideSugerido) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                                                )
                                                            }
                                                        },
                                                        onClick = {
                                                            columnaIndice = col.indice
                                                            expandedColumna = false
                                                        }
                                                    )
                                                }
                                            } else {
                                                HorizontalDivider()
                                                (1..12).forEach { idxFallback ->
                                                    DropdownMenuItem(
                                                        text = { Text("Columna $idxFallback") },
                                                        onClick = {
                                                            columnaIndice = idxFallback
                                                            expandedColumna = false
                                                        }
                                                    )
                                                }
                                            }
                                        }
                                    }
                                    IconButton(
                                        onClick = escanearColumnasPantalla,
                                        enabled = actividadActual != null && webViewRef != null && !escaneandoColumnas && !jobVolcadoActivo,
                                        modifier = Modifier.testTag("btn_detectar_columnas_seneca")
                                    ) {
                                        Icon(
                                            imageVector = Icons.Default.Refresh,
                                            contentDescription = "Detectar columnas de la pantalla actual de Séneca"
                                        )
                                    }
                                }
                                if (esTodosCriterios) {
                                    Text(
                                        text = "En tabla elige la columna de la actividad; en la ficha empareja cada criterio automáticamente.",
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }

                            // Resumen + acciones secundarias (Vista previa / Copiar columna / Diagnóstico)
                            Column(
                                modifier = Modifier.fillMaxWidth(),
                                verticalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                Text(
                                    text = "$conNotaCount / ${filasVolcado.size} alumnos con nota",
                                    style = MaterialTheme.typography.labelMedium,
                                    fontWeight = FontWeight.SemiBold,
                                    color = MaterialTheme.colorScheme.primary
                                )
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .horizontalScroll(rememberScrollState()),
                                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    OutlinedButton(
                                        onClick = { mostrarPreviewDialog = true },
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                        modifier = Modifier
                                            .minimumInteractiveComponentSize()
                                            .height(36.dp)
                                            .testTag("btn_preview_notas_seneca")
                                    ) {
                                        Icon(Icons.Default.Visibility, contentDescription = null, modifier = Modifier.size(15.dp))
                                        Spacer(modifier = Modifier.width(4.dp))
                                        Text("Ver", style = MaterialTheme.typography.labelSmall)
                                    }
                                    OutlinedButton(
                                        onClick = {
                                            val txt = SenecaWebAssistantHelper.construirTextoColumnaCriterio(
                                                filas = filasVolcado,
                                                criterioSeleccionado = criterioSeleccionado,
                                                criteriosActividad = criteriosActividad
                                            )
                                            copiarAlPortapapeles(context, "Notas Séneca", txt)
                                            onMensaje("Columna de notas copiada al portapapeles")
                                        },
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                        modifier = Modifier
                                            .minimumInteractiveComponentSize()
                                            .height(36.dp)
                                            .testTag("btn_copiar_columna_seneca")
                                    ) {
                                        Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(15.dp))
                                        Spacer(modifier = Modifier.width(4.dp))
                                        Text("Columna", style = MaterialTheme.typography.labelSmall)
                                    }
                                    OutlinedButton(
                                        onClick = ejecutarDiagnostico,
                                        enabled = actividadActual != null && webViewRef != null && !ejecutandoDiagnostico && !jobVolcadoActivo,
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                        modifier = Modifier
                                            .minimumInteractiveComponentSize()
                                            .height(36.dp)
                                            .testTag("btn_diagnostico_seneca")
                                    ) {
                                        Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(15.dp))
                                        Spacer(modifier = Modifier.width(4.dp))
                                        Text("Diagnóstico", style = MaterialTheme.typography.labelSmall)
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // --- 3. BARRA DE NAVEGACIÓN DEL NAVEGADOR ---
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 6.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(2.dp)
            ) {
                IconButton(
                    onClick = {
                        focusManager.clearFocus()
                        webViewRef?.goBack()
                    },
                    enabled = canGoBack,
                    modifier = Modifier.size(34.dp)
                ) {
                    Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Atrás", modifier = Modifier.size(18.dp))
                }
                IconButton(
                    onClick = {
                        focusManager.clearFocus()
                        webViewRef?.goForward()
                    },
                    enabled = canGoForward,
                    modifier = Modifier.size(34.dp)
                ) {
                    Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = "Adelante", modifier = Modifier.size(18.dp))
                }
                IconButton(
                    onClick = {
                        focusManager.clearFocus()
                        errorCargaWeb = null
                        webViewRef?.reload()
                    },
                    modifier = Modifier.size(34.dp)
                ) {
                    Icon(Icons.Default.Refresh, contentDescription = "Recargar", modifier = Modifier.size(18.dp))
                }
                IconButton(
                    onClick = {
                        focusManager.clearFocus()
                        errorCargaWeb = null
                        urlTexto = SenecaWebAssistantHelper.URL_SENECA_PORTAL
                        webViewRef?.loadUrl(SenecaWebAssistantHelper.URL_SENECA_PORTAL)
                    },
                    modifier = Modifier.size(34.dp)
                ) {
                    Icon(Icons.Default.Home, contentDescription = "Inicio Séneca", modifier = Modifier.size(18.dp))
                }
                OutlinedTextField(
                    value = urlTexto,
                    onValueChange = { urlTexto = it },
                    singleLine = true,
                    textStyle = MaterialTheme.typography.labelSmall,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Go),
                    keyboardActions = KeyboardActions(
                        onGo = {
                            focusManager.clearFocus()
                            errorCargaWeb = null
                            val destino = normalizarUrl(urlTexto)
                            urlTexto = destino
                            webViewRef?.loadUrl(destino)
                        }
                    ),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 42.dp)
                )
                IconButton(
                    onClick = {
                        val nuevoModo = !modoEscritorio
                        modoEscritorio = nuevoModo
                        webViewRef?.let { wv ->
                            configurarUserAgentWebView(wv, nuevoModo)
                            wv.reload()
                        }
                        onMensaje(if (nuevoModo) "Modo Escritorio activado" else "Modo Móvil activado")
                    },
                    modifier = Modifier
                        .size(34.dp)
                        .testTag("btn_modo_escritorio_seneca")
                ) {
                    Icon(
                        imageVector = if (modoEscritorio) Icons.Default.DesktopWindows else Icons.Default.PhoneAndroid,
                        contentDescription = if (modoEscritorio) "Cambiar a modo móvil" else "Cambiar a modo escritorio",
                        tint = if (modoEscritorio) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(18.dp)
                    )
                }
                IconButton(
                    onClick = {
                        focusManager.clearFocus()
                        limpiarSesionYRecargar(
                            webView = webViewRef,
                            onReset = {
                                popupWebView?.destroy()
                                popupWebView = null
                                popupUrlTexto = ""
                                errorCargaWeb = null
                                urlTexto = SenecaWebAssistantHelper.URL_SENECA_PORTAL
                                SenecaWebViewSession.reset()
                                webViewRef = null
                                webViewSeed++
                            }
                        )
                        onMensaje("Sesión y cookies limpiadas. Vuelve a iniciar sesión.")
                    },
                    modifier = Modifier
                        .size(34.dp)
                        .testTag("btn_limpiar_cookies_seneca")
                ) {
                    Icon(
                        imageVector = Icons.Default.DeleteSweep,
                        contentDescription = "Limpiar sesión y cookies de Séneca",
                        modifier = Modifier.size(18.dp)
                    )
                }
                IconButton(
                    onClick = {
                        val destino = normalizarUrl(urlTexto)
                        abrirEnNavegadorExterno(context, destino)
                    },
                    modifier = Modifier
                        .size(34.dp)
                        .testTag("btn_abrir_externo_seneca")
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Filled.OpenInNew,
                        contentDescription = "Abrir en navegador externo",
                        modifier = Modifier.size(18.dp)
                    )
                }
            }

            if (progressCarga in 1..99) {
                LinearProgressIndicator(
                    progress = { progressCarga / 100f },
                    modifier = Modifier.fillMaxWidth()
                )
            }

            // Banner si falla la carga de la página en lugar de dejar pantalla blanca
            errorCargaWeb?.let { msgErr ->
                Surface(
                    color = MaterialTheme.colorScheme.errorContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 12.dp, vertical = 6.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(
                                Icons.Default.Warning,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onErrorContainer,
                                modifier = Modifier.size(16.dp)
                            )
                            Spacer(modifier = Modifier.width(6.dp))
                            Text(
                                text = msgErr,
                                style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.onErrorContainer,
                                modifier = Modifier.weight(1f)
                            )
                        }
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            TextButton(onClick = {
                                errorCargaWeb = null
                                webViewRef?.reload()
                            }) {
                                Text("Reintentar")
                            }
                            TextButton(onClick = {
                                limpiarSesionYRecargar(
                                    webView = webViewRef,
                                    onReset = {
                                        popupWebView?.destroy()
                                        popupWebView = null
                                        popupUrlTexto = ""
                                        errorCargaWeb = null
                                        urlTexto = SenecaWebAssistantHelper.URL_SENECA_PORTAL
                                        SenecaWebViewSession.reset()
                                        webViewRef = null
                                        webViewSeed++
                                    }
                                )
                            }) {
                                Text("Limpiar sesión")
                            }
                            TextButton(onClick = {
                                abrirEnNavegadorExterno(context, normalizarUrl(urlTexto))
                            }) {
                                Text("Abrir en Chrome")
                            }
                        }
                    }
                }
            }

            // --- 4. WEBVIEW INTEGRADO DE SÉNECA + CAPA DE POPUPS 2FA ---
            Box(
                modifier = Modifier
                    .weight(1f)
                    .fillMaxWidth()
            ) {
                key(webViewSeed) {
                    SenecaEmbeddedWebView(
                        initialUrl = SenecaWebAssistantHelper.URL_SENECA_PORTAL,
                        modoEscritorio = modoEscritorio,
                        onWebViewCreated = { webViewRef = it },
                        onWebViewTouched = { focusManager.clearFocus() },
                        onUrlChanged = { nuevaUrl ->
                            urlTexto = nuevaUrl
                            canGoBack = webViewRef?.canGoBack() == true
                            canGoForward = webViewRef?.canGoForward() == true
                        },
                        onPageFinished = {
                            latestEscanearColumnas()
                        },
                        onProgressChanged = { progressCarga = it },
                        onErrorCarga = { err -> errorCargaWeb = err },
                        onClearError = { errorCargaWeb = null },
                        onPopupRequested = { child, initialPopupUrl ->
                            popupWebView?.destroy()
                            popupWebView = child
                            popupUrlTexto = initialPopupUrl
                        },
                        onPopupUrlChanged = { nuevaPopupUrl ->
                            popupUrlTexto = nuevaPopupUrl
                        },
                        onPopupClosed = {
                            popupWebView?.destroy()
                            popupWebView = null
                            popupUrlTexto = ""
                        },
                        onRenderCrash = {
                            SenecaWebViewSession.reset()
                            webViewRef = null
                            errorCargaWeb = "El visor web se reinició por un error de memoria o renderizado."
                            webViewSeed++
                        },
                        onJsDialog = { jsDialogState = it }
                    )
                }

                popupWebView?.let { childWv ->
                    LaunchedEffect(childWv) {
                        focusManager.clearFocus()
                        childWv.requestFocus()
                    }
                    Surface(
                        modifier = Modifier.fillMaxSize(),
                        color = MaterialTheme.colorScheme.background
                    ) {
                        Column(modifier = Modifier.fillMaxSize()) {
                            Surface(color = MaterialTheme.colorScheme.secondaryContainer) {
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(horizontal = 8.dp, vertical = 4.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    IconButton(
                                        onClick = { if (childWv.canGoBack()) childWv.goBack() },
                                        enabled = childWv.canGoBack(),
                                        modifier = Modifier.size(32.dp)
                                    ) {
                                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Atrás popup", modifier = Modifier.size(16.dp))
                                    }
                                    IconButton(
                                        onClick = { childWv.reload() },
                                        modifier = Modifier.size(32.dp)
                                    ) {
                                        Icon(Icons.Default.Refresh, contentDescription = "Recargar popup", modifier = Modifier.size(16.dp))
                                    }
                                    Column(modifier = Modifier.weight(1f)) {
                                        Text(
                                            text = "Verificación / Ventana de Séneca",
                                            style = MaterialTheme.typography.labelMedium,
                                            fontWeight = FontWeight.Bold,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                        if (popupUrlTexto.isNotBlank()) {
                                            Text(
                                                text = popupUrlTexto,
                                                style = MaterialTheme.typography.labelSmall,
                                                maxLines = 1,
                                                overflow = TextOverflow.Ellipsis
                                            )
                                        }
                                    }
                                    TextButton(onClick = {
                                        childWv.destroy()
                                        popupWebView = null
                                        popupUrlTexto = ""
                                    }) {
                                        Text("Cerrar")
                                    }
                                }
                            }
                            key(childWv) {
                                AndroidView(
                                    modifier = Modifier
                                        .weight(1f)
                                        .fillMaxWidth(),
                                    factory = { childWv }
                                )
                            }
                        }
                    }
                }
            }

            // --- 5. PROGRESO, GUÍA DE FICHA INDIVIDUAL O BANNER DE RESULTADO ---
            if (jobVolcadoActivo) {
                Surface(
                    color = MaterialTheme.colorScheme.primaryContainer,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 12.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        Text(
                            text = progresoVolcadoTexto.ifBlank { "Activando celdas y volcando notas en Séneca..." },
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onPrimaryContainer
                        )
                        LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                    }
                }
            } else {
                val modoActual = escaneoPantalla?.modoPantalla ?: resultadoVolcado?.modoPantalla ?: SenecaWebAssistantHelper.MODO_NO_DETECTADO
                if (modoActual == SenecaWebAssistantHelper.MODO_NAVEGACION_ALUMNO && filasConNota.isNotEmpty()) {
                    val safeIdx = alumnoGuiaIdx.coerceIn(0, filasConNota.lastIndex)
                    val filaGuia = filasConNota[safeIdx]
                    val notaGuia = if (criterioSeleccionado == SenecaWebAssistantHelper.CRITERIO_TODOS) {
                        criteriosActividad.mapNotNull { filaGuia.notasPorCriterio[it] }.firstOrNull() ?: "—"
                    } else {
                        filaGuia.notasPorCriterio[criterioSeleccionado] ?: "—"
                    }
                    Surface(
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 10.dp, vertical = 6.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            IconButton(
                                onClick = {
                                    alumnoGuiaIdx = if (safeIdx > 0) safeIdx - 1 else filasConNota.lastIndex
                                }
                            ) {
                                Icon(
                                    imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                                    contentDescription = "Alumno anterior",
                                    tint = MaterialTheme.colorScheme.onSecondaryContainer,
                                    modifier = Modifier.size(18.dp)
                                )
                            }
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = "Modo ficha · ${safeIdx + 1}/${filasConNota.size}: ${filaGuia.nombreSeneca}",
                                    style = MaterialTheme.typography.labelSmall,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.onSecondaryContainer,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                                Text(
                                    text = "Nota lista: $notaGuia · Pulsa para abrir su ficha en Séneca",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSecondaryContainer.copy(alpha = 0.85f),
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            IconButton(
                                onClick = {
                                    alumnoGuiaIdx = if (safeIdx < filasConNota.lastIndex) safeIdx + 1 else 0
                                }
                            ) {
                                Icon(
                                    imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                                    contentDescription = "Siguiente alumno",
                                    tint = MaterialTheme.colorScheme.onSecondaryContainer,
                                    modifier = Modifier.size(18.dp)
                                )
                            }
                            Button(
                                onClick = {
                                    val act = actividadActual ?: return@Button
                                    val wv = webViewRef ?: return@Button
                                    val jsOpen = SenecaWebAssistantHelper.generarScriptAbrirAlumno(
                                        filas = filasVolcado,
                                        actividadNombre = act.nombre,
                                        criterioSeleccionado = criterioSeleccionado,
                                        criteriosActividad = criteriosActividad,
                                        columnaIndice = columnaIndice,
                                        nombreAlumnoObjetivo = filaGuia.nombreSeneca
                                    )
                                    wv.evaluateJavascript(jsOpen) { rawOpen ->
                                        try {
                                            var cleaned = rawOpen.trim()
                                            if (cleaned.startsWith("\"") && cleaned.endsWith("\"")) {
                                                cleaned = org.json.JSONTokener(cleaned).nextValue().toString()
                                            }
                                            val json = JSONObject(cleaned)
                                            if (json.optBoolean("ok", false)) {
                                                if (safeIdx < filasConNota.lastIndex) {
                                                    alumnoGuiaIdx = safeIdx + 1
                                                }
                                                onMensaje("Abriendo ficha de ${filaGuia.nombreSeneca}")
                                                wv.postDelayed({ latestEscanearColumnas() }, 700L)
                                            } else {
                                                val err = json.optString("mensajeError", "Selecciona arriba la columna exacta.")
                                                resultadoVolcado = SenecaVolcadoResultado(
                                                    ok = false,
                                                    modoPantalla = SenecaWebAssistantHelper.MODO_NAVEGACION_ALUMNO,
                                                    mensajeError = err
                                                )
                                            }
                                        } catch (_: Exception) {
                                        }
                                    }
                                },
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                modifier = Modifier
                                    .minimumInteractiveComponentSize()
                                    .heightIn(min = 48.dp)
                                    .testTag("btn_abrir_alumno_seneca")
                            ) {
                                Text("Abrir", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Bold)
                            }
                        }
                    }
                } else if (modoActual == SenecaWebAssistantHelper.MODO_FICHA_ALUMNO) {
                    val alumnoFicha = escaneoPantalla?.alumnoDetectadoEnFicha ?: resultadoVolcado?.alumnoDetectadoEnFicha
                    val puedeAvanzar = escaneoPantalla?.puedeAvanzarEnFicha
                        ?: resultadoVolcado?.puedeAvanzarEnFicha
                        ?: false
                    Surface(
                        color = MaterialTheme.colorScheme.secondaryContainer,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 12.dp, vertical = 6.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = "Ficha abierta: ${alumnoFicha ?: "Alumno actual"}",
                                        style = MaterialTheme.typography.labelSmall,
                                        fontWeight = FontWeight.Bold,
                                        color = MaterialTheme.colorScheme.onSecondaryContainer,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                    Text(
                                        text = if (puedeAvanzar) {
                                            "Recorre la clase o avanza manualmente al siguiente alumno"
                                        } else {
                                            "No hay botón '>' activo para avanzar al siguiente"
                                        },
                                        style = MaterialTheme.typography.labelSmall,
                                        color = MaterialTheme.colorScheme.onSecondaryContainer.copy(alpha = 0.85f),
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                }
                                Button(
                                    onClick = {
                                        val act = actividadActual ?: return@Button
                                        val wv = webViewRef ?: return@Button
                                        resultadoVolcado = null
                                        val jsNext = SenecaWebAssistantHelper.generarScriptSiguienteYVolcar(
                                            filas = filasVolcado,
                                            actividadNombre = act.nombre,
                                            criterioSeleccionado = criterioSeleccionado,
                                            criteriosActividad = criteriosActividad,
                                            columnaIndice = columnaIndice,
                                            mostrarToastEnPagina = false
                                        )
                                        wv.evaluateJavascript(jsNext) { raw ->
                                            val jobState = SenecaWebAssistantHelper.parsearEstadoJobVolcado(raw)
                                            if (jobState != null && !jobState.done) {
                                                progresoVolcadoTexto = jobState.progressText
                                                jobVolcadoActivo = true
                                            } else {
                                                jobVolcadoActivo = false
                                                progresoVolcadoTexto = ""
                                                val parsedRes = jobState?.result
                                                    ?: SenecaWebAssistantHelper.parsearResultadoVolcado(raw)
                                                resultadoVolcado = parsedRes
                                                if (parsedRes.modoPantalla != SenecaWebAssistantHelper.MODO_NO_DETECTADO) {
                                                    escaneoPantalla = SenecaEscaneoPantalla(
                                                        modoPantalla = parsedRes.modoPantalla,
                                                        columnas = parsedRes.columnasDetectadas.ifEmpty { columnasDetectadas },
                                                        alumnosEnTabla = parsedRes.filasTablaDetectadas,
                                                        alumnoDetectadoEnFicha = parsedRes.alumnoDetectadoEnFicha,
                                                        puedeAvanzarEnFicha = parsedRes.puedeAvanzarEnFicha
                                                    )
                                                }
                                            }
                                        }
                                    },
                                    enabled = puedeAvanzar && actividadActual != null && conNotaCount > 0 && !jobVolcadoActivo,
                                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
                                    modifier = Modifier
                                        .minimumInteractiveComponentSize()
                                        .heightIn(min = 48.dp)
                                        .testTag("btn_siguiente_modal_seneca")
                                ) {
                                    Text(
                                        text = "Siguiente y volcar",
                                        style = MaterialTheme.typography.labelSmall,
                                        fontWeight = FontWeight.Bold,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                    Spacer(modifier = Modifier.width(4.dp))
                                    Icon(
                                        imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                                        contentDescription = null,
                                        modifier = Modifier.size(16.dp)
                                    )
                                }
                            }
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween
                            ) {
                                Text(
                                    text = "Pulsa «Guardar y continuar» y «Salir» en el último alumno.",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSecondaryContainer,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis,
                                    modifier = Modifier.weight(1f)
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Button(
                                    onClick = lanzarAutoVolcadoModal,
                                    enabled = actividadActual != null && conNotaCount > 0 && !jobVolcadoActivo,
                                    colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
                                    modifier = Modifier
                                        .minimumInteractiveComponentSize()
                                        .heightIn(min = 48.dp)
                                        .testTag("btn_autovolcar_ficha_seneca")
                                ) {
                                    Icon(
                                        imageVector = Icons.Default.Upload,
                                        contentDescription = null,
                                        modifier = Modifier.size(16.dp)
                                    )
                                    Spacer(modifier = Modifier.width(4.dp))
                                    Text(
                                        text = "Auto-volcar todos",
                                        style = MaterialTheme.typography.labelSmall,
                                        fontWeight = FontWeight.Bold,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                }
                            }
                        }
                    }
                }
                resultadoVolcado?.let { res ->
                    val mostrarAvisoTick = res.requiereConfirmacionTick && res.rellenados > 0
                    val esExito = res.ok && !res.multiplesColumnas && res.noEncontrados.isEmpty() && !mostrarAvisoTick
                    val bgColor = when {
                        mostrarAvisoTick -> MaterialTheme.colorScheme.tertiaryContainer
                        esExito -> MaterialTheme.colorScheme.primaryContainer
                        res.rellenados > 0 || res.modoPantalla == SenecaWebAssistantHelper.MODO_NAVEGACION_ALUMNO -> MaterialTheme.colorScheme.tertiaryContainer
                        else -> MaterialTheme.colorScheme.errorContainer
                    }
                    val fgColor = when {
                        mostrarAvisoTick -> MaterialTheme.colorScheme.onTertiaryContainer
                        esExito -> MaterialTheme.colorScheme.onPrimaryContainer
                        res.rellenados > 0 || res.modoPantalla == SenecaWebAssistantHelper.MODO_NAVEGACION_ALUMNO -> MaterialTheme.colorScheme.onTertiaryContainer
                        else -> MaterialTheme.colorScheme.onErrorContainer
                    }
                    Surface(
                        color = bgColor,
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = 12.dp, vertical = 8.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                imageVector = if (esExito) Icons.Default.CheckCircle else Icons.Default.Warning,
                                contentDescription = null,
                                tint = fgColor,
                                modifier = Modifier.size(18.dp)
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            val clicadasTxt = if (res.celdasActivadas > 0) {
                                " (${res.celdasActivadas} clicadas)"
                            } else {
                                ""
                            }
                            val omitidosTxt = if (res.sinNotaLocal > 0) {
                                " (${res.sinNotaLocal} sin nota local)"
                            } else {
                                ""
                            }
                            val textoRes = when {
                                res.mensajeError != null -> res.mensajeError
                                res.esLoteFichas && res.requiereConfirmacionTick && res.guardadoModalPulsado && res.salirModalPulsado ->
                                    "${res.rellenados}/${res.filasTablaDetectadas} fichas volcadas$omitidosTxt. Se pulsó «Guardar y continuar» y «Salir» en el último alumno. IMPORTANTE: pulsa el botón del tick (✓) arriba a la derecha en la pantalla de alumnos y actividades o no se guardarán las notas."
                                res.esLoteFichas && res.requiereConfirmacionTick && res.guardadoModalPulsado ->
                                    "${res.rellenados}/${res.filasTablaDetectadas} fichas volcadas$omitidosTxt y «Guardar y continuar» pulsado en el último alumno. IMPORTANTE: sal de la ficha si sigue abierta y pulsa el botón del tick (✓) arriba a la derecha o no se guardarán las notas."
                                res.esLoteFichas && res.requiereConfirmacionTick ->
                                    "${res.rellenados}/${res.filasTablaDetectadas} fichas volcadas$omitidosTxt. IMPORTANTE: pulsa «Guardar y continuar» y «Salir» en el último alumno, y después el tick (✓) arriba a la derecha o no se guardarán las notas."
                                res.esLoteFichas && res.ok ->
                                    "${res.rellenados}/${res.filasTablaDetectadas} fichas rellenadas$omitidosTxt. Revisa las notas, sal de la ficha y pulsa el tick (✓) arriba a la derecha."
                                res.modoPantalla == SenecaWebAssistantHelper.MODO_FICHA_ALUMNO && res.ok ->
                                    if (res.puedeAvanzarEnFicha) {
                                        "Ficha de ${res.alumnoDetectadoEnFicha ?: "alumno"} rellenada (${res.notaEnFicha ?: ""}). Pulsa 'Siguiente y volcar' o 'Auto-volcar todos'."
                                    } else {
                                        "Ficha de ${res.alumnoDetectadoEnFicha ?: "alumno"} rellenada (${res.notaEnFicha ?: ""}). Sal de la ficha y pulsa el tick (✓) arriba a la derecha para guardar."
                                    }
                                res.modoPantalla == SenecaWebAssistantHelper.MODO_NAVEGACION_ALUMNO ->
                                    "Esta tabla abre la ficha del alumno al pulsar. Elige columna arriba y usa 'Abrir', o entra en una ficha y pulsa Volcar."
                                res.multiplesColumnas ->
                                    "Detectadas ${res.maxColumnasDetectadas} columnas en la tabla. Selecciona el nombre de la columna arriba y vuelve a volcar."
                                res.filasTablaDetectadas == 0 ->
                                    "No se detectó tabla de notas editable ni celdas clicables en esta pantalla. Pulsa Diagnóstico para ver qué detecta."
                                res.noEncontrados.isNotEmpty() ->
                                    "${res.rellenados}/${res.totalConNota} rellenados$clicadasTxt · ${res.noEncontrados.size} sin coincidencia."
                                else ->
                                    "${res.rellenados}/${res.totalConNota} notas volcadas en verde$clicadasTxt. Revisa la tabla y pulsa Guardar en Séneca."
                            }
                            Text(
                                text = textoRes,
                                style = MaterialTheme.typography.labelSmall,
                                fontWeight = if (mostrarAvisoTick) FontWeight.SemiBold else FontWeight.Normal,
                                color = fgColor,
                                modifier = Modifier.weight(1f)
                            )
                            if (res.noEncontrados.isNotEmpty()) {
                                TextButton(onClick = { mostrarNoEncontradosDialog = true }) {
                                    Text("Ver lista")
                                }
                            }
                            if (res.filasTablaDetectadas == 0 || !res.ok || res.mensajeError != null) {
                                TextButton(onClick = ejecutarDiagnostico) {
                                    Text("Diagnóstico")
                                }
                            }
                        }
                    }
                }
            }

            // --- 6. BARRA INFERIOR FIJA CON BOTÓN PRINCIPAL DE VOLCADO ---
            Surface(
                tonalElevation = 4.dp,
                shadowElevation = 6.dp,
                modifier = Modifier.fillMaxWidth()
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (jobVolcadoActivo) {
                        Button(
                            onClick = {
                                webViewRef?.evaluateJavascript(SenecaWebAssistantHelper.generarScriptCancelarVolcado(), null)
                                jobVolcadoActivo = false
                                progresoVolcadoTexto = ""
                                onMensaje("Volcado cancelado. Ya puedes volver a volcar.")
                            },
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp)
                                .testTag("btn_cancelar_volcado_seneca")
                        ) {
                            Icon(Icons.Default.Close, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Cancelar volcado", fontWeight = FontWeight.Bold)
                        }
                    } else {
                        Button(
                            onClick = {
                                val act = actividadActual ?: return@Button
                                val wv = webViewRef ?: return@Button
                                resultadoVolcado = null
                                val js = SenecaWebAssistantHelper.generarScriptVolcado(
                                    filas = filasVolcado,
                                    actividadNombre = act.nombre,
                                    criterioSeleccionado = criterioSeleccionado,
                                    criteriosActividad = criteriosActividad,
                                    columnaIndice = columnaIndice,
                                    mostrarToastEnPagina = false
                                )
                                wv.evaluateJavascript(js) { raw ->
                                    val jobState = SenecaWebAssistantHelper.parsearEstadoJobVolcado(raw)
                                    if (jobState != null && !jobState.done) {
                                        progresoVolcadoTexto = jobState.progressText
                                        jobVolcadoActivo = true
                                    } else {
                                        jobVolcadoActivo = false
                                        progresoVolcadoTexto = ""
                                        val parsedRes = jobState?.result
                                            ?: SenecaWebAssistantHelper.parsearResultadoVolcado(raw)
                                        resultadoVolcado = parsedRes
                                        if (parsedRes.columnasDetectadas.isNotEmpty()) {
                                            columnasDetectadas = parsedRes.columnasDetectadas
                                        }
                                        if (parsedRes.modoPantalla != SenecaWebAssistantHelper.MODO_NO_DETECTADO) {
                                            escaneoPantalla = SenecaEscaneoPantalla(
                                                modoPantalla = parsedRes.modoPantalla,
                                                columnas = parsedRes.columnasDetectadas.ifEmpty { columnasDetectadas },
                                                alumnosEnTabla = parsedRes.filasTablaDetectadas,
                                                alumnoDetectadoEnFicha = parsedRes.alumnoDetectadoEnFicha,
                                                puedeAvanzarEnFicha = parsedRes.puedeAvanzarEnFicha
                                            )
                                        }
                                    }
                                }
                            },
                            enabled = actividadActual != null && conNotaCount > 0 && !jobVolcadoActivo,
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp)
                                .testTag("btn_volcar_seneca_web")
                        ) {
                            Icon(Icons.Default.Upload, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = "Volcar pantalla",
                                fontWeight = FontWeight.Bold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }

                        Button(
                            onClick = lanzarAutoVolcadoModal,
                            enabled = actividadActual != null && conNotaCount > 0 && !jobVolcadoActivo,
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.secondary),
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp)
                                .testTag("btn_autovolcar_seneca_web")
                        ) {
                            Icon(Icons.Default.Language, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = "Auto-volcar todos",
                                fontWeight = FontWeight.Bold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                }
            }
        }
    }

    // Diálogo de diagnóstico de pantalla Séneca
    if (mostrarDiagnosticoDialog && diagnosticoResultado != null) {
        val diag = diagnosticoResultado!!
        AlertDialog(
            onDismissRequest = { mostrarDiagnosticoDialog = false },
            title = {
                Text(
                    "Diagnóstico de pantalla Séneca",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            },
            text = {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 360.dp)
                        .verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Surface(
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        shape = RoundedCornerShape(8.dp),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Text(
                            text = diag.summaryText.ifBlank { "Sin detalles de diagnóstico." },
                            style = MaterialTheme.typography.labelSmall,
                            fontFamily = FontFamily.Monospace,
                            modifier = Modifier.padding(10.dp)
                        )
                    }
                }
            },
            dismissButton = {
                TextButton(onClick = {
                    copiarAlPortapapeles(context, "Diagnóstico Séneca", diag.summaryText)
                    onMensaje("Diagnóstico copiado al portapapeles")
                }) {
                    Text("Copiar diagnóstico")
                }
            },
            confirmButton = {
                TextButton(onClick = { mostrarDiagnosticoDialog = false }) {
                    Text("Cerrar")
                }
            }
        )
    }

    // Diálogo de vista previa de notas formateadas
    if (mostrarPreviewDialog && actividadActual != null) {
        val critLabel = if (criterioSeleccionado == SenecaWebAssistantHelper.CRITERIO_TODOS) {
            "Todos los criterios"
        } else {
            criterioSeleccionado
        }
        AlertDialog(
            onDismissRequest = { mostrarPreviewDialog = false },
            title = {
                Text(
                    "Notas listas ($critLabel · ${formatoSeleccionado.etiqueta})",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            },
            text = {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 360.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp)
                ) {
                    itemsIndexed(filasVolcado) { idx, fila ->
                        val valorTxt = if (criterioSeleccionado == SenecaWebAssistantHelper.CRITERIO_TODOS) {
                            criteriosActividad.joinToString(" · ") { c ->
                                "$c: ${fila.notasPorCriterio[c] ?: "—"}"
                            }
                        } else {
                            fila.notasPorCriterio[criterioSeleccionado] ?: "—"
                        }
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .background(
                                    if (idx % 2 == 0) MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.25f)
                                    else MaterialTheme.colorScheme.surface,
                                    RoundedCornerShape(6.dp)
                                )
                                .padding(horizontal = 8.dp, vertical = 6.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text(
                                text = "${idx + 1}. ${fila.nombreSeneca}",
                                style = MaterialTheme.typography.bodySmall,
                                modifier = Modifier.weight(1f),
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = valorTxt,
                                style = MaterialTheme.typography.bodySmall,
                                fontWeight = FontWeight.Bold,
                                color = if (valorTxt == "—") MaterialTheme.colorScheme.outline else MaterialTheme.colorScheme.primary
                            )
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { mostrarPreviewDialog = false }) {
                    Text("Cerrar")
                }
            }
        )
    }

    // Diálogo de alumnado sin coincidencia automática
    if (mostrarNoEncontradosDialog && resultadoVolcado != null) {
        val faltantes = resultadoVolcado?.noEncontrados.orEmpty()
        AlertDialog(
            onDismissRequest = { mostrarNoEncontradosDialog = false },
            title = { Text("Alumnado sin coincidencia (${faltantes.size})") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        "Comprueba estos alumnos manualmente en la tabla de Séneca:",
                        style = MaterialTheme.typography.bodySmall
                    )
                    Spacer(modifier = Modifier.height(6.dp))
                    faltantes.forEach { nombre ->
                        Text("• $nombre", style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Medium)
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { mostrarNoEncontradosDialog = false }) {
                    Text("Entendido")
                }
            }
        )
    }

    // Diálogo nativo para alert / confirm / prompt de Séneca (evita bloqueos en 2FA)
    jsDialogState?.let { jsDlg ->
        var promptInput by remember(jsDlg) { mutableStateOf(jsDlg.defaultValue) }
        AlertDialog(
            onDismissRequest = {
                jsDlg.cancel()
                jsDialogState = null
            },
            title = { Text("Aviso de Séneca") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(jsDlg.mensaje, style = MaterialTheme.typography.bodyMedium)
                    if (jsDlg.esPrompt) {
                        OutlinedTextField(
                            value = promptInput,
                            onValueChange = { promptInput = it },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    jsDlg.confirm(promptInput)
                    jsDialogState = null
                }) {
                    Text("Aceptar")
                }
            },
            dismissButton = if (jsDlg.esConfirm || jsDlg.esPrompt) {
                {
                    TextButton(onClick = {
                        jsDlg.cancel()
                        jsDialogState = null
                    }) {
                        Text("Cancelar")
                    }
                }
            } else {
                null
            }
        )
    }
}

private data class SenecaJsDialogState(
    val mensaje: String,
    val esConfirm: Boolean = false,
    val esPrompt: Boolean = false,
    val defaultValue: String = "",
    val onConfirm: (String) -> Unit,
    val onCancel: () -> Unit
) {
    fun confirm(input: String = "") = onConfirm(input)
    fun cancel() = onCancel()
}

@SuppressLint("ClickableViewAccessibility")
private fun crearWebViewConfigurado(
    ctx: Context,
    modoEscritorio: Boolean,
    onWebViewTouched: () -> Unit,
    onUrlChanged: (String) -> Unit,
    onPageFinished: () -> Unit,
    onProgressChanged: (Int) -> Unit,
    onErrorCarga: (String) -> Unit,
    onClearError: () -> Unit,
    onPopupRequested: (WebView, String) -> Unit,
    onPopupUrlChanged: (String) -> Unit,
    onPopupClosed: () -> Unit,
    onRenderCrash: () -> Unit,
    onJsDialog: (SenecaJsDialogState) -> Unit
): WebView {
    return WebView(ctx).apply {
        layoutParams = ViewGroup.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT,
            ViewGroup.LayoutParams.MATCH_PARENT
        )
        isFocusable = true
        isFocusableInTouchMode = true
        setOnTouchListener { v, event ->
            if (event.action == MotionEvent.ACTION_DOWN || event.action == MotionEvent.ACTION_UP) {
                onWebViewTouched()
                if (!v.hasFocus()) {
                    v.requestFocus()
                }
            }
            false
        }
        configurarAjustesBaseWebView(this, modoEscritorio)
        webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                val url = request?.url ?: return false
                val scheme = url.scheme?.lowercase().orEmpty()
                if (scheme != "http" && scheme != "https" && scheme != "about" && scheme != "javascript" && scheme != "blob" && scheme != "data") {
                    try {
                        ctx.startActivity(Intent(Intent.ACTION_VIEW, url))
                    } catch (_: Exception) {
                    }
                    return true
                }
                return false
            }

            override fun onPageStarted(view: WebView?, url: String?, favicon: Bitmap?) {
                onClearError()
                if (!url.isNullOrBlank()) onUrlChanged(url)
            }

            override fun onPageFinished(view: WebView?, url: String?) {
                if (!url.isNullOrBlank()) onUrlChanged(url)
                try {
                    CookieManager.getInstance().flush()
                } catch (_: Exception) {
                }
                onPageFinished()
            }

            override fun onReceivedError(
                view: WebView?,
                request: WebResourceRequest?,
                error: WebResourceError?
            ) {
                if (request?.isForMainFrame == true) {
                    val desc = error?.description?.toString()?.ifBlank { "Error de conexión con Séneca" }
                        ?: "Error de conexión con Séneca"
                    onErrorCarga("No se pudo cargar la página: $desc")
                }
            }

            override fun onReceivedHttpError(
                view: WebView?,
                request: WebResourceRequest?,
                errorResponse: WebResourceResponse?
            ) {
                val code = errorResponse?.statusCode ?: return
                if (request?.isForMainFrame == true && code >= 400) {
                    onErrorCarga("Séneca respondió con código HTTP $code. Puedes reintentar, limpiar sesión o abrir en Chrome.")
                }
            }

            override fun onReceivedSslError(
                view: WebView?,
                handler: SslErrorHandler?,
                error: SslError?
            ) {
                handler?.cancel()
                onErrorCarga("Error de certificado SSL en ${error?.url ?: "Séneca"}. Prueba Limpiar sesión o Abrir en Chrome.")
            }

            override fun onRenderProcessGone(view: WebView?, detail: RenderProcessGoneDetail?): Boolean {
                onRenderCrash()
                return true
            }
        }
        webChromeClient = object : WebChromeClient() {
            override fun onProgressChanged(view: WebView?, newProgress: Int) {
                onProgressChanged(newProgress)
            }

            override fun onCreateWindow(
                view: WebView?,
                isDialog: Boolean,
                isUserGesture: Boolean,
                resultMsg: Message?
            ): Boolean {
                val transport = resultMsg?.obj as? WebView.WebViewTransport ?: return false
                val child = crearWebViewConfigurado(
                    ctx = ctx,
                    modoEscritorio = modoEscritorio,
                    onWebViewTouched = onWebViewTouched,
                    onUrlChanged = onPopupUrlChanged,
                    onPageFinished = {},
                    onProgressChanged = onProgressChanged,
                    onErrorCarga = onErrorCarga,
                    onClearError = onClearError,
                    onPopupRequested = onPopupRequested,
                    onPopupUrlChanged = onPopupUrlChanged,
                    onPopupClosed = onPopupClosed,
                    onRenderCrash = onPopupClosed,
                    onJsDialog = onJsDialog
                )
                transport.webView = child
                resultMsg.sendToTarget()
                onPopupRequested(child, "")
                return true
            }

            override fun onCloseWindow(window: WebView?) {
                onPopupClosed()
            }

            override fun onJsAlert(
                view: WebView?,
                url: String?,
                message: String?,
                result: JsResult?
            ): Boolean {
                if (result == null) return false
                onJsDialog(
                    SenecaJsDialogState(
                        mensaje = message ?: "",
                        onConfirm = { result.confirm() },
                        onCancel = { result.cancel() }
                    )
                )
                return true
            }

            override fun onJsConfirm(
                view: WebView?,
                url: String?,
                message: String?,
                result: JsResult?
            ): Boolean {
                if (result == null) return false
                onJsDialog(
                    SenecaJsDialogState(
                        mensaje = message ?: "",
                        esConfirm = true,
                        onConfirm = { result.confirm() },
                        onCancel = { result.cancel() }
                    )
                )
                return true
            }

            override fun onJsPrompt(
                view: WebView?,
                url: String?,
                message: String?,
                defaultValue: String?,
                result: JsPromptResult?
            ): Boolean {
                if (result == null) return false
                onJsDialog(
                    SenecaJsDialogState(
                        mensaje = message ?: "",
                        esPrompt = true,
                        defaultValue = defaultValue ?: "",
                        onConfirm = { value -> result.confirm(value) },
                        onCancel = { result.cancel() }
                    )
                )
                return true
            }
        }
    }
}

@SuppressLint("SetJavaScriptEnabled")
private fun configurarAjustesBaseWebView(webView: WebView, modoEscritorio: Boolean) {
    webView.settings.apply {
        javaScriptEnabled = true
        javaScriptCanOpenWindowsAutomatically = true
        setSupportMultipleWindows(true)
        domStorageEnabled = true
        databaseEnabled = true
        allowContentAccess = true
        cacheMode = WebSettings.LOAD_DEFAULT
        setNeedInitialFocus(true)
        setSupportZoom(true)
        builtInZoomControls = true
        displayZoomControls = false
        useWideViewPort = true
        loadWithOverviewMode = true
        mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
    }
    configurarUserAgentWebView(webView, modoEscritorio)
    val cookieManager = CookieManager.getInstance()
    cookieManager.setAcceptCookie(true)
    cookieManager.setAcceptThirdPartyCookies(webView, true)
}

private fun configurarUserAgentWebView(webView: WebView, modoEscritorio: Boolean) {
    val settings = webView.settings
    val baseUa = settings.userAgentString.orEmpty()
    settings.userAgentString = if (modoEscritorio) {
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    } else {
        baseUa
            .replace("; wv)", ")")
            .replace(Regex("""Version/\d+\.\d+\s*"""), "")
    }
}

private fun limpiarSesionYRecargar(webView: WebView?, onReset: () -> Unit) {
    try {
        val cm = CookieManager.getInstance()
        cm.removeAllCookies {
            cm.flush()
        }
        webView?.clearCache(true)
        webView?.clearHistory()
    } catch (_: Exception) {
    }
    onReset()
}

private class SenecaWebCallbacks(
    var onWebViewTouched: () -> Unit = {},
    var onUrlChanged: (String) -> Unit = {},
    var onPageFinished: () -> Unit = {},
    var onProgressChanged: (Int) -> Unit = {},
    var onErrorCarga: (String) -> Unit = {},
    var onClearError: () -> Unit = {},
    var onPopupRequested: (WebView, String) -> Unit = { _, _ -> },
    var onPopupUrlChanged: (String) -> Unit = {},
    var onPopupClosed: () -> Unit = {},
    var onRenderCrash: () -> Unit = {},
    var onJsDialog: (SenecaJsDialogState) -> Unit = {}
)

private object SenecaWebViewSession {
    private var contextWrapper: MutableContextWrapper? = null
    private var cachedWebView: WebView? = null
    private var callbacks = SenecaWebCallbacks()

    fun acquire(
        activityContext: Context,
        initialUrl: String,
        modoEscritorio: Boolean,
        newCallbacks: SenecaWebCallbacks
    ): Pair<WebView, Boolean> {
        callbacks = newCallbacks
        val appCtx = activityContext.applicationContext
        val wrapper = contextWrapper ?: MutableContextWrapper(appCtx).also { contextWrapper = it }
        wrapper.baseContext = activityContext

        val existing = cachedWebView
        if (existing != null) {
            (existing.parent as? ViewGroup)?.removeView(existing)
            configurarUserAgentWebView(existing, modoEscritorio)
            return existing to true
        }

        val created = crearWebViewConfigurado(
            ctx = wrapper,
            modoEscritorio = modoEscritorio,
            onWebViewTouched = { callbacks.onWebViewTouched() },
            onUrlChanged = { callbacks.onUrlChanged(it) },
            onPageFinished = { callbacks.onPageFinished() },
            onProgressChanged = { callbacks.onProgressChanged(it) },
            onErrorCarga = { callbacks.onErrorCarga(it) },
            onClearError = { callbacks.onClearError() },
            onPopupRequested = { wv, url -> callbacks.onPopupRequested(wv, url) },
            onPopupUrlChanged = { callbacks.onPopupUrlChanged(it) },
            onPopupClosed = { callbacks.onPopupClosed() },
            onRenderCrash = { callbacks.onRenderCrash() },
            onJsDialog = { callbacks.onJsDialog(it) }
        )
        created.loadUrl(initialUrl)
        cachedWebView = created
        return created to false
    }

    fun release(webView: WebView?) {
        val target = webView ?: cachedWebView
        callbacks = SenecaWebCallbacks()
        if (target != null && target === cachedWebView) {
            (target.parent as? ViewGroup)?.removeView(target)
        }
        contextWrapper?.let { wrapper ->
            wrapper.baseContext = wrapper.applicationContext
        }
    }

    fun reset() {
        callbacks = SenecaWebCallbacks()
        val old = cachedWebView
        cachedWebView = null
        if (old != null) {
            (old.parent as? ViewGroup)?.removeView(old)
            try {
                old.destroy()
            } catch (_: Exception) {
            }
        }
        contextWrapper?.let { wrapper ->
            wrapper.baseContext = wrapper.applicationContext
        }
    }
}

@Composable
private fun SenecaEmbeddedWebView(
    initialUrl: String,
    modoEscritorio: Boolean,
    onWebViewCreated: (WebView) -> Unit,
    onWebViewTouched: () -> Unit,
    onUrlChanged: (String) -> Unit,
    onPageFinished: () -> Unit,
    onProgressChanged: (Int) -> Unit,
    onErrorCarga: (String) -> Unit,
    onClearError: () -> Unit,
    onPopupRequested: (WebView, String) -> Unit,
    onPopupUrlChanged: (String) -> Unit,
    onPopupClosed: () -> Unit,
    onRenderCrash: () -> Unit,
    onJsDialog: (SenecaJsDialogState) -> Unit
) {
    AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { ctx ->
            val (wv, reused) = SenecaWebViewSession.acquire(
                activityContext = ctx,
                initialUrl = initialUrl,
                modoEscritorio = modoEscritorio,
                newCallbacks = SenecaWebCallbacks(
                    onWebViewTouched = onWebViewTouched,
                    onUrlChanged = onUrlChanged,
                    onPageFinished = onPageFinished,
                    onProgressChanged = onProgressChanged,
                    onErrorCarga = onErrorCarga,
                    onClearError = onClearError,
                    onPopupRequested = onPopupRequested,
                    onPopupUrlChanged = onPopupUrlChanged,
                    onPopupClosed = onPopupClosed,
                    onRenderCrash = onRenderCrash,
                    onJsDialog = onJsDialog
                )
            )
            onWebViewCreated(wv)
            if (reused) {
                wv.url?.takeIf { it.isNotBlank() }?.let { onUrlChanged(it) }
                wv.post { onPageFinished() }
            }
            wv
        }
    )
}

private fun abrirEnNavegadorExterno(context: Context, url: String) {
    try {
        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
        context.startActivity(intent)
    } catch (_: Exception) {
    }
}

private fun normalizarUrl(raw: String): String {
    val trimmed = raw.trim()
    if (trimmed.isBlank()) return SenecaWebAssistantHelper.URL_SENECA_PORTAL
    return if (trimmed.startsWith("http://", ignoreCase = true) || trimmed.startsWith("https://", ignoreCase = true)) {
        trimmed
    } else {
        "https://$trimmed"
    }
}

private fun copiarAlPortapapeles(context: Context, label: String, text: String) {
    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
    clipboard.setPrimaryClip(ClipData.newPlainText(label, text))
}
