package com.example

import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import com.example.util.CsvParser
import com.example.util.SenecaCsvImporter
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.charset.Charset
import java.nio.charset.StandardCharsets

class SenecaCsvImporterTest {

    private val alumnosEjemplo = listOf(
        Alumno(
            id = 1,
            nombreCompleto = "García López, Lucía",
            primerApellido = "García",
            segundoApellido = "López",
            nombre = "Lucía",
            unidad = "3ºA"
        ),
        Alumno(
            id = 2,
            nombreCompleto = "Martín Ruiz, Hugo",
            primerApellido = "Martín",
            segundoApellido = "Ruiz",
            nombre = "Hugo",
            unidad = "3ºA"
        )
    )

    private val actividadEjemplo = ActividadEvaluacion(
        id = 10L,
        nombre = "Control Cálculo",
        area = "Matemáticas",
        curso = "3º",
        grupo = "3ºA",
        unidadSda = "SA1",
        criteriosCodigosJson = """["1.1.a","2.1.a"]"""
    )

    @Test
    fun parseCsvLineSoportaComillasYPuntoYComaConComaInterna() {
        val tokens = CsvParser.parseCsvLine(""""Apellidos, Nombre";"Control Cálculo";"Otra"""")
        assertEquals(listOf("Apellidos, Nombre", "Control Cálculo", "Otra"), tokens)
    }

    @Test
    fun importarNotasCsvMultiCriterioYNotaUnicaParaTodosLosCriterios() {
        val csv = """
            "Apellidos, Nombre";"Control Cálculo"
            "García López, Lucía";"8.5 · 6.0"
            "Martín Ruiz, Hugo";"7,5"
        """.trimIndent()

        val res = SenecaCsvImporter.importarNotasActividad(
            bytes = ("\uFEFF" + csv).toByteArray(StandardCharsets.UTF_8),
            actividad = actividadEjemplo,
            alumnosGrupo = alumnosEjemplo
        )

        assertTrue(res.ok)
        assertEquals(2, res.alumnosActualizados)
        assertTrue(res.noEncontrados.isEmpty())

        val notasLucia = res.notasPorAlumno["García López, Lucía"]!!
        assertEquals(8.5, notasLucia["1.1.a"] ?: 0.0, 0.001)
        assertEquals(6.0, notasLucia["2.1.a"] ?: 0.0, 0.001)

        // Nota única se aplica a todos los criterios de la actividad
        val notasHugo = res.notasPorAlumno["Martín Ruiz, Hugo"]!!
        assertEquals(7.5, notasHugo["1.1.a"] ?: 0.0, 0.001)
        assertEquals(7.5, notasHugo["2.1.a"] ?: 0.0, 0.001)
    }

    @Test
    fun importarNotasCsvFallaSiNoCoincideColumnaNombreOActividad() {
        val csvSinColumnaNombre = """
            "Estudiante";"Control Cálculo"
            "García López, Lucía";"8.0"
        """.trimIndent()
        val resNombre = SenecaCsvImporter.importarNotasActividad(
            csvSinColumnaNombre.toByteArray(StandardCharsets.UTF_8),
            actividadEjemplo,
            alumnosEjemplo
        )
        assertFalse(resNombre.ok)
        assertTrue(resNombre.mensajeError.contains("Apellidos, Nombre"))

        val csvActividadDistinta = """
            "Apellidos, Nombre";"Otro Control"
            "García López, Lucía";"8.0"
        """.trimIndent()
        val resAct = SenecaCsvImporter.importarNotasActividad(
            csvActividadDistinta.toByteArray(Charset.forName("ISO-8859-15")),
            actividadEjemplo,
            alumnosEjemplo
        )
        assertFalse(resAct.ok)
        assertTrue(resAct.mensajeError.contains("Control Cálculo"))
    }

    @Test
    fun parsearCeldaNotasIgnoraGuionesYVacioYAcotaA10() {
        assertNull(SenecaCsvImporter.parsearCeldaNotas("—", listOf("1.1.a")))
        assertNull(SenecaCsvImporter.parsearCeldaNotas("", listOf("1.1.a")))

        val acotado = SenecaCsvImporter.parsearCeldaNotas("12", listOf("1.1.a", "2.1.a"))
        assertEquals(10.0, acotado?.get("1.1.a") ?: 0.0, 0.001)
        assertEquals(10.0, acotado?.get("2.1.a") ?: 0.0, 0.001)
    }
}
