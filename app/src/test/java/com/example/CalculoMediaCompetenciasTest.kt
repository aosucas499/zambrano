package com.example

import com.example.data.model.Alumno
import com.example.data.model.CriterioEvaluacion
import com.example.data.model.NotaEvaluacion
import com.example.util.EvaluacionPdfExporter
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class CalculoMediaCompetenciasTest {

    @Test
    fun mediaGlobalAgrupaPorCompetenciaYAislaPorArea() {
        val alumno = Alumno(
            id = 1L,
            nombreCompleto = "López Ruiz, Ana",
            primerApellido = "López",
            segundoApellido = "Ruiz",
            nombre = "Ana",
            unidad = "5ºA",
            unidadNormalizada = "5A"
        )
        val criterios = listOf(
            CriterioEvaluacion(area = "Inglés", curso = "5º", ceNumero = "1", codigo = "1.1.a", descripcion = "", competencia = "1"),
            // Sin campo competencia -> respaldo en ceNumero
            CriterioEvaluacion(area = "Inglés", curso = "5º", ceNumero = "2", codigo = "2.1.a", descripcion = "", competencia = ""),
            // Sin competencia ni ceNumero -> respaldo en prefijo del código ("2")
            CriterioEvaluacion(area = "Inglés", curso = "5º", ceNumero = "", codigo = "2.2.a", descripcion = "", competencia = ""),
            CriterioEvaluacion(area = "Inglés", curso = "5º", ceNumero = "2", codigo = "2.3.a", descripcion = "", competencia = "2"),
            // Competencia 3 sin evaluar -> no entra en el promedio
            CriterioEvaluacion(area = "Inglés", curso = "5º", ceNumero = "3", codigo = "3.1.a", descripcion = "", competencia = "3")
        )
        val notas = listOf(
            NotaEvaluacion(alumnoNombre = alumno.nombreCompleto, actividadId = 1L, area = "Inglés", curso = "5º", grupo = "5ºA", unidadSda = "SA1", criterioCodigo = "1.1.a", valor = 10.0),
            NotaEvaluacion(alumnoNombre = alumno.nombreCompleto, actividadId = 2L, area = "Inglés", curso = "5º", grupo = "5ºA", unidadSda = "SA2", criterioCodigo = "1.1.a", valor = 8.0),
            // Nota de otra área con el mismo código -> debe ignorarse
            NotaEvaluacion(alumnoNombre = alumno.nombreCompleto, actividadId = 3L, area = "Matemáticas", curso = "5º", grupo = "5ºA", unidadSda = "SA1", criterioCodigo = "1.1.a", valor = 1.0),
            NotaEvaluacion(alumnoNombre = alumno.nombreCompleto, actividadId = 1L, area = "Inglés", curso = "5º", grupo = "5ºA", unidadSda = "SA1", criterioCodigo = "2.1.a", valor = 3.0),
            NotaEvaluacion(alumnoNombre = alumno.nombreCompleto, actividadId = 1L, area = "Inglés", curso = "5º", grupo = "5ºA", unidadSda = "SA1", criterioCodigo = "2.2.a", valor = 3.0),
            NotaEvaluacion(alumnoNombre = alumno.nombreCompleto, actividadId = 1L, area = "Inglés", curso = "5º", grupo = "5ºA", unidadSda = "SA1", criterioCodigo = "2.3.a", valor = 3.0)
        )

        val fila = EvaluacionPdfExporter.calcularFilasGlobales(listOf(alumno), criterios, notas).single()
        // CE1 = (10+8)/2 = 9.0, CE2 = (3+3+3)/3 = 3.0 -> Media global = (9+3)/2 = 6.0 (NO media plana 4.5)
        assertEquals(9.0, fila.mediasCriterios["1.1.a"] ?: -1.0, 0.0001)
        assertEquals(6.0, fila.mediaGlobal ?: -1.0, 0.0001)

        val filaVacia = EvaluacionPdfExporter.calcularFilasGlobales(listOf(alumno), criterios, emptyList()).single()
        assertNull(filaVacia.mediaGlobal)
    }

    @Test
    fun claveCompetenciaUsaRespaldosCorrectamente() {
        assertEquals("4", EvaluacionPdfExporter.claveCompetencia(
            CriterioEvaluacion(area = "Lengua", curso = "5º", ceNumero = "1", codigo = "2.1.a", descripcion = "", competencia = "4")
        ))
        assertEquals("3", EvaluacionPdfExporter.claveCompetencia(
            CriterioEvaluacion(area = "Lengua", curso = "5º", ceNumero = "3", codigo = "2.1.a", descripcion = "", competencia = "")
        ))
        assertEquals("5", EvaluacionPdfExporter.claveCompetencia(
            CriterioEvaluacion(area = "Lengua", curso = "5º", ceNumero = "", codigo = "5.2.b", descripcion = "", competencia = "")
        ))
    }
}
