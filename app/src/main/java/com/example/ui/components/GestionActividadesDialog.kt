package com.example.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.example.data.model.ActividadEvaluacion
import com.example.util.CsvParser
import org.json.JSONArray

@Composable
fun GestionActividadesDialog(
    actividades: List<ActividadEvaluacion>,
    cursosDisponibles: List<String>,
    onDuplicarActividad: (ActividadEvaluacion, String) -> Unit,
    onEliminarActividad: (Long, String) -> Unit,
    onDismiss: () -> Unit
) {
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
                    text = "Duplica a otro grupo (nombre y criterios) o elimina actividades",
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
                        .heightIn(max = 360.dp)
                ) {
                    items(actividades, key = { it.id }) { act ->
                        val criterios = try {
                            val arr = JSONArray(act.criteriosCodigosJson)
                            val list = mutableListOf<String>()
                            for (i in 0 until arr.length()) list.add(arr.getString(i))
                            list.joinToString(", ")
                        } catch (e: Exception) {
                            "—"
                        }

                        Card(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 4.dp),
                            colors = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                            )
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(12.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Column(modifier = Modifier.weight(1f)) {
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
                                }
                                Row(verticalAlignment = Alignment.CenterVertically) {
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
            TextButton(onClick = onDismiss) {
                Text("Cerrar")
            }
        }
    )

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
        var destinoSeleccionado by remember(origen.id, candidatos) {
            mutableStateOf(candidatos.firstOrNull() ?: "")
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
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable { destinoSeleccionado = grupo }
                                        .padding(vertical = 4.dp),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    RadioButton(
                                        selected = destinoSeleccionado == grupo,
                                        onClick = { destinoSeleccionado = grupo }
                                    )
                                    Text(
                                        text = if (esParalelo) "$grupo (curso paralelo)" else grupo,
                                        style = MaterialTheme.typography.bodyMedium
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
                        if (destinoSeleccionado.isNotBlank()) {
                            onDuplicarActividad(origen, destinoSeleccionado.trim())
                            actividadADuplicar = null
                        }
                    },
                    enabled = destinoSeleccionado.isNotBlank(),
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
