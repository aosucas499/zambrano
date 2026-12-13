package com.example.util

import com.example.data.model.ActividadEvaluacion
import com.example.data.model.CriterioEvaluacion

data class PlanEdicionActividad(
    val actividadActualizada: ActividadEvaluacion,
    val criteriosBloqueadosPorNotas: Boolean,
    val criteriosFinales: List<String>,
    val criteriosEliminados: List<String>,
    val criteriosAgregados: List<String>
)

object ActividadEdicionHelper {

    fun normalizarNombreActividad(nombre: String): String =
        nombre.trim().replace(Regex("""\s+"""), " ").lowercase()

    fun calcularSiguienteSda(unidadSdaActual: String): String? {
        val match = Regex("""(\d+)""").find(unidadSdaActual.trim()) ?: return null
        val num = match.value.toIntOrNull() ?: return null
        if (num < 1 || num >= 12) return null
        return "SA${num + 1}"
    }

    private fun esComodinFiltro(valor: String?): Boolean {
        val norm = valor?.trim()?.lowercase().orEmpty()
        return norm.isEmpty() || norm == "todos" || norm == "todas"
    }

    fun filtrarActividades(
        actividades: List<ActividadEvaluacion>,
        filtroGrupo: String? = null,
        filtroArea: String? = null,
        filtroSda: String? = null
    ): List<ActividadEvaluacion> {
        val gNorm = if (esComodinFiltro(filtroGrupo)) null else filtroGrupo!!.trim().lowercase()
        val aNorm = if (esComodinFiltro(filtroArea)) null else filtroArea!!.trim().lowercase()
        val sNorm = if (esComodinFiltro(filtroSda)) null else filtroSda!!.trim().lowercase()

        return actividades.filter { act ->
            val okGrupo = gNorm == null || act.grupo.trim().lowercase() == gNorm
            val okArea = aNorm == null || act.area.trim().lowercase() == aNorm
            val okSda = sNorm == null || act.unidadSda.trim().lowercase() == sNorm
            okGrupo && okArea && okSda
        }
    }

    fun existeNombreActividadEnGrupoYSda(
        actividades: List<ActividadEvaluacion>,
        nombre: String,
        grupo: String,
        unidadSda: String,
        excluirActividadId: Long? = null
    ): Boolean {
        val normNombre = normalizarNombreActividad(nombre)
        if (normNombre.isBlank()) return false
        val normGrupo = grupo.trim().lowercase()
        val normSda = unidadSda.trim().lowercase()
        return actividades.any { act ->
            (excluirActividadId == null || act.id != excluirActividadId) &&
                act.grupo.trim().lowercase() == normGrupo &&
                act.unidadSda.trim().lowercase() == normSda &&
                normalizarNombreActividad(act.nombre) == normNombre
        }
    }

    fun parsearCodigosCriteriosJson(jsonRaw: String): List<String> {
        val json = jsonRaw.trim()
        if (!json.startsWith("[") || !json.endsWith("]")) return emptyList()
        val resultado = mutableListOf<String>()
        var i = 1
        while (i < json.length - 1) {
            while (i < json.length - 1 && (json[i].isWhitespace() || json[i] == ',')) {
                i++
            }
            if (i >= json.length - 1) break
            if (json[i] == '"') {
                i++
                val sb = StringBuilder()
                while (i < json.length - 1) {
                    val c = json[i]
                    if (c == '\\' && i + 1 < json.length - 1) {
                        val next = json[i + 1]
                        when (next) {
                            '"', '\\', '/' -> sb.append(next)
                            'n' -> sb.append('\n')
                            'r' -> sb.append('\r')
                            't' -> sb.append('\t')
                            else -> sb.append(next)
                        }
                        i += 2
                    } else if (c == '"') {
                        i++
                        break
                    } else {
                        sb.append(c)
                        i++
                    }
                }
                val item = sb.toString().trim()
                if (item.isNotBlank()) resultado.add(item)
            } else {
                i++
            }
        }
        return resultado.distinct()
    }

