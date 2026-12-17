package com.example

import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import com.example.data.model.NotaEvaluacion
import com.example.util.FormatoNotaSeneca
import com.example.util.SenecaWebAssistantHelper
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class SenecaWebAssistantHelperTest {

    private val alumnos = listOf(
        Alumno(
            id = 1L,
            nie = "991122",
            nombreCompleto = "García López, Lucía",
            primerApellido = "García",
            segundoApellido = "López",
            nombre = "Lucía",
            unidad = "3ºA"
        ),
        Alumno(
            id = 2L,
            nie = "883344",
            nombreCompleto = "Martín Ruiz, Hugo",
            primerApellido = "Martín",
            segundoApellido = "Ruiz",
            nombre = "Hugo",
            unidad = "3ºA"
        )
    )

    private val actividad = ActividadEvaluacion(
        id = 10L,
        nombre = "Cuaderno Trimestre",
        area = "Matemáticas",
        curso = "3º",
        grupo = "3ºA",
        unidadSda = "SA2",
        criteriosCodigosJson = """["1.1.a","2.1.a"]"""
    )

    private val notas = listOf(
        NotaEvaluacion(
            id = 1L,
            alumnoNombre = "García López, Lucía",
            actividadId = 10L,
            area = "Matemáticas",
            curso = "3º",
            grupo = "3ºA",
            unidadSda = "SA2",
            criterioCodigo = "1.1.a",
            valor = 8.5
        ),
        NotaEvaluacion(
            id = 2L,
            alumnoNombre = "Martín Ruiz, Hugo",
            actividadId = 10L,
            area = "Matemáticas",
            curso = "3º",
            grupo = "3ºA",
            unidadSda = "SA2",
            criterioCodigo = "1.1.a",
            valor = 7.0
        )
    )

    @Test
    fun generarScriptVolcadoYDiagnosticoIncluyenMotoresClickYDatos() {
        val filas = SenecaWebAssistantHelper.construirFilasVolcado(
            alumnos = alumnos,
            actividad = actividad,
            criteriosActividad = listOf("1.1.a", "2.1.a"),
            notas = notas,
            formato = FormatoNotaSeneca.COMA
        )

        val scriptFill = SenecaWebAssistantHelper.generarScriptVolcado(
            filas = filas,
            actividadNombre = actividad.nombre,
            criterioSeleccionado = "1.1.a",
            criteriosActividad = listOf("1.1.a", "2.1.a"),
            columnaIndice = 0,
            mostrarToastEnPagina = false
        )
        assertTrue(scriptFill.contains("startVolcadoJob"))
        assertTrue(scriptFill.contains("activateAndFillCell"))
        assertTrue(scriptFill.contains("8,5"))
        assertTrue(scriptFill.contains("García López, Lucía"))

        val scriptDiag = SenecaWebAssistantHelper.generarScriptDiagnostico(
            filas = filas,
            actividadNombre = actividad.nombre,
            criterioSeleccionado = "1.1.a",
            criteriosActividad = listOf("1.1.a", "2.1.a")
        )
        assertTrue(scriptDiag.contains("diagnoseSenecaDom"))
        assertTrue(scriptDiag.contains("DIAGNOSE"))
    }

    @Test
    fun parsearEstadoJobVolcadoYResultadoConCeldasActivadas() {
        val rawInProgress = """
            "{\"id\":\"job1\",\"done\":false,\"processed\":1,\"total\":2,\"rellenados\":1,\"progressText\":\"Volcando 1/2 alumnos...\",\"result\":null}"
        """.trimIndent()
        val jobEnProgreso = SenecaWebAssistantHelper.parsearEstadoJobVolcado(rawInProgress)
        assertNotNull(jobEnProgreso)
        assertFalse(jobEnProgreso!!.done)
        assertEquals(1, jobEnProgreso.processed)
        assertEquals(2, jobEnProgreso.total)
        assertEquals("Volcando 1/2 alumnos...", jobEnProgreso.progressText)

        val rawDone = """
            "{\"id\":\"job1\",\"done\":true,\"processed\":2,\"total\":2,\"rellenados\":2,\"progressText\":\"Completado\",\"result\":{\"ok\":true,\"totalConNota\":2,\"rellenados\":2,\"sinNotaLocal\":0,\"noEncontrados\":[],\"multiplesColumnas\":false,\"maxColumnasDetectadas\":1,\"filasTablaDetectadas\":2,\"celdasActivadas\":2}}"
        """.trimIndent()
        val jobCompletado = SenecaWebAssistantHelper.parsearEstadoJobVolcado(rawDone)
        assertNotNull(jobCompletado)
        assertTrue(jobCompletado!!.done)
        assertNotNull(jobCompletado.result)
        assertEquals(2, jobCompletado.result!!.rellenados)
        assertEquals(2, jobCompletado.result!!.celdasActivadas)

        // parsearResultadoVolcado también soporta objeto job envuelto
        val resDirecto = SenecaWebAssistantHelper.parsearResultadoVolcado(rawDone)
        assertTrue(resDirecto.ok)
        assertEquals(2, resDirecto.celdasActivadas)
    }

    @Test
    fun parsearDiagnosticoExtraeResumenYContadores() {
        val rawDiag = """
            "{\"ok\":true,\"url\":\"https://seneca.juntadeandalucia.es\",\"docsCount\":2,\"blockedFrames\":1,\"tablesCount\":2,\"rowsMatchedStudents\":24,\"openInputsCount\":0,\"clickableCellsCount\":24,\"headersSample\":[\"alumno\",\"cuaderno trimestre\"],\"unmatchedSample\":[],\"summaryText\":\"Alumnos encontrados: 24/24\"}"
        """.trimIndent()
        val diag = SenecaWebAssistantHelper.parsearDiagnostico(rawDiag)
        assertTrue(diag.ok)
        assertEquals(2, diag.docsCount)
        assertEquals(1, diag.blockedFrames)
        assertEquals(24, diag.rowsMatchedStudents)
        assertEquals(24, diag.clickableCellsCount)
        assertEquals(listOf("alumno", "cuaderno trimestre"), diag.headersSample)
        assertEquals("Alumnos encontrados: 24/24", diag.summaryText)
    }
}
