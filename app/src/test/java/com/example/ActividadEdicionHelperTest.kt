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

    @Test
    fun unicidadPorGrupoYSdaIgnoraMayusculasEspaciosYPermiteOtroGrupoOOtraSda() {
        val existentes = listOf(
            actividadBase.copy(id = 1L, nombre = "Control Tema 1", grupo = "1ºA", unidadSda = "SA1"),
            actividadBase.copy(id = 2L, nombre = "Lectura", grupo = "1ºA", unidadSda = "SA1")
        )

        // Mismo grupo y SdA con espacios/minúsculas -> conflicto
        assertTrue(
            ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = existentes,
                nombre = "  control   tema  1 ",
                grupo = "1ºA",
                unidadSda = "SA1"
            )
        )

        // Mismo nombre al editar la propia actividad (excluirActividadId = 1L) -> permitido
        assertFalse(
            ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = existentes,
                nombre = "Control Tema 1",
                grupo = "1ºA",
                unidadSda = "SA1",
                excluirActividadId = 1L
            )
        )

        // Otro grupo paralelo en la misma SdA (1ºB, SA1) -> permitido
        assertFalse(
            ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = existentes,
                nombre = "Control Tema 1",
                grupo = "1ºB",
                unidadSda = "SA1"
            )
        )

        // Mismo grupo en distinta SdA (1ºA, SA2) -> permitido
        assertFalse(
            ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = existentes,
                nombre = "Control Tema 1",
                grupo = "1ºA",
                unidadSda = "SA2"
            )
        )
    }

    @Test
    fun calcularSiguienteSdaAvanzaHastaSa12YSeDetieneEnSa12() {
        assertEquals("SA2", ActividadEdicionHelper.calcularSiguienteSda("SA1"))
        assertEquals("SA5", ActividadEdicionHelper.calcularSiguienteSda("SA4"))
        assertEquals("SA12", ActividadEdicionHelper.calcularSiguienteSda("SA11"))
        assertEquals(null, ActividadEdicionHelper.calcularSiguienteSda("SA12"))
        assertEquals(null, ActividadEdicionHelper.calcularSiguienteSda("sin_numero"))
    }

    @Test
    fun filtrarActividadesFiltraPorGrupoAreaYSdaYSoportaComodinTodos() {
        val lista = listOf(
            actividadBase.copy(id = 1L, nombre = "A1", grupo = "1ºA", area = "Inglés", unidadSda = "SA1"),
            actividadBase.copy(id = 2L, nombre = "A2", grupo = "1ºA", area = "Inglés", unidadSda = "SA4"),
            actividadBase.copy(id = 3L, nombre = "A3", grupo = "1ºB", area = "Inglés", unidadSda = "SA4"),
            actividadBase.copy(id = 4L, nombre = "A4", grupo = "1ºA", area = "Lengua", unidadSda = "SA4")
        )

        val exacto = ActividadEdicionHelper.filtrarActividades(lista, " 1ºa ", "inglés", "SA4")
        assertEquals(listOf(2L), exacto.map { it.id })

        val todasSda = ActividadEdicionHelper.filtrarActividades(lista, "1ºA", "Inglés", "Todas")
        assertEquals(listOf(1L, 2L), todasSda.map { it.id })

        val todasAreas = ActividadEdicionHelper.filtrarActividades(lista, "1ºA", "", "SA4")
        assertEquals(listOf(2L, 4L), todasAreas.map { it.id })

        val sinFiltros = ActividadEdicionHelper.filtrarActividades(lista, "Todos", "Todas", null)
        assertEquals(listOf(1L, 2L, 3L, 4L), sinFiltros.map { it.id })
    }
}
