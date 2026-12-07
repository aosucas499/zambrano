package com.example.ui.components

import android.annotation.SuppressLint
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.graphics.Bitmap
import android.webkit.CookieManager
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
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
import androidx.compose.foundation.layout.navigationBarsPadding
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Code
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Language
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Upload
import androidx.compose.material.icons.filled.Visibility
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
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
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import com.example.data.model.CriterioEvaluacion
import com.example.data.model.NotaEvaluacion
import com.example.util.FormatoNotaSeneca
import com.example.util.SenecaVolcadoResultado
import com.example.util.SenecaWebAssistantHelper
import org.json.JSONArray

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

    var criterioSeleccionado by remember(actividadActual?.id, criteriosActividad) {
        mutableStateOf(criteriosActividad.firstOrNull() ?: SenecaWebAssistantHelper.CRITERIO_TODOS)
    }
    var formatoSeleccionado by remember { mutableStateOf(FormatoNotaSeneca.COMA) }
    var columnaIndice by remember { mutableIntStateOf(0) } // 0 = Auto

    var panelControlesAbierto by remember { mutableStateOf(true) }
    var mostrarPreviewDialog by remember { mutableStateOf(false) }
    var mostrarNoEncontradosDialog by remember { mutableStateOf(false) }
    var resultadoVolcado by remember { mutableStateOf<SenecaVolcadoResultado?>(null) }

    var urlTexto by remember { mutableStateOf(SenecaWebAssistantHelper.URL_SENECA_PORTAL) }
    var canGoBack by remember { mutableStateOf(false) }
    var canGoForward by remember { mutableStateOf(false) }
    var progressCarga by remember { mutableIntStateOf(0) }
    var webViewRef by remember { mutableStateOf<WebView?>(null) }

    var expandedActividad by remember { mutableStateOf(false) }
    var expandedCriterio by remember { mutableStateOf(false) }

    val critDescMap = remember(criteriosCatalogo) {
        criteriosCatalogo.associate { it.codigo to it.descripcion }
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

    val conNotaCount = remember(filasVolcado, criterioSeleccionado, criteriosActividad) {
        if (criterioSeleccionado == SenecaWebAssistantHelper.CRITERIO_TODOS) {
            filasVolcado.count { fila ->
                criteriosActividad.any { cod -> !fila.notasPorCriterio[cod].isNullOrBlank() }
            }
        } else {
            filasVolcado.count { !it.notasPorCriterio[criterioSeleccionado].isNullOrBlank() }
        }
    }

    LaunchedEffect(actividadActual?.id, criterioSeleccionado) {
        resultadoVolcado = null
    }

    DisposableEffect(Unit) {
        onDispose {
            webViewRef?.destroy()
            webViewRef = null
        }
    }

    BackHandler {
        val wv = webViewRef
        if (wv != null && wv.canGoBack()) {
            wv.goBack()
        } else {
            onDismiss()
        }
    }

    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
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
                            Text(
                                text = "${unidadSda.replace("SA", "SdA ")} · $area · ${grupo.ifBlank { "Grupo" }}",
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
                                    text = "No hay actividades creadas en esta SdA todavía. Crea una actividad y califica al alumnado antes de volcar en Séneca.",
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
                                                DropdownMenuItem(
                                                    text = {
                                                        Column {
                                                            Text(cod, fontWeight = FontWeight.Bold)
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

                                // Formato numérico + Columna destino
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
                                    if (criterioSeleccionado != SenecaWebAssistantHelper.CRITERIO_TODOS) {
                                        Spacer(modifier = Modifier.width(6.dp))
                                        Text(
                                            text = "Columna:",
                                            style = MaterialTheme.typography.labelSmall,
                                            fontWeight = FontWeight.Bold
                                        )
                                        (0..6).forEach { col ->
                                            FilterChip(
                                                selected = columnaIndice == col,
                                                onClick = { columnaIndice = col },
                                                label = {
                                                    Text(
                                                        if (col == 0) "Auto" else "$col",
                                                        style = MaterialTheme.typography.labelSmall
                                                    )
                                                }
                                            )
                                        }
                                    }
                                }

                                // Resumen + acciones secundarias (Vista previa / Copiar columna / Copiar script)
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        text = "$conNotaCount / ${filasVolcado.size} alumnos con nota",
                                        style = MaterialTheme.typography.labelMedium,
                                        fontWeight = FontWeight.SemiBold,
                                        color = MaterialTheme.colorScheme.primary,
                                        modifier = Modifier.weight(1f)
                                    )
                                    Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                        OutlinedButton(
                                            onClick = { mostrarPreviewDialog = true },
                                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                            modifier = Modifier
                                                .height(34.dp)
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
                                                .height(34.dp)
                                                .testTag("btn_copiar_columna_seneca")
                                        ) {
                                            Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(15.dp))
                                            Spacer(modifier = Modifier.width(4.dp))
                                            Text("Columna", style = MaterialTheme.typography.labelSmall)
                                        }
                                        OutlinedButton(
                                            onClick = {
                                                val js = SenecaWebAssistantHelper.generarScriptVolcado(
                                                    filas = filasVolcado,
                                                    actividadNombre = actividadActual?.nombre ?: "",
                                                    criterioSeleccionado = criterioSeleccionado,
                                                    criteriosActividad = criteriosActividad,
                                                    columnaIndice = columnaIndice,
                                                    mostrarToastEnPagina = true
                                                )
                                                copiarAlPortapapeles(context, "Script Séneca", js)
                                                onMensaje("Script JS de volcado copiado al portapapeles")
                                            },
                                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                            modifier = Modifier
                                                .height(34.dp)
                                                .testTag("btn_copiar_script_seneca")
                                        ) {
                                            Icon(Icons.Default.Code, contentDescription = null, modifier = Modifier.size(15.dp))
                                            Spacer(modifier = Modifier.width(4.dp))
                                            Text("Script", style = MaterialTheme.typography.labelSmall)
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
                        .padding(horizontal = 8.dp, vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    IconButton(
                        onClick = { webViewRef?.goBack() },
                        enabled = canGoBack,
                        modifier = Modifier.size(40.dp)
                    ) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Atrás", modifier = Modifier.size(20.dp))
                    }
                    IconButton(
                        onClick = { webViewRef?.goForward() },
                        enabled = canGoForward,
                        modifier = Modifier.size(40.dp)
                    ) {
                        Icon(Icons.AutoMirrored.Filled.ArrowForward, contentDescription = "Adelante", modifier = Modifier.size(20.dp))
                    }
                    IconButton(
                        onClick = { webViewRef?.reload() },
                        modifier = Modifier.size(40.dp)
                    ) {
                        Icon(Icons.Default.Refresh, contentDescription = "Recargar", modifier = Modifier.size(20.dp))
                    }
                    IconButton(
                        onClick = {
                            urlTexto = SenecaWebAssistantHelper.URL_SENECA_PORTAL
                            webViewRef?.loadUrl(SenecaWebAssistantHelper.URL_SENECA_PORTAL)
                        },
                        modifier = Modifier.size(40.dp)
                    ) {
                        Icon(Icons.Default.Home, contentDescription = "Inicio Séneca", modifier = Modifier.size(20.dp))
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
                                val destino = normalizarUrl(urlTexto)
                                urlTexto = destino
                                webViewRef?.loadUrl(destino)
                            }
                        ),
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 42.dp)
                    )
                }

                if (progressCarga in 1..99) {
                    LinearProgressIndicator(
                        progress = { progressCarga / 100f },
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                // --- 4. WEBVIEW INTEGRADO DE SÉNECA ---
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth()
                ) {
                    SenecaEmbeddedWebView(
                        initialUrl = SenecaWebAssistantHelper.URL_SENECA_PORTAL,
                        onWebViewCreated = { webViewRef = it },
                        onUrlChanged = { nuevaUrl ->
                            urlTexto = nuevaUrl
                            canGoBack = webViewRef?.canGoBack() == true
                            canGoForward = webViewRef?.canGoForward() == true
                        },
                        onProgressChanged = { progressCarga = it }
                    )
                }

                // --- 5. BANNER DE RESULTADO DEL ÚLTIMO VOLCADO ---
                resultadoVolcado?.let { res ->
                    val esExito = res.ok && !res.multiplesColumnas && res.noEncontrados.isEmpty()
                    val bgColor = when {
                        esExito -> MaterialTheme.colorScheme.primaryContainer
                        res.rellenados > 0 -> MaterialTheme.colorScheme.tertiaryContainer
                        else -> MaterialTheme.colorScheme.errorContainer
                    }
                    val fgColor = when {
                        esExito -> MaterialTheme.colorScheme.onPrimaryContainer
                        res.rellenados > 0 -> MaterialTheme.colorScheme.onTertiaryContainer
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
                            val textoRes = when {
                                res.mensajeError != null -> res.mensajeError
                                res.multiplesColumnas ->
                                    "Detectadas ${res.maxColumnasDetectadas} columnas en la tabla. Selecciona el número de columna destino arriba y vuelve a volcar."
                                res.filasTablaDetectadas == 0 ->
                                    "No se detectó tabla de notas editable en esta pantalla. Abre el Cuaderno de Clase o Calificación Criterial en Séneca."
                                res.noEncontrados.isNotEmpty() ->
                                    "${res.rellenados}/${res.totalConNota} rellenados · ${res.noEncontrados.size} sin coincidencia."
                                else ->
                                    "${res.rellenados}/${res.totalConNota} notas volcadas en verde. Revisa la tabla y pulsa Guardar en Séneca."
                            }
                            Text(
                                text = textoRes,
                                style = MaterialTheme.typography.labelSmall,
                                color = fgColor,
                                modifier = Modifier.weight(1f)
                            )
                            if (res.noEncontrados.isNotEmpty()) {
                                TextButton(onClick = { mostrarNoEncontradosDialog = true }) {
                                    Text("Ver lista")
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
                            .navigationBarsPadding()
                            .padding(horizontal = 12.dp, vertical = 8.dp),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Button(
                            onClick = {
                                val act = actividadActual ?: return@Button
                                val wv = webViewRef ?: return@Button
                                val js = SenecaWebAssistantHelper.generarScriptVolcado(
                                    filas = filasVolcado,
                                    actividadNombre = act.nombre,
                                    criterioSeleccionado = criterioSeleccionado,
                                    criteriosActividad = criteriosActividad,
                                    columnaIndice = columnaIndice,
                                    mostrarToastEnPagina = false
                                )
                                wv.evaluateJavascript(js) { raw ->
                                    resultadoVolcado = SenecaWebAssistantHelper.parsearResultadoVolcado(raw)
                                }
                            },
                            enabled = actividadActual != null && conNotaCount > 0,
                            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                            modifier = Modifier
                                .weight(1f)
                                .heightIn(min = 48.dp)
                                .testTag("btn_volcar_seneca_web")
                        ) {
                            Icon(Icons.Default.Upload, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = "Volcar notas en esta pantalla",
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
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun SenecaEmbeddedWebView(
    initialUrl: String,
    onWebViewCreated: (WebView) -> Unit,
    onUrlChanged: (String) -> Unit,
    onProgressChanged: (Int) -> Unit
) {
    AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { ctx ->
            WebView(ctx).apply {
                settings.apply {
                    javaScriptEnabled = true
                    domStorageEnabled = true
                    databaseEnabled = true
                    builtInZoomControls = true
                    displayZoomControls = false
                    useWideViewPort = true
                    loadWithOverviewMode = true
                    mixedContentMode = WebSettings.MIXED_CONTENT_COMPATIBILITY_MODE
                }
                val cookieManager = CookieManager.getInstance()
                cookieManager.setAcceptCookie(true)
                cookieManager.setAcceptThirdPartyCookies(this, true)

                webViewClient = object : WebViewClient() {
                    override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                        val scheme = request?.url?.scheme?.lowercase() ?: return false
                        return scheme != "http" && scheme != "https"
                    }

                    override fun onPageStarted(view: WebView?, url: String?, favicon: Bitmap?) {
                        if (!url.isNullOrBlank()) onUrlChanged(url)
                    }

                    override fun onPageFinished(view: WebView?, url: String?) {
                        if (!url.isNullOrBlank()) onUrlChanged(url)
                    }
                }
                webChromeClient = object : WebChromeClient() {
                    override fun onProgressChanged(view: WebView?, newProgress: Int) {
                        onProgressChanged(newProgress)
                    }
                }
                loadUrl(initialUrl)
                onWebViewCreated(this)
            }
        }
    )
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
