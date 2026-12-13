package com.example.util

import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import java.io.ByteArrayInputStream
import java.text.Normalizer

data class ResultadoImportacionNotasCsv(
    val ok: Boolean,
    val mensajeError: String = "",
    val alumnosActualizados: Int = 0,
    val noEncontrados: List<String> = emptyList(),
    val notasPorAlumno: Map<String, Map<String, Double?>> = emptyMap()
)

object SenecaCsvImporter {

    fun normalizarClave(texto: String): String {
        val sinBom = texto.replace("\uFEFF", "")
        val nfd = Normalizer.normalize(sinBom, Normalizer.Form.NFD)
        val sinAcentos = nfd.replace(Regex("\\p{InCombiningDiacriticalMarks}+"), "")
        return sinAcentos
            .lowercase()
            .replace(Regex("\\s+"), " ")
            .trim()
    }

    private fun nombreSenecaAlumno(al: Alumno): String {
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

    private fun extraerCodigosCriterios(actividad: ActividadEvaluacion): List<String> {
        val json = actividad.criteriosCodigosJson.trim()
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
        return resultado
    }

    fun parsearCeldaNotas(raw: String, codigosCriterios: List<String>): Map<String, Double?>? {
        val limpio = raw.trim()
        if (limpio.isBlank() || limpio == "—" || limpio == "-" || limpio.equals("N/A", ignoreCase = true)) {
            return null
        }

        val partes = limpio.split(Regex("[·/|]+"))
            .map { it.trim() }
            .filter { it.isNotBlank() && it != "—" && it != "-" }

        if (partes.isEmpty()) return null

        val valores = partes.mapNotNull { token ->
            val normalizado = token.replace(",", ".")
            Regex("""-?\d+(?:\.\d+)?""").find(normalizado)?.value?.toDoubleOrNull()
        }
        if (valores.isEmpty()) return null
        if (codigosCriterios.isEmpty()) return emptyMap()

        val resultado = linkedMapOf<String, Double?>()
        if (valores.size == 1) {
            val valor = valores.first()
            val normal = if (valor > 0.0) minOf(10.0, valor) else null
            codigosCriterios.forEach { cod ->
                resultado[cod] = normal
            }
        } else {
            codigosCriterios.forEachIndexed { idx, cod ->
                if (idx < valores.size) {
                    val v = valores[idx]
                    resultado[cod] = if (v > 0.0) minOf(10.0, v) else null
                }
            }
        }
        return resultado
    }

    fun importarNotasActividad(
        bytes: ByteArray,
        actividad: ActividadEvaluacion,
        alumnosGrupo: List<Alumno>
    ): ResultadoImportacionNotasCsv {
        val lineas = CsvParser.crearReader(ByteArrayInputStream(bytes))
            .use { it.readLines() }
            .filter { it.isNotBlank() }

        if (lineas.isEmpty()) {
            return ResultadoImportacionNotasCsv(
                ok = false,
                mensajeError = "El archivo CSV está vacío."
            )
        }

        val cabeceras = CsvParser.parseCsvLine(lineas.first())
        val idxNombre = cabeceras.indexOfFirst { raw ->
            val norm = normalizarClave(raw)
            norm == "apellidos, nombre" || norm == "apellidos nombre"
        }
        if (idxNombre == -1) {
            return ResultadoImportacionNotasCsv(
                ok = false,
                mensajeError = "La cabecera del CSV debe incluir exactamente la columna \"Apellidos, Nombre\"."
            )
        }

        val objetivoAct = normalizarClave(actividad.nombre)
        val idxActividad = cabeceras.indexOfFirst { raw ->
            normalizarClave(raw) == objetivoAct
        }
        if (idxActividad == -1) {
            return ResultadoImportacionNotasCsv(
                ok = false,
                mensajeError = "No se encontró ninguna columna con el nombre exacto de la actividad: \"${actividad.nombre}\"."
            )
        }

        val codigosCriterios = extraerCodigosCriterios(actividad)
        if (codigosCriterios.isEmpty()) {
            return ResultadoImportacionNotasCsv(
                ok = false,
                mensajeError = "La actividad \"${actividad.nombre}\" no tiene criterios configurados."
            )
        }

        val mapaAlumnos = linkedMapOf<String, Alumno>()
        alumnosGrupo.forEach { al ->
            mapaAlumnos.putIfAbsent(normalizarClave(nombreSenecaAlumno(al)), al)
            mapaAlumnos.putIfAbsent(normalizarClave(al.nombreCompleto), al)
            mapaAlumnos.putIfAbsent(normalizarClave(nombreSenecaAlumno(al)).replace(",", ""), al)
        }

        val notasPorAlumno = linkedMapOf<String, Map<String, Double?>>()
        val noEncontrados = mutableListOf<String>()

        lineas.drop(1).forEach { linea ->
            val tokens = CsvParser.parseCsvLine(linea)
            val rawAlumno = tokens.getOrNull(idxNombre)?.trim().orEmpty()
            if (rawAlumno.isBlank()) return@forEach

            val claveAlumno = normalizarClave(rawAlumno)
            val alumno = mapaAlumnos[claveAlumno] ?: mapaAlumnos[claveAlumno.replace(",", "")]
            if (alumno == null) {
                noEncontrados.add(rawAlumno)
                return@forEach
            }

            val rawNota = tokens.getOrNull(idxActividad).orEmpty()
            val mapaNotas = parsearCeldaNotas(rawNota, codigosCriterios) ?: return@forEach
            if (mapaNotas.isNotEmpty()) {
                notasPorAlumno[alumno.nombreCompleto] = mapaNotas
            }
        }

        return ResultadoImportacionNotasCsv(
            ok = true,
            alumnosActualizados = notasPorAlumno.size,
            noEncontrados = noEncontrados,
            notasPorAlumno = notasPorAlumno
        )
    }
}
