package com.example

import com.example.data.model.ActividadEvaluacion
import com.example.data.model.CriterioEvaluacion
import com.example.util.ActividadEdicionHelper
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ActividadEdicionHelperTest {

    private val actividadBase = ActividadEvaluacion(
        id = 15L,
        nombre = "Lectura Oral",
        area = "Lengua",
        curso = "3º",
        grupo = "3ºA",
        unidadSda = "SA1",
        criteriosCodigosJson = """["1.1.a","1.2.a"]"""
    )

    @Test
    fun editarSinNotasActualizaNombreYCriteriosYCalculaDiferencias() {
        val plan = ActividadEdicionHelper.calcularPlanEdicion(
            actividad = actividadBase,
            nuevoNombre = "  Lectura Expresiva  ",
            nuevosCriterios = listOf("1.2.a", "2.1.a"),
            tieneNotasNumericas = false
        )

        assertFalse(plan.criteriosBloqueadosPorNotas)
        assertEquals("Lectura Expresiva", plan.actividadActualizada.nombre)
        assertEquals(listOf("1.2.a", "2.1.a"), plan.criteriosFinales)
        assertEquals(listOf("1.1.a"), plan.criteriosEliminados)
        assertEquals(listOf("2.1.a"), plan.criteriosAgregados)
        assertEquals("""["1.2.a","2.1.a"]""", plan.actividadActualizada.criteriosCodigosJson)
    }

    @Test
    fun editarConNotasSoloCambiaNombreYConservaCriterios() {
        val plan = ActividadEdicionHelper.calcularPlanEdicion(
            actividad = actividadBase,
            nuevoNombre = "Lectura Final",
            nuevosCriterios = listOf("9.9.z"),
            tieneNotasNumericas = true
        )

        assertTrue(plan.criteriosBloqueadosPorNotas)
        assertEquals("Lectura Final", plan.actividadActualizada.nombre)
        assertEquals("""["1.1.a","1.2.a"]""", plan.actividadActualizada.criteriosCodigosJson)
        assertEquals(listOf("1.1.a", "1.2.a"), plan.criteriosFinales)
        assertTrue(plan.criteriosEliminados.isEmpty())
        assertTrue(plan.criteriosAgregados.isEmpty())
    }

    @Test
    fun filtrarCriteriosIncluyeAsignadosFueraDeFiltro() {
        val catalogo = listOf(
            CriterioEvaluacion(area = "Lengua", curso = "3º", codigo = "1.1.a", competencia = "1", descripcion = "Criterio 3º"),
            CriterioEvaluacion(area = "Lengua", curso = "5º", codigo = "5.1.a", competencia = "5", descripcion = "Criterio 5º"),
            CriterioEvaluacion(area = "Matemáticas", curso = "3º", codigo = "2.1.a", competencia = "2", descripcion = "Criterio Mate")
        )
        val actConExtra = actividadBase.copy(criteriosCodigosJson = """["1.1.a","9.9.a"]""")

        val filtrados = ActividadEdicionHelper.filtrarCriteriosParaActividad(actConExtra, catalogo)
        val codigos = filtrados.map { it.codigo }

        assertTrue(codigos.contains("1.1.a"))
        assertTrue(codigos.contains("9.9.a"))
        assertFalse(codigos.contains("5.1.a"))
        assertFalse(codigos.contains("2.1.a"))
    }
}
