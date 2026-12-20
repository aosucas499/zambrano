package com.example

import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import com.example.data.model.CriterioEvaluacion
import com.example.data.model.NotaEvaluacion
import com.example.util.EvaluacionPdfExporter
import com.example.util.FormatoNotaSeneca
import com.example.util.SenecaCsvExporter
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

    @Test
    fun escaneoColumnasRealesAbrirAlumnoYParseoDeModos() {
        val filas = SenecaWebAssistantHelper.construirFilasVolcado(
            alumnos = alumnos,
            actividad = actividad,
            criteriosActividad = listOf("1.1.a", "2.1.a"),
            notas = notas,
            formato = FormatoNotaSeneca.COMA
        )

        val scanJs = SenecaWebAssistantHelper.generarScriptEscaneoColumnas(
            filas = filas,
            actividadNombre = "Escucha 1",
            criterioSeleccionado = "1.1.a",
            criteriosActividad = listOf("1.1.a", "2.1.a")
        )
        assertTrue(scanJs.contains("SCAN_COLUMNS"))
        assertTrue(scanJs.contains("scanSenecaScreen"))

        val openJs = SenecaWebAssistantHelper.generarScriptAbrirAlumno(
            filas = filas,
            actividadNombre = "Escucha 1",
            criterioSeleccionado = "1.1.a",
            criteriosActividad = listOf("1.1.a", "2.1.a"),
            columnaIndice = 1,
            nombreAlumnoObjetivo = "García López, Lucía"
        )
        assertTrue(openJs.contains("OPEN_STUDENT"))
        assertTrue(openJs.contains("openStudentCellInGrid"))
        assertTrue(openJs.contains("García López, Lucía"))

        val rawScan = """
            "{\"modoPantalla\":\"NAVEGACION_POR_ALUMNO\",\"alumnosEnTabla\":21,\"alumnoDetectadoEnFicha\":null,\"columnas\":[{\"indice\":1,\"titulo\":\"Situación de Aprendizaje 1 · Escucha 1\",\"headerNorm\":\"situacion de aprendizaje 1 escucha 1\",\"tipo\":\"NAVEGACION\",\"coincideSugerido\":true},{\"indice\":2,\"titulo\":\"Situación de Aprendizaje 1 · Lectura 1\",\"headerNorm\":\"situacion de aprendizaje 1 lectura 1\",\"tipo\":\"NAVEGACION\",\"coincideSugerido\":false}]}"
        """.trimIndent()
        val scan = SenecaWebAssistantHelper.parsearEscaneoPantalla(rawScan)
        assertNotNull(scan)
        assertEquals(SenecaWebAssistantHelper.MODO_NAVEGACION_ALUMNO, scan!!.modoPantalla)
        assertEquals(21, scan.alumnosEnTabla)
        assertEquals(2, scan.columnas.size)
        assertEquals("Situación de Aprendizaje 1 · Escucha 1", scan.columnas[0].titulo)
        assertTrue(scan.columnas[0].coincideSugerido)
        assertEquals("NAVEGACION", scan.columnas[0].tipo)

        val rawFicha = """
            "{\"done\":true,\"processed\":1,\"total\":1,\"rellenados\":1,\"progressText\":\"Completado\",\"result\":{\"ok\":true,\"totalConNota\":1,\"rellenados\":1,\"sinNotaLocal\":0,\"noEncontrados\":[],\"multiplesColumnas\":false,\"maxColumnasDetectadas\":1,\"filasTablaDetectadas\":1,\"celdasActivadas\":0,\"modoPantalla\":\"FICHA_ALUMNO\",\"alumnoDetectadoEnFicha\":\"García López, Lucía\",\"notaEnFicha\":\"8,5\",\"puedeAvanzarEnFicha\":true}}"
        """.trimIndent()
        val fichaRes = SenecaWebAssistantHelper.parsearResultadoVolcado(rawFicha)
        assertTrue(fichaRes.ok)
        assertEquals(SenecaWebAssistantHelper.MODO_FICHA_ALUMNO, fichaRes.modoPantalla)
        assertEquals("García López, Lucía", fichaRes.alumnoDetectadoEnFicha)
        assertEquals("8,5", fichaRes.notaEnFicha)
        assertTrue(fichaRes.puedeAvanzarEnFicha)
    }

    @Test
    fun modalSiguienteYVolcarYDiagnosticoConModalSuperpuesto() {
        val filas = SenecaWebAssistantHelper.construirFilasVolcado(
            alumnos = alumnos,
            actividad = actividad,
            criteriosActividad = listOf("1.1.a", "2.1.a"),
            notas = notas,
            formato = FormatoNotaSeneca.COMA
        )

        val scriptNext = SenecaWebAssistantHelper.generarScriptSiguienteYVolcar(
            filas = filas,
            actividadNombre = "Hablar 1",
            criterioSeleccionado = "1.1.a",
            criteriosActividad = listOf("1.1.a", "2.1.a"),
            columnaIndice = 0,
            mostrarToastEnPagina = false
        )
        assertTrue(scriptNext.contains("NEXT_AND_FILL_MODAL"))
        assertTrue(scriptNext.contains("startSiguienteYVolcarJob"))
        assertTrue(scriptNext.contains("findActiveStudentModal"))
        assertTrue(scriptNext.contains("findModalNextButton"))

        val rawScanModal = """
            "{\"modoPantalla\":\"FICHA_ALUMNO\",\"alumnosEnTabla\":1,\"alumnoDetectadoEnFicha\":\"García López, Lucía\",\"puedeAvanzarEnFicha\":true,\"columnas\":[]}"
        """.trimIndent()
        val scanModal = SenecaWebAssistantHelper.parsearEscaneoPantalla(rawScanModal)
        assertNotNull(scanModal)
        assertEquals(SenecaWebAssistantHelper.MODO_FICHA_ALUMNO, scanModal!!.modoPantalla)
        assertEquals("García López, Lucía", scanModal.alumnoDetectadoEnFicha)
        assertTrue(scanModal.puedeAvanzarEnFicha)

        val rawDiagModal = """
            "{\"ok\":true,\"url\":\"https://seneca.juntadeandalucia.es\",\"docsCount\":1,\"blockedFrames\":0,\"tablesCount\":1,\"rowsMatchedStudents\":1,\"openInputsCount\":1,\"clickableCellsCount\":0,\"modoPantalla\":\"FICHA_ALUMNO\",\"alumnoDetectadoEnFicha\":\"García López, Lucía\",\"puedeAvanzarEnFicha\":false,\"columnasDetectadas\":[],\"headersSample\":[],\"unmatchedSample\":[],\"summaryText\":\"Modal/ficha individual detectado\"}"
        """.trimIndent()
        val diagModal = SenecaWebAssistantHelper.parsearDiagnostico(rawDiagModal)
        assertTrue(diagModal.ok)
        assertEquals(SenecaWebAssistantHelper.MODO_FICHA_ALUMNO, diagModal.modoPantalla)
        assertEquals("García López, Lucía", diagModal.alumnoDetectadoEnFicha)
        assertFalse(diagModal.puedeAvanzarEnFicha)
    }

    @Test
    fun exportarCsvGlobalYVolcadoDirectoCriterios() {
        val criterios = listOf(
            CriterioEvaluacion(
                id = 1L,
                area = "Matemáticas",
                curso = "3º",
                ceNumero = "1",
                codigo = "1.1.a",
                descripcion = "Interpretar \"problemas\" sencillos de la vida cotidiana"
            ),
            CriterioEvaluacion(
                id = 2L,
                area = "Matemáticas",
                curso = "3º",
                ceNumero = "2",
                codigo = "2.1.a",
                descripcion = "Resolver operaciones básicas con fluidez"
            )
        )
        val notasMultiples = listOf(
            NotaEvaluacion(
                id = 1L,
                alumnoNombre = "García López, Lucía",
                actividadId = 10L,
                area = "Matemáticas",
                curso = "3º",
                grupo = "3ºA",
                unidadSda = "SA1",
                criterioCodigo = "1.1.a",
                valor = 8.0
            ),
            NotaEvaluacion(
                id = 2L,
                alumnoNombre = "García López, Lucía",
                actividadId = 11L,
                area = "Matemáticas",
                curso = "3º",
                grupo = "3ºA",
                unidadSda = "SA2",
                criterioCodigo = "1.1.a",
                valor = 9.0
            ),
            NotaEvaluacion(
                id = 3L,
                alumnoNombre = "García López, Lucía",
                actividadId = 10L,
                area = "Matemáticas",
                curso = "3º",
                grupo = "3ºA",
                unidadSda = "SA1",
                criterioCodigo = "2.1.a",
                valor = 7.0
            )
        )

        val filasGlobales = EvaluacionPdfExporter.calcularFilasGlobales(alumnos, criterios, notasMultiples)
        val (tsv, csv) = SenecaCsvExporter.construirDatosSenecaGlobal(criterios, filasGlobales)

        assertTrue(csv.startsWith("\uFEFF"))
        assertTrue(tsv.startsWith("Apellidos, Nombre\tMedia Global\t1.1.a\t2.1.a\n"))
        assertTrue(csv.startsWith("\uFEFF\"Apellidos, Nombre\";\"Media Global\";\"1.1.a\";\"2.1.a\"\n"))
        assertFalse(tsv.contains("Interpretar"))
        assertTrue(tsv.contains("García López, Lucía\t7,75\t8,5\t7,0"))
        assertTrue(csv.contains("\"García López, Lucía\";\"7,75\";\"8,5\";\"7,0\""))
        assertTrue(tsv.contains("Martín Ruiz, Hugo\t—\t—\t—"))

        val (actsGlobales, notasGlobales) = SenecaWebAssistantHelper.prepararDatosAsistenteGlobal(
            area = "Matemáticas",
            curso = "3º",
            grupo = "3ºA",
            criterios = criterios,
            filasGlobales = filasGlobales
        )
        assertEquals(1, actsGlobales.size)
        assertEquals("GLOBAL", actsGlobales[0].unidadSda)
        assertEquals(SenecaWebAssistantHelper.GLOBAL_VIRTUAL_ACTIVIDAD_ID, actsGlobales[0].id)

        val filasVolcado = SenecaWebAssistantHelper.construirFilasVolcado(
            alumnos = alumnos,
            actividad = actsGlobales[0],
            criteriosActividad = listOf("1.1.a", "2.1.a"),
            notas = notasGlobales,
            formato = FormatoNotaSeneca.COMA
        )
        val lucia = filasVolcado.first { it.alumno.id == 1L }
        assertEquals("8,5", lucia.notasPorCriterio["1.1.a"])
        assertEquals("7,0", lucia.notasPorCriterio["2.1.a"])

        val js = SenecaWebAssistantHelper.generarScriptVolcado(
            filas = filasVolcado,
            actividadNombre = actsGlobales[0].nombre,
            criterioSeleccionado = "1.1.a",
            criteriosActividad = listOf("1.1.a", "2.1.a")
        )
        assertTrue(js.contains("8,5"))
        assertTrue(js.contains("García López, Lucía"))
    }

    @Test
    fun modalCasillasCriteriosYDiagnosticoEnriquecido() {
        val engine = SenecaWebAssistantHelper.buildCoreEngineJs()
        assertTrue(engine.contains("X_CRIEVACOMBAS_"))
        assertTrue(engine.contains("MODALTAREA"))
        assertTrue(engine.contains("parseSenecaAreaCodes"))
        assertTrue(engine.contains("isCommentOrObservationControl"))
        assertTrue(engine.contains("collectModalGradeControls"))
        assertTrue(engine.contains("describeModalControls"))
        assertTrue(engine.contains("Casillas modal:"))
        assertTrue(engine.contains("aria-autocomplete"))
    }

    @Test
    fun autoVolcarGuardarYContinuarYAvisoTick() {
        assertEquals(FormatoNotaSeneca.COMA, FormatoNotaSeneca.entries.first())

        val engine = SenecaWebAssistantHelper.buildCoreEngineJs()
        assertTrue(engine.contains("CFG.criterioSeleccionado === '__ALL__' && Array.isArray(CFG.criteriosActividad)"))
        assertFalse(engine.contains("autoGuardarModal"))
        assertTrue(engine.contains("isVisibleFast"))
        assertTrue(engine.contains("prepareStudentsCache"))
        assertTrue(engine.contains("readActiveModalStudentFast"))
        assertTrue(engine.contains("findModalSaveAndContinueButton"))
        assertTrue(engine.contains("findModalExitButton"))
        assertTrue(engine.contains("saveLastAndExitThenFinish"))
        assertTrue(engine.contains("guardadoModalPulsado"))
        assertTrue(engine.contains("salirModalPulsado"))
        assertTrue(engine.contains("requiereConfirmacionTick"))
        assertTrue(engine.contains("tick (✓)"))
        assertTrue(engine.contains("8000"))

        val jsAuto = SenecaWebAssistantHelper.generarScriptAutoModal(
            filas = emptyList(),
            actividadNombre = "Actividad 1",
            criterioSeleccionado = "1.4.a",
            criteriosActividad = listOf("1.4.a")
        )
        assertTrue(jsAuto.contains("AUTO_FILL_MODAL"))
        assertFalse(jsAuto.contains("autoGuardarModal"))

        val raw = """
            {"done":true,"processed":3,"total":3,"rellenados":2,"progressText":"Completado","result":{"ok":true,"totalConNota":2,"rellenados":2,"sinNotaLocal":1,"noEncontrados":[],"multiplesColumnas":false,"maxColumnasDetectadas":0,"filasTablaDetectadas":3,"celdasActivadas":0,"modoPantalla":"MULTI_ALUMNO","esLoteFichas":true,"guardadoModalPulsado":true,"salirModalPulsado":true,"requiereConfirmacionTick":true}}
        """.trimIndent()
        val job = SenecaWebAssistantHelper.parsearEstadoJobVolcado(raw)
        assertNotNull(job)
        val res = job!!.result
        assertNotNull(res)
        assertTrue(res!!.esLoteFichas)
        assertTrue(res.guardadoModalPulsado)
        assertTrue(res.salirModalPulsado)
        assertTrue(res.requiereConfirmacionTick)
        assertEquals(1, res.sinNotaLocal)
    }
}
