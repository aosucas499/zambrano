package com.example.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.minimumInteractiveComponentSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.data.model.ActividadEvaluacion
import com.example.data.model.CriterioEvaluacion
import com.example.util.ActividadEdicionHelper
import com.example.util.CsvParser

@Composable
fun GestionActividadesDialog(
    actividades: List<ActividadEvaluacion>,
    cursosDisponibles: List<String>,
    criteriosCatalogo: List<CriterioEvaluacion>,
    actividadesConNotasIds: Set<Long>,
    onEditarActividad: (ActividadEvaluacion, String, List<String>) -> Unit,
    onCopiarSiguienteSda: (ActividadEvaluacion, String) -> Unit,
    onDuplicarActividad: (ActividadEvaluacion, String) -> Unit,
    onEliminarActividad: (Long, String) -> Unit,
    onDismiss: () -> Unit
) {
    var actividadAEditar by remember { mutableStateOf<ActividadEvaluacion?>(null) }
    var actividadASiguienteSda by remember { mutableStateOf<ActividadEvaluacion?>(null) }
    var actividadADuplicar by remember { mutableStateOf<ActividadEvaluacion?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Column {
                Text(
                    text = "Gestión de Actividades de Evaluación",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = "Edita, copia a la siguiente SdA, duplica a otro grupo o elimina actividades",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
        },
        text = {
            if (actividades.isEmpty()) {
                Text(
                    text = "No hay actividades creadas todavía. Crea una desde la vista de cada Situación de Aprendizaje (SdA).",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(vertical = 16.dp)
                )
            } else {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 380.dp)
                ) {
                    items(actividades, key = { it.id }) { act ->
                        val criterios = remember(act.criteriosCodigosJson) {
                            val lista = ActividadEdicionHelper.parsearCodigosCriteriosJson(act.criteriosCodigosJson)
                            if (lista.isEmpty()) "—" else lista.joinToString(", ")
                        }
                        val siguienteSda = remember(act.unidadSda) {
                            ActividadEdicionHelper.calcularSiguienteSda(act.unidadSda)
                        }

                        Card(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 4.dp),
                            colors = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                            )
                        ) {
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(horizontal = 12.dp, vertical = 10.dp)
                            ) {
                                Text(
                                    text = act.nombre,
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.Bold
                                )
                                Text(
                                    text = "${act.unidadSda.replace("SA", "SdA ")} • ${act.area} (${act.grupo})",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.primary
                                )
                                Spacer(modifier = Modifier.height(2.dp))
                                Text(
                                    text = "Criterios: $criterios",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                                Spacer(modifier = Modifier.height(6.dp))
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.End,
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    TextButton(
                                        onClick = { actividadASiguienteSda = act },
                                        enabled = siguienteSda != null,
                                        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 4.dp),
                                        modifier = Modifier
                                            .minimumInteractiveComponentSize()
                                            .testTag("btn_copiar_siguiente_sda_${act.id}")
                                    ) {
                                        Icon(
                                            imageVector = Icons.AutoMirrored.Filled.ArrowForward,
                                            contentDescription = if (siguienteSda != null)
                                                "Copiar actividad a ${siguienteSda.replace("SA", "SdA ")}"
                                            else
                                                "No hay siguiente SdA después de SdA 12",
                                            modifier = Modifier.size(16.dp)
                                        )
                                        Spacer(modifier = Modifier.width(4.dp))
                                        Text(
                                            text = siguienteSda?.replace("SA", "SdA ") ?: "Fin SdA",
                                            style = MaterialTheme.typography.labelMedium,
                                            fontWeight = FontWeight.SemiBold
                                        )
                                    }
                                    IconButton(
                                        onClick = { actividadAEditar = act },
                                        modifier = Modifier
                                            .minimumInteractiveComponentSize()
                                            .testTag("btn_editar_actividad_${act.id}")
                                    ) {
                                        Icon(
                                            imageVector = Icons.Default.Edit,
                                            contentDescription = "Editar nombre y criterios de la actividad",
                                            tint = MaterialTheme.colorScheme.secondary
                                        )
                                    }
                                    IconButton(
                                        onClick = { actividadADuplicar = act },
                                        modifier = Modifier
                                            .minimumInteractiveComponentSize()
                                            .testTag("btn_duplicar_actividad_${act.id}")
                                    ) {
                                        Icon(
                                            imageVector = Icons.Default.ContentCopy,
                                            contentDescription = "Duplicar actividad a otro curso",
                                            tint = MaterialTheme.colorScheme.primary
                                        )
                                    }
                                    IconButton(
                                        onClick = { onEliminarActividad(act.id, act.nombre) },
                                        modifier = Modifier
                                            .minimumInteractiveComponentSize()
                                            .testTag("btn_eliminar_actividad_${act.id}")
                                    ) {
                                        Icon(
                                            imageVector = Icons.Default.Delete,
                                            contentDescription = "Eliminar actividad",
                                            tint = MaterialTheme.colorScheme.error
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            TextButton(
                onClick = onDismiss,
                modifier = Modifier.testTag("btn_cerrar_gestion_actividades")
            ) {
                Text("Cerrar")
            }
        }
    )

    actividadAEditar?.let { act ->
        val tieneNotas = actividadesConNotasIds.contains(act.id)
        val criteriosParaEditar = remember(act.id, criteriosCatalogo) {
            ActividadEdicionHelper.filtrarCriteriosParaActividad(act, criteriosCatalogo)
        }
        EditarActividadDialog(
            actividad = act,
            criteriosDisponibles = criteriosParaEditar,
            criteriosBloqueadosPorNotas = tieneNotas,
            actividadesExistentes = actividades,
            onDismiss = { actividadAEditar = null },
            onGuardar = { nuevoNombre, nuevosCriterios ->
                onEditarActividad(act, nuevoNombre, nuevosCriterios)
                actividadAEditar = null
            }
        )
    }

    actividadASiguienteSda?.let { origen ->
        val siguienteSda = remember(origen.unidadSda) {
            ActividadEdicionHelper.calcularSiguienteSda(origen.unidadSda)
        }
        if (siguienteSda != null) {
            CopiarSiguienteSdaDialog(
                origen = origen,
                siguienteSda = siguienteSda,
                actividadesExistentes = actividades,
                onDismiss = { actividadASiguienteSda = null },
                onConfirmar = { nombreFinal ->
                    onCopiarSiguienteSda(origen, nombreFinal)
                    actividadASiguienteSda = null
                }
            )
        } else {
            actividadASiguienteSda = null
        }
    }

    actividadADuplicar?.let { origen ->
        val cursoNumOrigen = CsvParser.extraerCursoNumero(origen.grupo)
        val candidatos = remember(origen.id, cursosDisponibles) {
            val distintos = cursosDisponibles
                .filter { !it.equals(origen.grupo, ignoreCase = true) }
                .distinct()
            val paralelos = distintos.filter {
                CsvParser.extraerCursoNumero(it).equals(cursoNumOrigen, ignoreCase = true)
            }
            val otros = distintos.filterNot {
                CsvParser.extraerCursoNumero(it).equals(cursoNumOrigen, ignoreCase = true)
            }
            paralelos + otros
        }
        val sdaEtiqueta = origen.unidadSda.replace("SA", "SdA ")
        val sinConflictoInicial = candidatos.firstOrNull { grupo ->
            !ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = actividades,
                nombre = origen.nombre,
                grupo = grupo,
                unidadSda = origen.unidadSda
            )
        } ?: ""
        var destinoSeleccionado by remember(origen.id, candidatos, actividades) {
            mutableStateOf(sinConflictoInicial)
        }
        val destinoEnConflicto = remember(destinoSeleccionado, origen.nombre, origen.unidadSda, actividades) {
            destinoSeleccionado.isNotBlank() && ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = actividades,
                nombre = origen.nombre,
                grupo = destinoSeleccionado,
                unidadSda = origen.unidadSda
            )
        }

        AlertDialog(
            onDismissRequest = { actividadADuplicar = null },
            title = {
                Text(
                    text = "Duplicar actividad a otro grupo",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            },
            text = {
                Column(modifier = Modifier.fillMaxWidth()) {
                    Text(
                        text = "\"${origen.nombre}\" (${origen.grupo} → destino)",
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.primary
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "Solo se duplicarán el nombre y los criterios seleccionados (sin notas de alumnos).",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(modifier = Modifier.height(10.dp))
                    if (candidatos.isNotEmpty()) {
                        LazyColumn(
                            modifier = Modifier
                                .fillMaxWidth()
                                .heightIn(max = 220.dp)
                        ) {
                            items(candidatos) { grupo ->
                                val esParalelo = CsvParser.extraerCursoNumero(grupo)
                                    .equals(cursoNumOrigen, ignoreCase = true)
                                val yaExiste = ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                                    actividades = actividades,
                                    nombre = origen.nombre,
                                    grupo = grupo,
                                    unidadSda = origen.unidadSda
                                )
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .let { mod ->
                                            if (!yaExiste) mod.clickable { destinoSeleccionado = grupo } else mod
                                        }
                                        .padding(vertical = 4.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    RadioButton(
                                        selected = destinoSeleccionado == grupo,
                                        enabled = !yaExiste,
                                        onClick = { if (!yaExiste) destinoSeleccionado = grupo }
                                    )
                                    val textoGrupo = when {
                                        yaExiste -> "$grupo (ya existe en $sdaEtiqueta)"
                                        esParalelo -> "$grupo (curso paralelo)"
                                        else -> grupo
                                    }
                                    Text(
                                        text = textoGrupo,
                                        style = MaterialTheme.typography.bodyMedium,
                                        color = if (yaExiste)
                                            MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f)
                                        else
                                            MaterialTheme.colorScheme.onSurface
                                    )
                                }
                            }
                        }
                    } else {
                        OutlinedTextField(
                            value = destinoSeleccionado,
                            onValueChange = { destinoSeleccionado = it },
                            label = { Text("Grupo destino (ej. 1ºB, 5ºB)") },
                            singleLine = true,
                            isError = destinoEnConflicto,
                            supportingText = if (destinoEnConflicto) {
                                { Text("Ya existe \"${origen.nombre}\" en $destinoSeleccionado ($sdaEtiqueta)") }
                            } else null,
                            modifier = Modifier
                                .fillMaxWidth()
                                .testTag("input_grupo_destino_duplicar")
                        )
                    }
                }
            },
            confirmButton = {
                Button(
                    onClick = {
                        if (destinoSeleccionado.isNotBlank() && !destinoEnConflicto) {
                            onDuplicarActividad(origen, destinoSeleccionado.trim())
                            actividadADuplicar = null
                        }
                    },
                    enabled = destinoSeleccionado.isNotBlank() && !destinoEnConflicto,
                    modifier = Modifier.testTag("btn_confirmar_duplicar_actividad")
                ) {
                    Text("Duplicar")
                }
            },
            dismissButton = {
                TextButton(onClick = { actividadADuplicar = null }) {
                    Text("Cancelar")
                }
            }
        )
    }
}

@Composable
fun EditarActividadDialog(
    actividad: ActividadEvaluacion,
    criteriosDisponibles: List<CriterioEvaluacion>,
    criteriosBloqueadosPorNotas: Boolean,
    actividadesExistentes: List<ActividadEvaluacion> = emptyList(),
    onDismiss: () -> Unit,
    onGuardar: (String, List<String>) -> Unit
) {
    val criteriosIniciales = remember(actividad.id, actividad.criteriosCodigosJson) {
        ActividadEdicionHelper.parsearCodigosCriteriosJson(actividad.criteriosCodigosJson)
    }
    var nombre by remember(actividad.id) { mutableStateOf(actividad.nombre) }
    var busqueda by remember(actividad.id) { mutableStateOf("") }
    val seleccionados = remember(actividad.id) {
        mutableStateListOf<String>().apply { addAll(criteriosIniciales) }
    }
    val nombreDuplicado = remember(nombre, actividadesExistentes, actividad.id, actividad.grupo, actividad.unidadSda) {
        ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
            actividades = actividadesExistentes,
            nombre = nombre,
            grupo = actividad.grupo,
            unidadSda = actividad.unidadSda,
            excluirActividadId = actividad.id
        )
    }

    val criteriosFiltrados = remember(criteriosDisponibles, busqueda, criteriosBloqueadosPorNotas) {
        criteriosDisponibles.filter {
            busqueda.isBlank() ||
                it.codigo.contains(busqueda, ignoreCase = true) ||
                it.descripcion.contains(busqueda, ignoreCase = true)
        }
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Column {
                Text(
                    text = "Editar Actividad de Evaluación",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = "${actividad.unidadSda.replace("SA", "SdA ")} • ${actividad.area} • ${actividad.grupo}",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary
                )
            }
        },
        text = {
            Column(modifier = Modifier.fillMaxWidth()) {
                OutlinedTextField(
                    value = nombre,
                    onValueChange = { nombre = it },
                    label = { Text("Nombre de la actividad") },
                    singleLine = true,
                    isError = nombreDuplicado,
                    supportingText = if (nombreDuplicado) {
                        {
                            Text(
                                "Ya existe otra actividad con ese nombre en ${actividad.grupo} (${actividad.unidadSda.replace("SA", "SdA ")})"
                            )
                        }
                    } else null,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("input_editar_nombre_actividad")
                )

                Spacer(modifier = Modifier.height(10.dp))

                if (criteriosBloqueadosPorNotas) {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.tertiaryContainer.copy(alpha = 0.7f)
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(10.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                imageVector = Icons.Default.Lock,
                                contentDescription = "Criterios bloqueados",
                                tint = MaterialTheme.colorScheme.onTertiaryContainer
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text(
                                text = "Esta actividad ya tiene notas guardadas: puedes editar el nombre, pero los criterios están bloqueados para proteger las calificaciones.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onTertiaryContainer
                            )
                        }
                    }
                    Spacer(modifier = Modifier.height(10.dp))
                } else {
                    OutlinedTextField(
                        value = busqueda,
                        onValueChange = { busqueda = it },
                        placeholder = { Text("Filtrar criterios...") },
                        leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                        singleLine = true,
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("input_buscar_criterios_editar")
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                }

                Text(
                    text = "Criterios asignados (${seleccionados.size} marcados):",
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = FontWeight.SemiBold
                )

                Spacer(modifier = Modifier.height(6.dp))

                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(max = 260.dp)
                ) {
                    if (criteriosFiltrados.isEmpty()) {
                        item {
                            Text(
                                text = "No hay criterios disponibles para mostrar.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(vertical = 12.dp)
                            )
                        }
                    } else {
                        items(criteriosFiltrados, key = { it.codigo }) { crit ->
                            val estaMarcado = seleccionados.contains(crit.codigo)
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .let { mod ->
                                        if (!criteriosBloqueadosPorNotas) {
                                            mod.clickable {
                                                if (estaMarcado) seleccionados.remove(crit.codigo)
                                                else seleccionados.add(crit.codigo)
                                            }
                                        } else {
                                            mod
                                        }
                                    }
                                    .padding(vertical = 4.dp)
                            ) {
                                Checkbox(
                                    checked = estaMarcado,
                                    enabled = !criteriosBloqueadosPorNotas,
                                    onCheckedChange = { chk ->
                                        if (!criteriosBloqueadosPorNotas) {
                                            if (chk) seleccionados.add(crit.codigo)
                                            else seleccionados.remove(crit.codigo)
                                        }
                                    }
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Column(modifier = Modifier.weight(1f)) {
                                    Text(
                                        text = "${crit.codigo} (Comp. ${crit.competencia.ifBlank { "—" }})",
                                        style = MaterialTheme.typography.bodyMedium,
                                        fontWeight = FontWeight.Bold,
                                        color = if (criteriosBloqueadosPorNotas)
                                            MaterialTheme.colorScheme.onSurfaceVariant
                                        else
                                            MaterialTheme.colorScheme.primary
                                    )
                                    Text(
                                        text = crit.descripcion,
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            Button(
                onClick = { onGuardar(nombre, seleccionados.toList()) },
                enabled = nombre.isNotBlank() && !nombreDuplicado && (criteriosBloqueadosPorNotas || seleccionados.isNotEmpty()),
                modifier = Modifier.testTag("btn_guardar_editar_actividad")
            ) {
                Text("Guardar cambios")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancelar")
            }
        }
    )
}

@Composable
fun CopiarSiguienteSdaDialog(
    origen: ActividadEvaluacion,
    siguienteSda: String,
    actividadesExistentes: List<ActividadEvaluacion>,
    onDismiss: () -> Unit,
    onConfirmar: (String) -> Unit
) {
    var nombre by remember(origen.id, siguienteSda) { mutableStateOf(origen.nombre) }
    val sdaOrigenLbl = origen.unidadSda.replace("SA", "SdA ")
    val sdaDestLbl = siguienteSda.replace("SA", "SdA ")
    val criteriosTxt = remember(origen.criteriosCodigosJson) {
        val lista = ActividadEdicionHelper.parsearCodigosCriteriosJson(origen.criteriosCodigosJson)
        if (lista.isEmpty()) "—" else lista.joinToString(", ")
    }
    val nombreDuplicado = remember(nombre, actividadesExistentes, origen.grupo, siguienteSda) {
        ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
            actividades = actividadesExistentes,
            nombre = nombre,
            grupo = origen.grupo,
            unidadSda = siguienteSda
        )
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Column {
                Text(
                    text = "Copiar a siguiente SdA",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = "$sdaOrigenLbl → $sdaDestLbl • ${origen.area} (${origen.grupo})",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.primary
                )
            }
        },
        text = {
            Column(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = "Se copiarán asignatura, curso/grupo y criterios seleccionados (sin notas de alumnos). Puedes conservar o cambiar el nombre:",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    text = "Criterios: $criteriosTxt",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(10.dp))
                OutlinedTextField(
                    value = nombre,
                    onValueChange = { nombre = it },
                    label = { Text("Nombre en $sdaDestLbl") },
                    singleLine = true,
                    isError = nombreDuplicado,
                    supportingText = if (nombreDuplicado) {
                        { Text("Ya existe una actividad con ese nombre en ${origen.grupo} ($sdaDestLbl)") }
                    } else null,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("input_nombre_siguiente_sda")
                )
            }
        },
        confirmButton = {
            Button(
                onClick = { onConfirmar(nombre.trim()) },
                enabled = nombre.isNotBlank() && !nombreDuplicado,
                modifier = Modifier.testTag("btn_confirmar_copiar_siguiente_sda")
            ) {
                Text("Copiar a $sdaDestLbl")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Cancelar")
            }
        }
    )
}