    fun serializarCodigosCriteriosJson(codigos: List<String>): String {
        val limpios = codigos.map { it.trim() }.filter { it.isNotBlank() }.distinct()
        return limpios.joinToString(prefix = "[", postfix = "]", separator = ",") { cod ->
            val escaped = cod
                .replace("\\", "\\\\")
                .replace("\"", "\\\"")
            "\"$escaped\""
        }
    }

    fun calcularPlanEdicion(
        actividad: ActividadEvaluacion,
        nuevoNombre: String,
        nuevosCriterios: List<String>,
        tieneNotasNumericas: Boolean
    ): PlanEdicionActividad {
        val nombreLimpio = nuevoNombre.trim()
        require(nombreLimpio.isNotBlank()) { "El nombre de la actividad no puede estar vacío." }

        val actuales = parsearCodigosCriteriosJson(actividad.criteriosCodigosJson)
        if (tieneNotasNumericas) {
            return PlanEdicionActividad(
                actividadActualizada = actividad.copy(nombre = nombreLimpio),
                criteriosBloqueadosPorNotas = true,
                criteriosFinales = actuales,
                criteriosEliminados = emptyList(),
                criteriosAgregados = emptyList()
            )
        }

        val nuevosLimpios = nuevosCriterios.map { it.trim() }.filter { it.isNotBlank() }.distinct()
        require(nuevosLimpios.isNotEmpty()) { "Selecciona al menos un criterio de evaluación." }

        val actualesSet = actuales.toSet()
        val nuevosSet = nuevosLimpios.toSet()

        return PlanEdicionActividad(
            actividadActualizada = actividad.copy(
                nombre = nombreLimpio,
                criteriosCodigosJson = serializarCodigosCriteriosJson(nuevosLimpios)
            ),
            criteriosBloqueadosPorNotas = false,
            criteriosFinales = nuevosLimpios,
            criteriosEliminados = actuales.filter { it !in nuevosSet },
            criteriosAgregados = nuevosLimpios.filter { it !in actualesSet }
        )
    }

    fun filtrarCriteriosParaActividad(
        actividad: ActividadEvaluacion,
        criteriosCatalogo: List<CriterioEvaluacion>
    ): List<CriterioEvaluacion> {
        val areaAct = actividad.area.trim()
        val numCurso = actividad.curso.ifBlank { CsvParser.extraerCursoNumero(actividad.grupo) }
        val numBuscado = Regex("""(\d+)""").find(numCurso)?.value ?: ""

        val filtrados = criteriosCatalogo.filter { crit ->
            val coincideArea = areaAct.isBlank() ||
                crit.area.equals(areaAct, ignoreCase = true) ||
                CsvParser.casarAreaConCatalogo(crit.area).equals(CsvParser.casarAreaConCatalogo(areaAct), ignoreCase = true)
            val numCrit = Regex("""(\d+)""").find(crit.curso)?.value ?: ""
            coincideArea && (numBuscado.isBlank() || numCrit == numBuscado)
        }.ifEmpty {
            criteriosCatalogo.filter { crit ->
                areaAct.isBlank() ||
                    crit.area.equals(areaAct, ignoreCase = true) ||
                    CsvParser.casarAreaConCatalogo(crit.area).equals(CsvParser.casarAreaConCatalogo(areaAct), ignoreCase = true)
            }
        }.sortedBy { it.codigo }.toMutableList()

        // Garantizar que cualquier criterio ya asignado a la actividad aparezca en el diálogo
        val existentes = filtrados.map { it.codigo }.toMutableSet()
        parsearCodigosCriteriosJson(actividad.criteriosCodigosJson).forEach { cod ->
            if (cod !in existentes) {
                val enCatalogo = criteriosCatalogo.firstOrNull { it.codigo == cod }
                filtrados.add(
                    enCatalogo ?: CriterioEvaluacion(
                        codigo = cod,
                        area = actividad.area,
                        curso = actividad.curso,
                        competencia = "",
                        descripcion = "Criterio asignado actualmente a esta actividad"
                    )
                )
                existentes.add(cod)
            }
        }
        return filtrados.sortedBy { it.codigo }
    }
}
