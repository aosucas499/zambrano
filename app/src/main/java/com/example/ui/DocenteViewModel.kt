package com.example.ui

import android.app.Application
import android.content.Context
import android.net.Uri
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.example.data.AppDatabase
import com.example.data.DocenteRepository
import com.example.data.model.ActividadEvaluacion
import com.example.data.model.Alumno
import com.example.data.model.CompaneroCen
import com.example.data.model.CriterioEvaluacion
import com.example.data.model.DiarioClase
import com.example.data.model.HorarioSlot
import com.example.data.model.NotaEvaluacion
import com.example.data.model.RegistroConducta
import com.example.util.BackupManager
import com.example.util.CsvParser
import com.example.util.DateUtils
import com.example.util.EvaluacionPdfExporter
import com.example.util.PdfExporter
import com.example.util.SenecaCsvExporter
import com.example.util.SenecaCsvImporter
import com.example.util.ShareUtils
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import java.io.InputStream
import java.time.LocalDate
import java.time.LocalTime
import java.time.format.DateTimeFormatter

data class AlumnoConConducta(
    val alumno: Alumno,
    val positivosHoy: Int = 0,
    val negativosHoy: Int = 0
)

data class DocenteUiState(
    val fechaSeleccionada: LocalDate = LocalDate.now(),
    val esFinDeSemana: Boolean = DateUtils.esFinDeSemana(LocalDate.now()),
    val diaHorarioTab: Int = 1, // 1=Lunes .. 5=Viernes
    val docenteActivo: String = "Miguel de Cervantes",
    val listaDocentes: List<String> = emptyList(),
    val unidadSeleccionada: String = "",
    val busquedaAlumnos: String = "",
    val busquedaCompaneros: String = "",
    val claseEnEdicion: DiarioClase? = null,
    val slotEnEdicion: HorarioSlot? = null,
    val esNuevoSlot: Boolean = false,
    val mostrarAjustesHorarioDialog: Boolean = false,
    val alumnoParaObservacion: Alumno? = null,
    val alumnoDetalle: Alumno? = null,
    val unidadesParaSeleccion: List<String> = emptyList(),
    val unidadesMarcadas: Set<String> = emptySet(),
    val bytesPendientesAlumnos: ByteArray? = null,
    val docentesParaSeleccionFet: List<String> = emptyList(),
    val bytesPendientesFet: ByteArray? = null,
    val snackbarMensaje: String? = null,
    val estaCargando: Boolean = false,

    // Variables de Evaluación LOMLOE
    val evaluacionModo: String = "GLOBAL", // "GLOBAL" (Sábana) o "SDA" (Actividades)
    val evaluacionUnidadSda: String = "SA1", // "SA1" .. "SA12"
    val evaluacionCursoSeleccionado: String = "",
    val evaluacionAreaSeleccionada: String = "",
    val mostrarDialogoNuevaActividad: Boolean = false,
    val mostrarGestionActividadesDialog: Boolean = false,
    val mostrarAsistenteSenecaWeb: Boolean = false,
    val asistenteSenecaModoGlobal: Boolean = false,
    val actividadParaCalificar: ActividadEvaluacion? = null,
    val alumnoParaCalificar: Alumno? = null,
    val asignacionesUnidadesAreas: Map<String, Set<String>> = emptyMap(),
    val todasLasAreasCatalogo: List<String> = listOf("Cono", "Ed. Artística", "Ed. Física", "Francés", "Inglés", "Lengua", "Matemáticas")
)

@OptIn(ExperimentalCoroutinesApi::class)
class DocenteViewModel(application: Application) : AndroidViewModel(application) {

    private val db = AppDatabase.getInstance(application)
    private val repository: DocenteRepository = DocenteRepository(
        db.horarioDao(),
        db.diarioDao(),
        db.alumnoDao(),
        db.conductaDao(),
        db.companeroDao(),
        db.configuracionDao(),
        db.evaluacionDao()
    )

    private val _uiState = MutableStateFlow(DocenteUiState())
    val uiState: StateFlow<DocenteUiState> = _uiState.asStateFlow()

    private val _fechaFlow = MutableStateFlow(LocalDate.now())
    private val _docenteFlow = MutableStateFlow("Miguel de Cervantes")
    private val _unidadFlow = MutableStateFlow("")

    val clasesDelDia: StateFlow<List<DiarioClase>> = _fechaFlow
        .flatMapLatest { fecha ->
            val iso = fecha.format(DateUtils.isoFormatter)
            repository.getClasesPorFecha(iso)
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5000),
            initialValue = emptyList()
        )

    val todosLosSlots: StateFlow<List<HorarioSlot>> = _docenteFlow
        .flatMapLatest { doc ->
            repository.getSlotsPorDocente(doc)
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5000),
            initialValue = emptyList()
        )

    val listaDocentes: StateFlow<List<String>> = repository.todosLosDocentes
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val todasLasUnidades: StateFlow<List<String>> = repository.todasLasUnidades
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val totalCompletadas: StateFlow<Int> = repository.totalCompletadas
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    val totalClases: StateFlow<Int> = repository.totalClases
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    val totalPositivosGlobal: StateFlow<Int> = repository.totalPositivosGlobal
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    val totalNegativosGlobal: StateFlow<Int> = repository.totalNegativosGlobal
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    val todosLosCompaneros: StateFlow<List<CompaneroCen>> = repository.todosLosCompaneros
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    // Alumnos filtrados según unidad actual y búsqueda
    val alumnosDeUnidad: StateFlow<List<Alumno>> = combine(_unidadFlow, _uiState) { unidad, state ->
        Pair(unidad, state.busquedaAlumnos)
    }.flatMapLatest { (unidad, query) ->
        if (unidad.isBlank()) {
            repository.todosLosAlumnos
        } else {
            repository.getAlumnosPorUnidad(unidad)
        }
    }.combine(_uiState) { lista, state ->
        val query = state.busquedaAlumnos.trim().lowercase()
        if (query.isBlank()) {
            lista
        } else {
            lista.filter {
                it.nombreCompleto.lowercase().contains(query) ||
                        it.unidad.lowercase().contains(query)
            }
        }
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val detalleRegistrosAlumno: StateFlow<List<RegistroConducta>> = _uiState
        .map { it.alumnoDetalle }
        .distinctUntilChanged()
        .flatMapLatest { alumno ->
            if (alumno == null) flowOf(emptyList())
            else repository.getRegistrosPorAlumno(alumno.id)
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val detallePositivosTotal: StateFlow<Int> = _uiState
        .map { it.alumnoDetalle }
        .distinctUntilChanged()
        .flatMapLatest { alumno ->
            if (alumno == null) flowOf(0)
            else repository.getPositivosTotal(alumno.id)
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    val detalleNegativosTotal: StateFlow<Int> = _uiState
        .map { it.alumnoDetalle }
        .distinctUntilChanged()
        .flatMapLatest { alumno ->
            if (alumno == null) flowOf(0)
            else repository.getNegativosTotal(alumno.id)
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), 0)

    // ==========================================
    // ESTADOS Y FLUJOS DE EVALUACIÓN LOMLOE
    // ==========================================

    val todosLosCriterios: StateFlow<List<CriterioEvaluacion>> = repository.todosLosCriterios
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val todasLasActividades: StateFlow<List<ActividadEvaluacion>> = repository.todasLasActividades
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    val actividadesConNotasIds: StateFlow<Set<Long>> = repository.todasLasNotasEvaluacion
        .map { notas ->
            notas.asSequence()
                .filter { it.valor != null }
                .map { it.actividadId }
                .toSet()
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptySet())

    // Grupos/Cursos disponibles extraídos EXCLUSIVAMENTE del alumnado importado (unidad de RegAlum/RegMisAlu), nunca del horario
    val cursosEvaluacionDisponibles: StateFlow<List<String>> = combine(
        repository.todasLasUnidades,
        repository.todosLosAlumnos
    ) { unidades, alumnos ->
        val deUnidades = unidades.map { it.trim() }.filter { it.isNotBlank() }
        val deAlumnos = alumnos.map { it.unidad.trim() }.filter { it.isNotBlank() }
        (deUnidades + deAlumnos).distinct().sorted()
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    // Materias/Áreas disponibles: si el grupo seleccionado tiene áreas asignadas personalizadas, muestra sólo esas; si no, todas las del catálogo
    val areasEvaluacionDisponibles: StateFlow<List<String>> = combine(
        todosLosCriterios,
        _uiState,
        cursosEvaluacionDisponibles
    ) { criterios, state, cursos ->
        val curso = if (state.evaluacionCursoSeleccionado.isNotBlank()) {
            state.evaluacionCursoSeleccionado.trim()
        } else {
            cursos.firstOrNull()?.trim() ?: ""
        }
        val asignadas = state.asignacionesUnidadesAreas[curso]
        if (!asignadas.isNullOrEmpty()) {
            asignadas.toList().sorted()
        } else {
            val areas = criterios.map { it.area.trim() }.filter { it.isNotBlank() }.distinct().sorted()
            if (areas.isNotEmpty()) areas else listOf("Cono", "Ed. Artística", "Ed. Física", "Francés", "Inglés", "Lengua", "Matemáticas")
        }
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    // Alumnos del curso/grupo seleccionado para evaluar (basado estrictamente en la unidad del alumnado importado)
    val alumnosEvaluacion: StateFlow<List<Alumno>> = combine(
        repository.todosLosAlumnos,
        _uiState,
        cursosEvaluacionDisponibles
    ) { alumnos, state, cursos ->
        val curso = if (state.evaluacionCursoSeleccionado.isNotBlank()) {
            state.evaluacionCursoSeleccionado.trim()
        } else {
            cursos.firstOrNull()?.trim() ?: ""
        }
        val filtrados = if (curso.isBlank()) {
            alumnos
        } else {
            alumnos.filter {
                it.unidad.equals(curso, ignoreCase = true) ||
                it.unidadNormalizada.equals(curso, ignoreCase = true)
            }
        }
        filtrados.sortedWith(
            compareBy<Alumno> { it.primerApellido.lowercase() }
                .thenBy { it.segundoApellido.lowercase() }
                .thenBy { it.nombre.lowercase() }
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    // Criterios filtrados para el área y nivel actual
    val criteriosEvaluacionFiltrados: StateFlow<List<CriterioEvaluacion>> = combine(
        todosLosCriterios,
        _uiState,
        cursosEvaluacionDisponibles,
        areasEvaluacionDisponibles
    ) { criterios, state, cursos, areas ->
        val areaSeleccionada = if (state.evaluacionAreaSeleccionada.isNotBlank()) {
            state.evaluacionAreaSeleccionada.trim()
        } else {
            areas.firstOrNull()?.trim() ?: "Lengua"
        }
        val cursoSeleccionado = if (state.evaluacionCursoSeleccionado.isNotBlank()) {
            state.evaluacionCursoSeleccionado.trim()
        } else {
            cursos.firstOrNull()?.trim() ?: ""
        }
        val numCurso = CsvParser.extraerCursoNumero(cursoSeleccionado)
        val numBuscado = Regex("""(\d+)""").find(numCurso)?.value ?: ""

        val filtrados = criterios.filter { crit ->
            val coincideArea = if (areaSeleccionada.isBlank()) true else {
                crit.area.equals(areaSeleccionada, ignoreCase = true) ||
                        CsvParser.casarAreaConCatalogo(crit.area).equals(CsvParser.casarAreaConCatalogo(areaSeleccionada), ignoreCase = true)
            }
            val numCrit = Regex("""(\d+)""").find(crit.curso)?.value ?: ""
            coincideArea && (numBuscado.isBlank() || numCrit == numBuscado)
        }
        if (filtrados.isNotEmpty()) {
            filtrados.sortedBy { it.codigo }
        } else {
            // Si el nombre de grupo no tiene número explícito, mostrar los criterios del área seleccionada
            criterios.filter { crit ->
                if (areaSeleccionada.isBlank()) true else {
                    crit.area.equals(areaSeleccionada, ignoreCase = true) ||
                            CsvParser.casarAreaConCatalogo(crit.area).equals(CsvParser.casarAreaConCatalogo(areaSeleccionada), ignoreCase = true)
                }
            }.sortedBy { it.codigo }
        }
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    // Actividades para la SdA actual
    val actividadesSdaActual: StateFlow<List<ActividadEvaluacion>> = combine(
        todasLasActividades,
        _uiState
    ) { actividades, state ->
        actividades.filter { act ->
            act.unidadSda == state.evaluacionUnidadSda &&
            (state.evaluacionCursoSeleccionado.isBlank() || act.grupo.equals(state.evaluacionCursoSeleccionado, ignoreCase = true)) &&
            (state.evaluacionAreaSeleccionada.isBlank() || act.area.equals(state.evaluacionAreaSeleccionada, ignoreCase = true))
        }
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    // Notas de evaluación de los alumnos
    val notasClaseActual: StateFlow<List<NotaEvaluacion>> = repository.todasLasNotasEvaluacion
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5000), emptyList())

    init {
        viewModelScope.launch {
            // Inicializar base de datos con assets si está vacía
            repository.inicializarDatosSiVacio(getApplication())
            // Precargar criterios oficiales de CE-Primaria
            repository.asegurarCriteriosPrecargados(getApplication())

            val doc = repository.getDocenteActivoConfig()
            _docenteFlow.value = doc
            _uiState.value = _uiState.value.copy(docenteActivo = doc)

            // Cargar asignaciones de áreas por unidad guardadas previamente
            val asignacionesGuardadas = repository.getAsignacionesUnidadesAreas()
            if (asignacionesGuardadas.isNotEmpty()) {
                _uiState.value = _uiState.value.copy(asignacionesUnidadesAreas = asignacionesGuardadas)
            }

            // Cargar lista de docentes disponibles
            launch {
                listaDocentes.collect { docs ->
                    if (docs.isNotEmpty()) {
                        _uiState.value = _uiState.value.copy(listaDocentes = docs)
                    }
                }
            }

            // Seleccionar primer curso y área para evaluación cuando estén disponibles
            launch {
                cursosEvaluacionDisponibles.collect { cursos ->
                    if (cursos.isNotEmpty() && _uiState.value.evaluacionCursoSeleccionado.isBlank()) {
                        _uiState.value = _uiState.value.copy(evaluacionCursoSeleccionado = cursos.first())
                    }
                }
            }
            launch {
                areasEvaluacionDisponibles.collect { areas ->
                    if (areas.isNotEmpty()) {
                        val actual = _uiState.value.evaluacionAreaSeleccionada
                        if (actual.isBlank() || !areas.contains(actual)) {
                            _uiState.value = _uiState.value.copy(evaluacionAreaSeleccionada = areas.first())
                        }
                    }
                }
            }
        }

        // Mantener "Todas" por defecto para ver la totalidad del alumnado cargado (300+ alumnos)
        val hoy = LocalDate.now()
        seleccionarFecha(hoy)
    }

    private fun determinarUnidadPorHoraActual(unidadesDisponibles: List<String>) {
        val ahora = LocalTime.now()
        val diaSemana = LocalDate.now().dayOfWeek.value
        val slots = todosLosSlots.value

        val slotActual = slots.firstOrNull { slot ->
            slot.diaSemana == diaSemana && estaEnRango(ahora, slot.horaInicio, slot.horaFin)
        }

        if (slotActual != null) {
            val normGrupo = CsvParser.normalizarUnidad(slotActual.grupo)
            val encontrada = unidadesDisponibles.firstOrNull {
                CsvParser.normalizarUnidad(it).equals(normGrupo, ignoreCase = true) ||
                        it.contains(slotActual.grupo, ignoreCase = true)
            }
            if (encontrada != null) {
                seleccionarUnidad(encontrada)
                return
            }
        }

        if (unidadesDisponibles.isNotEmpty()) {
            seleccionarUnidad(unidadesDisponibles.first())
        }
    }

    private fun estaEnRango(hora: LocalTime, inicioStr: String, finStr: String): Boolean {
        return try {
            val inicio = LocalTime.parse(inicioStr)
            val fin = LocalTime.parse(finStr)
            !hora.isBefore(inicio) && hora.isBefore(fin)
        } catch (_: Exception) {
            false
        }
    }

    fun seleccionarDocente(docente: String) {
        viewModelScope.launch {
            repository.setDocenteActivoConfig(docente)
            _docenteFlow.value = docente
            _uiState.value = _uiState.value.copy(docenteActivo = docente)
            // Sincronizar fecha activa con el nuevo horario del docente
            repository.sincronizarDiaLectivo(_uiState.value.fechaSeleccionada, docente)
        }
    }

    fun seleccionarUnidad(unidad: String) {
        _unidadFlow.value = unidad
        _uiState.value = _uiState.value.copy(unidadSeleccionada = unidad)
    }

    fun setBusquedaAlumnos(query: String) {
        _uiState.value = _uiState.value.copy(busquedaAlumnos = query)
    }

    fun setBusquedaCompaneros(query: String) {
        _uiState.value = _uiState.value.copy(busquedaCompaneros = query)
    }

    fun navegarAUnidadDeClase(grupo: String) {
        val norm = CsvParser.normalizarUnidad(grupo)
        val unidades = todasLasUnidades.value
        val encontrada = unidades.firstOrNull {
            CsvParser.normalizarUnidad(it).equals(norm, ignoreCase = true) ||
                    it.contains(grupo, ignoreCase = true)
        } ?: unidades.firstOrNull() ?: grupo

        seleccionarUnidad(encontrada)
    }

    fun sumarCaritaPositiva(alumno: Alumno) {
        viewModelScope.launch {
            val fechaIso = _uiState.value.fechaSeleccionada.format(DateUtils.isoFormatter)
            val horaStr = LocalTime.now().format(DateTimeFormatter.ofPattern("HH:mm"))
            repository.agregarRegistroConducta(
                alumno = alumno,
                fecha = fechaIso,
                hora = horaStr,
                tipo = "POSITIVO",
                motivo = "Participación y actitud positiva"
            )
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "😊 +1 Positivo a ${alumno.nombreCompleto}"
            )
        }
    }

    fun restarCaritaPositiva(alumno: Alumno) {
        viewModelScope.launch {
            val fechaIso = _uiState.value.fechaSeleccionada.format(DateUtils.isoFormatter)
            repository.quitarUltimoRegistro(alumno.id, fechaIso, "POSITIVO")
        }
    }

    fun sumarCaritaNegativa(alumno: Alumno) {
        viewModelScope.launch {
            val fechaIso = _uiState.value.fechaSeleccionada.format(DateUtils.isoFormatter)
            val horaStr = LocalTime.now().format(DateTimeFormatter.ofPattern("HH:mm"))
            repository.agregarRegistroConducta(
                alumno = alumno,
                fecha = fechaIso,
                hora = horaStr,
                tipo = "NEGATIVO",
                motivo = "Amonestación / Llamada de atención"
            )
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "😟 -1 Negativo a ${alumno.nombreCompleto}"
            )
        }
    }

    fun restarCaritaNegativa(alumno: Alumno) {
        viewModelScope.launch {
            val fechaIso = _uiState.value.fechaSeleccionada.format(DateUtils.isoFormatter)
            repository.quitarUltimoRegistro(alumno.id, fechaIso, "NEGATIVO")
        }
    }

    fun abrirDialogoObservacion(alumno: Alumno) {
        _uiState.value = _uiState.value.copy(alumnoParaObservacion = alumno)
    }

    fun cerrarDialogoObservacion() {
        _uiState.value = _uiState.value.copy(alumnoParaObservacion = null)
    }

    fun guardarObservacionAlumno(alumno: Alumno, texto: String) {
        viewModelScope.launch {
            val fechaIso = _uiState.value.fechaSeleccionada.format(DateUtils.isoFormatter)
            val horaStr = LocalTime.now().format(DateTimeFormatter.ofPattern("HH:mm"))
            repository.agregarRegistroConducta(
                alumno = alumno,
                fecha = fechaIso,
                hora = horaStr,
                tipo = "OBSERVACION",
                motivo = texto
            )
            _uiState.value = _uiState.value.copy(
                alumnoParaObservacion = null,
                snackbarMensaje = "Anotación guardada para ${alumno.nombreCompleto}"
            )
        }
    }

    fun abrirDetalleAlumno(alumno: Alumno) {
        _uiState.value = _uiState.value.copy(alumnoDetalle = alumno)
    }

    fun cerrarDetalleAlumno() {
        _uiState.value = _uiState.value.copy(alumnoDetalle = null)
    }

    fun eliminarRegistroConducta(registro: RegistroConducta) {
        viewModelScope.launch {
            repository.eliminarRegistroConducta(registro)
        }
    }

    fun seleccionarFecha(fecha: LocalDate) {
        val esFinde = DateUtils.esFinDeSemana(fecha)
        _uiState.value = _uiState.value.copy(
            fechaSeleccionada = fecha,
            esFinDeSemana = esFinde
        )
        _fechaFlow.value = fecha

        if (!esFinde) {
            viewModelScope.launch {
                repository.sincronizarDiaLectivo(fecha, _uiState.value.docenteActivo)
            }
        }
    }

    fun irAHoy() {
        seleccionarFecha(LocalDate.now())
    }

    fun diaSiguiente() {
        seleccionarFecha(_uiState.value.fechaSeleccionada.plusDays(1))
    }

    fun diaAnterior() {
        seleccionarFecha(_uiState.value.fechaSeleccionada.minusDays(1))
    }

    fun irAlProximoLunes() {
        seleccionarFecha(DateUtils.siguienteDiaLectivo(_uiState.value.fechaSeleccionada))
    }

    fun cambiarDiaHorarioTab(diaNumero: Int) {
        _uiState.value = _uiState.value.copy(diaHorarioTab = diaNumero)
    }

    fun abrirAjustesHorarioDialog() {
        _uiState.value = _uiState.value.copy(mostrarAjustesHorarioDialog = true)
    }

    fun cerrarAjustesHorarioDialog() {
        _uiState.value = _uiState.value.copy(mostrarAjustesHorarioDialog = false)
    }

    fun abrirEditorClase(clase: DiarioClase) {
        _uiState.value = _uiState.value.copy(claseEnEdicion = clase)
    }

    fun cerrarEditorClase() {
        _uiState.value = _uiState.value.copy(claseEnEdicion = null)
    }

    fun guardarEdicionClase(id: Long, actividad: String, observaciones: String) {
        viewModelScope.launch {
            repository.actualizarActividadYObservaciones(id, actividad, observaciones)
            _uiState.value = _uiState.value.copy(
                claseEnEdicion = null,
                snackbarMensaje = "Planificación actualizada correctamente"
            )
        }
    }

    fun toggleCompletada(clase: DiarioClase) {
        viewModelScope.launch {
            repository.toggleCompletada(clase.id, !clase.completada)
        }
    }

    fun abrirNuevoSlot(diaSemana: Int) {
        val nuevo = HorarioSlot(
            docente = _uiState.value.docenteActivo,
            diaSemana = diaSemana,
            horaInicio = "08:15",
            horaFin = "09:15",
            grupo = "",
            asignatura = "",
            aula = ""
        )
        _uiState.value = _uiState.value.copy(
            slotEnEdicion = nuevo,
            esNuevoSlot = true
        )
    }

    fun abrirEditarSlot(slot: HorarioSlot) {
        _uiState.value = _uiState.value.copy(
            slotEnEdicion = slot,
            esNuevoSlot = false
        )
    }

    fun cerrarEditorSlot() {
        _uiState.value = _uiState.value.copy(slotEnEdicion = null)
    }

    fun guardarSlot(slot: HorarioSlot) {
        viewModelScope.launch {
            val slotConDocente = slot.copy(
                docente = if (slot.docente.isBlank()) _uiState.value.docenteActivo else slot.docente
            )
            repository.guardarSlot(slotConDocente)
            val fechaActual = _uiState.value.fechaSeleccionada
            if (!DateUtils.esFinDeSemana(fechaActual) && fechaActual.dayOfWeek.value == slot.diaSemana) {
                repository.sincronizarDiaLectivo(fechaActual, _uiState.value.docenteActivo)
            }
            _uiState.value = _uiState.value.copy(
                slotEnEdicion = null,
                snackbarMensaje = "Tramo horario guardado"
            )
        }
    }

    fun eliminarSlot(slot: HorarioSlot) {
        viewModelScope.launch {
            repository.eliminarSlot(slot)
            _uiState.value = _uiState.value.copy(
                slotEnEdicion = null,
                snackbarMensaje = "Tramo horario eliminado"
            )
        }
    }

    // ─────────────────────────────────────────────────────────────────────────────
    // IMPORTACIONES DE ARCHIVOS CSV (Séneca, FET, Claustro)
    // ─────────────────────────────────────────────────────────────────────────────

    fun importarCsvUri(context: Context, uri: Uri, tipo: TipoImportacion) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(estaCargando = true)
            try {
                val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                if (bytes == null || bytes.isEmpty()) {
                    _uiState.value = _uiState.value.copy(
                        estaCargando = false,
                        snackbarMensaje = "El archivo seleccionado está vacío"
                    )
                    return@launch
                }

                when (tipo) {
                    TipoImportacion.HORARIO_FET -> {
                        val profesores = CsvParser.extractAllTeachers(bytes)
                        if (profesores.size > 1) {
                            // Mostrar diálogo interactivo para elegir qué profesor eres
                            _uiState.value = _uiState.value.copy(
                                docentesParaSeleccionFet = profesores,
                                bytesPendientesFet = bytes,
                                estaCargando = false
                            )
                        } else {
                            val docente = profesores.firstOrNull() ?: _uiState.value.docenteActivo
                            confirmarImportacionFet(bytes, docente)
                        }
                    }
                    TipoImportacion.ALUMNOS_SENECA -> {
                        // Detectar si el CSV tiene múltiples unidades (RegAlum.csv) para mostrar selector
                        val unidades = CsvParser.extraerUnidadesDisponibles(bytes)
                        if (unidades.size > 1) {
                            _uiState.value = _uiState.value.copy(
                                unidadesParaSeleccion = unidades,
                                unidadesMarcadas = unidades.toSet(), // Por defecto todas marcadas
                                bytesPendientesAlumnos = bytes,
                                estaCargando = false
                            )
                        } else {
                            // Es RegMisAlu.csv (un solo curso) o una sola unidad: importar directo
                            confirmarImportacionAlumnos(bytes, emptySet())
                        }
                    }
                    TipoImportacion.CLAUSTRO -> {
                        val cant = repository.importarCompanerosDesdeBytes(bytes)
                        _uiState.value = _uiState.value.copy(
                            snackbarMensaje = "Importados $cant profesores en el Claustro",
                            estaCargando = false
                        )
                    }
                }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = "Error al importar archivo: ${e.message}",
                    estaCargando = false
                )
            }
        }
    }

    fun toggleUnidadMarcada(unidad: String) {
        val actuales = _uiState.value.unidadesMarcadas.toMutableSet()
        if (actuales.contains(unidad)) {
            actuales.remove(unidad)
        } else {
            actuales.add(unidad)
        }
        _uiState.value = _uiState.value.copy(unidadesMarcadas = actuales)
    }

    fun marcarTodasUnidades(marcar: Boolean) {
        val nuevas = if (marcar) _uiState.value.unidadesParaSeleccion.toSet() else emptySet()
        _uiState.value = _uiState.value.copy(unidadesMarcadas = nuevas)
    }

    fun confirmarImportacionAlumnosConUnidadesMarcadas(
        unidades: Set<String> = _uiState.value.unidadesMarcadas,
        areasPorUnidad: Map<String, Set<String>> = emptyMap()
    ) {
        val bytes = _uiState.value.bytesPendientesAlumnos ?: return
        viewModelScope.launch {
            if (areasPorUnidad.isNotEmpty()) {
                val actuales = _uiState.value.asignacionesUnidadesAreas.toMutableMap()
                actuales.putAll(areasPorUnidad)
                repository.guardarAsignacionesUnidadesAreas(actuales)
                _uiState.value = _uiState.value.copy(asignacionesUnidadesAreas = actuales)
            }
            confirmarImportacionAlumnos(bytes, unidades)
        }
    }

    fun cancelarSeleccionUnidades() {
        _uiState.value = _uiState.value.copy(
            unidadesParaSeleccion = emptyList(),
            unidadesMarcadas = emptySet(),
            bytesPendientesAlumnos = null
        )
    }

    private fun confirmarImportacionAlumnos(bytes: ByteArray, unidadesFiltro: Set<String>) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(estaCargando = true)
            val cant = repository.importarAlumnosDesdeBytes(bytes, unidadesFiltro)
            _unidadFlow.value = ""
            _uiState.value = _uiState.value.copy(
                unidadSeleccionada = "",
                unidadesParaSeleccion = emptyList(),
                unidadesMarcadas = emptySet(),
                bytesPendientesAlumnos = null,
                snackbarMensaje = "Importados $cant alumnos correctamente en 'Todas'",
                estaCargando = false
            )
        }
    }

    fun confirmarImportacionFet(bytes: ByteArray, docente: String) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(estaCargando = true)
            val cant = repository.importarHorarioDesdeBytes(bytes, docente)
            _docenteFlow.value = docente
            _uiState.value = _uiState.value.copy(
                docenteActivo = docente,
                docentesParaSeleccionFet = emptyList(),
                bytesPendientesFet = null,
                snackbarMensaje = "Importadas $cant clases de horario para $docente",
                estaCargando = false
            )
            repository.sincronizarDiaLectivo(_uiState.value.fechaSeleccionada, docente)
        }
    }

    fun cancelarSeleccionDocenteFet() {
        _uiState.value = _uiState.value.copy(
            docentesParaSeleccionFet = emptyList(),
            bytesPendientesFet = null
        )
    }

    fun recargarDatosEjemplo(context: Context) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(estaCargando = true)
            repository.cargarMuestraLiteratura()
            val doc = repository.getDocenteActivoConfig()
            _docenteFlow.value = doc
            _uiState.value = _uiState.value.copy(
                docenteActivo = doc,
                estaCargando = false,
                snackbarMensaje = "Muestra didáctica (Literatura Infantil y Filósofos) cargada con éxito"
            )
            repository.sincronizarDiaLectivo(_uiState.value.fechaSeleccionada, doc)
        }
    }

    fun vaciarBaseDeDatos() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(estaCargando = true)
            repository.limpiarTodosLosDatos()
            _docenteFlow.value = ""
            _uiState.value = _uiState.value.copy(
                docenteActivo = "",
                unidadSeleccionada = "",
                estaCargando = false,
                snackbarMensaje = "Base de datos vaciada. Lista para importar los datos de tu centro."
            )
        }
    }

    fun compartirPorWhatsApp(context: Context) {
        val fecha = _uiState.value.fechaSeleccionada
        val fechaVisible = fecha.format(DateUtils.displayFormatter)
        val clases = clasesDelDia.value
        val texto = ShareUtils.formatearTextoWhatsApp(fechaVisible, clases)
        ShareUtils.compartirPorWhatsApp(context, texto)
    }

    fun exportarPdf(context: Context) {
        val fecha = _uiState.value.fechaSeleccionada
        val fechaVisible = fecha.format(DateUtils.displayFormatter)
        val fechaLarga = DateUtils.formatoFechaLarga(fecha)
        val clases = clasesDelDia.value

        val uri = PdfExporter.generarPdfProgramacion(
            context = context,
            fechaVisible = fechaVisible,
            fechaLarga = fechaLarga,
            clases = clases
        )

        if (uri != null) {
            PdfExporter.abrirOCompartirPdf(context, uri, "Programación $fechaVisible")
        } else {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Error al generar el archivo PDF")
        }
    }

    // ==========================================
    // MÉTODOS DE EVALUACIÓN
    // ==========================================

    fun cambiarModoEvaluacion(modo: String) {
        _uiState.value = _uiState.value.copy(evaluacionModo = modo)
    }

    fun cambiarUnidadSda(sda: String) {
        _uiState.value = _uiState.value.copy(evaluacionUnidadSda = sda)
    }

    fun cambiarCursoEvaluacion(curso: String) {
        val asignadas = _uiState.value.asignacionesUnidadesAreas[curso]
        val areaActual = _uiState.value.evaluacionAreaSeleccionada
        val nuevaArea = if (!asignadas.isNullOrEmpty() && !asignadas.contains(areaActual)) {
            asignadas.first()
        } else {
            areaActual
        }
        _uiState.value = _uiState.value.copy(
            evaluacionCursoSeleccionado = curso,
            evaluacionAreaSeleccionada = nuevaArea
        )
    }

    fun cambiarAreaEvaluacion(area: String) {
        _uiState.value = _uiState.value.copy(evaluacionAreaSeleccionada = area)
    }

    fun abrirDialogoNuevaActividad() {
        _uiState.value = _uiState.value.copy(mostrarDialogoNuevaActividad = true)
    }

    fun cerrarDialogoNuevaActividad() {
        _uiState.value = _uiState.value.copy(mostrarDialogoNuevaActividad = false)
    }

    fun crearNuevaActividad(nombre: String, criteriosSeleccionados: List<String>) {
        val nombreLimpio = nombre.trim()
        if (nombreLimpio.isBlank() || criteriosSeleccionados.isEmpty()) {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Introduce un nombre y al menos un criterio")
            return
        }
        val state = _uiState.value
        if (com.example.util.ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = todasLasActividades.value,
                nombre = nombreLimpio,
                grupo = state.evaluacionCursoSeleccionado,
                unidadSda = state.evaluacionUnidadSda
            )
        ) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "Ya existe una actividad llamada \"$nombreLimpio\" en ${state.evaluacionCursoSeleccionado} (${state.evaluacionUnidadSda.replace("SA", "SdA ")})"
            )
            return
        }
        val jsonArray = org.json.JSONArray()
        criteriosSeleccionados.forEach { jsonArray.put(it) }
        val nuevaAct = ActividadEvaluacion(
            nombre = nombreLimpio,
            area = state.evaluacionAreaSeleccionada,
            curso = CsvParser.extraerCursoNumero(state.evaluacionCursoSeleccionado),
            grupo = state.evaluacionCursoSeleccionado,
            unidadSda = state.evaluacionUnidadSda,
            criteriosCodigosJson = jsonArray.toString()
        )
        viewModelScope.launch {
            try {
                repository.crearActividad(nuevaAct, criteriosSeleccionados, alumnosEvaluacion.value)
                _uiState.value = _uiState.value.copy(
                    mostrarDialogoNuevaActividad = false,
                    snackbarMensaje = "Actividad \"$nombreLimpio\" creada en ${state.evaluacionUnidadSda}"
                )
            } catch (e: IllegalArgumentException) {
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = e.message ?: "Ya existe una actividad con ese nombre en este grupo y SdA"
                )
            }
        }
    }

    fun duplicarActividad(origen: ActividadEvaluacion, grupoDestino: String) {
        val destino = grupoDestino.trim()
        if (destino.isBlank()) {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Selecciona un curso/grupo destino")
            return
        }
        if (com.example.util.ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = todasLasActividades.value,
                nombre = origen.nombre,
                grupo = destino,
                unidadSda = origen.unidadSda
            )
        ) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "Ya existe \"${origen.nombre}\" en $destino (${origen.unidadSda.replace("SA", "SdA ")})"
            )
            return
        }
        viewModelScope.launch {
            try {
                repository.duplicarActividad(origen, destino)
                val asignaciones = _uiState.value.asignacionesUnidadesAreas.toMutableMap()
                val areasDestino = asignaciones[destino]
                if (areasDestino != null && areasDestino.none { it.equals(origen.area, ignoreCase = true) }) {
                    asignaciones[destino] = areasDestino + origen.area
                    repository.guardarAsignacionesUnidadesAreas(asignaciones)
                    _uiState.value = _uiState.value.copy(asignacionesUnidadesAreas = asignaciones)
                }
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = "Actividad \"${origen.nombre}\" duplicada en $destino (solo nombre y criterios)"
                )
            } catch (e: IllegalArgumentException) {
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = e.message ?: "Ya existe una actividad con ese nombre en ese grupo y SdA"
                )
            }
        }
    }

    fun copiarActividadASiguienteSda(origen: ActividadEvaluacion, nuevoNombre: String) {
        val siguienteSda = com.example.util.ActividadEdicionHelper.calcularSiguienteSda(origen.unidadSda)
        if (siguienteSda == null) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "La actividad ya está en la última SdA (SdA 12)"
            )
            return
        }
        val nombreLimpio = nuevoNombre.trim()
        if (nombreLimpio.isBlank()) {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Introduce un nombre para la actividad")
            return
        }
        if (com.example.util.ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = todasLasActividades.value,
                nombre = nombreLimpio,
                grupo = origen.grupo,
                unidadSda = siguienteSda
            )
        ) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "Ya existe \"$nombreLimpio\" en ${origen.grupo} (${siguienteSda.replace("SA", "SdA ")})"
            )
            return
        }
        viewModelScope.launch {
            try {
                repository.copiarActividadASiguienteSda(origen, nombreLimpio)
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = "Actividad \"$nombreLimpio\" copiada a ${siguienteSda.replace("SA", "SdA ")} (${origen.grupo})"
                )
            } catch (e: IllegalArgumentException) {
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = e.message ?: "No se pudo copiar la actividad a la siguiente SdA"
                )
            }
        }
    }

    fun editarActividad(actividad: ActividadEvaluacion, nuevoNombre: String, nuevosCriterios: List<String>) {
        val nombreLimpio = nuevoNombre.trim()
        val criteriosLimpios = nuevosCriterios.map { it.trim() }.filter { it.isNotBlank() }.distinct()
        if (nombreLimpio.isBlank() || criteriosLimpios.isEmpty()) {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Introduce un nombre y al menos un criterio")
            return
        }
        if (com.example.util.ActividadEdicionHelper.existeNombreActividadEnGrupoYSda(
                actividades = todasLasActividades.value,
                nombre = nombreLimpio,
                grupo = actividad.grupo,
                unidadSda = actividad.unidadSda,
                excluirActividadId = actividad.id
            )
        ) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "Ya existe otra actividad llamada \"$nombreLimpio\" en ${actividad.grupo} (${actividad.unidadSda.replace("SA", "SdA ")})"
            )
            return
        }
        viewModelScope.launch {
            try {
                val bloqueados = repository.editarActividad(actividad, nombreLimpio, criteriosLimpios)
                val mensaje = if (bloqueados) {
                    "Nombre actualizado a \"$nombreLimpio\" (criterios conservados por tener notas)"
                } else {
                    "Actividad \"$nombreLimpio\" actualizada"
                }
                _uiState.value = _uiState.value.copy(snackbarMensaje = mensaje)
            } catch (e: IllegalArgumentException) {
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = e.message ?: "Ya existe otra actividad con ese nombre en este grupo y SdA"
                )
            }
        }
    }

    fun eliminarActividad(actividadId: Long, nombreAct: String) {
        viewModelScope.launch {
            repository.eliminarActividad(actividadId)
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Actividad \"$nombreAct\" eliminada")
        }
    }

    fun abrirCalificacion(alumno: Alumno, actividad: ActividadEvaluacion) {
        _uiState.value = _uiState.value.copy(
            alumnoParaCalificar = alumno,
            actividadParaCalificar = actividad
        )
    }

    fun cerrarCalificacion() {
        _uiState.value = _uiState.value.copy(
            alumnoParaCalificar = null,
            actividadParaCalificar = null
        )
    }

    fun guardarCalificacionesAlumno(nuevasNotas: Map<String, Double?>) {
        val alumno = _uiState.value.alumnoParaCalificar ?: return
        val actividad = _uiState.value.actividadParaCalificar ?: return
        viewModelScope.launch {
            repository.guardarCalificacionesAlumno(alumno.nombreCompleto, actividad, nuevasNotas)
            cerrarCalificacion()
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Notas de ${alumno.nombreCompleto} guardadas")
        }
    }

    fun guardarYCambiarAlumno(siguienteAlumno: Alumno, nuevasNotas: Map<String, Double?>) {
        val alumnoActual = _uiState.value.alumnoParaCalificar ?: return
        val actividad = _uiState.value.actividadParaCalificar ?: return
        _uiState.value = _uiState.value.copy(alumnoParaCalificar = siguienteAlumno)
        viewModelScope.launch {
            repository.guardarCalificacionesAlumno(alumnoActual.nombreCompleto, actividad, nuevasNotas)
        }
    }

    fun abrirGestionActividadesDialog() {
        _uiState.value = _uiState.value.copy(mostrarGestionActividadesDialog = true)
    }

    fun cerrarGestionActividadesDialog() {
        _uiState.value = _uiState.value.copy(mostrarGestionActividadesDialog = false)
    }

    fun abrirAsistenteSenecaWeb(modoGlobal: Boolean = false) {
        _uiState.value = _uiState.value.copy(
            mostrarAsistenteSenecaWeb = true,
            asistenteSenecaModoGlobal = modoGlobal
        )
    }

    fun cerrarAsistenteSenecaWeb() {
        _uiState.value = _uiState.value.copy(
            mostrarAsistenteSenecaWeb = false,
            asistenteSenecaModoGlobal = false
        )
    }

    fun mostrarMensaje(mensaje: String) {
        _uiState.value = _uiState.value.copy(snackbarMensaje = mensaje)
    }

    fun importarNotasActividadCsv(context: Context, uri: Uri, actividad: ActividadEvaluacion) {
        viewModelScope.launch {
            val bytes = try {
                context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(snackbarMensaje = "No se pudo leer el archivo CSV: ${e.message}")
                return@launch
            }
            if (bytes == null) {
                _uiState.value = _uiState.value.copy(snackbarMensaje = "No se pudo abrir el archivo CSV")
                return@launch
            }
            val alumnosGrupo = alumnosEvaluacion.value
            val resultado = SenecaCsvImporter.importarNotasActividad(bytes, actividad, alumnosGrupo)
            if (!resultado.ok) {
                _uiState.value = _uiState.value.copy(snackbarMensaje = resultado.mensajeError)
                return@launch
            }
            if (resultado.notasPorAlumno.isEmpty()) {
                val extra = if (resultado.noEncontrados.isNotEmpty()) {
                    " (${resultado.noEncontrados.size} alumnos sin coincidencia en el grupo)"
                } else ""
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = "No se encontraron notas válidas para importar en \"${actividad.nombre}\"$extra"
                )
                return@launch
            }
            repository.importarNotasActividadBatch(actividad, resultado.notasPorAlumno)
            val avisoNoEnc = if (resultado.noEncontrados.isNotEmpty()) {
                " · ${resultado.noEncontrados.size} sin coincidencia"
            } else ""
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "Importadas notas de ${resultado.alumnosActualizados} alumnos en \"${actividad.nombre}\"$avisoNoEnc"
            )
        }
    }

    fun exportarSdaSeneca(context: Context) {
        val state = _uiState.value
        val uri = SenecaCsvExporter.exportarSdaParaSeneca(
            context = context,
            area = state.evaluacionAreaSeleccionada,
            curso = CsvParser.extraerCursoNumero(state.evaluacionCursoSeleccionado),
            grupo = state.evaluacionCursoSeleccionado,
            unidadSda = state.evaluacionUnidadSda,
            alumnos = alumnosEvaluacion.value,
            actividades = actividadesSdaActual.value,
            notas = notasClaseActual.value
        )
        if (uri != null) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "¡Copiado al portapapeles para Séneca y archivo CSV generado!"
            )
            ShareUtils.compartirArchivo(context, uri, "text/csv", "Séneca_${state.evaluacionUnidadSda}")
        } else {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Error al exportar tabla de Séneca")
        }
    }

    fun exportarGlobalSeneca(context: Context) {
        val state = _uiState.value
        val criterios = criteriosEvaluacionFiltrados.value
        val alumnos = alumnosEvaluacion.value
        val todasLasNotas = notasClaseActual.value

        if (alumnos.isEmpty() || criterios.isEmpty()) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "No hay alumnado o criterios en el grupo seleccionado para exportar"
            )
            return
        }

        val filas = EvaluacionPdfExporter.calcularFilasGlobales(alumnos, criterios, todasLasNotas)
        val uri = SenecaCsvExporter.exportarGlobalParaSeneca(
            context = context,
            area = state.evaluacionAreaSeleccionada,
            curso = CsvParser.extraerCursoNumero(state.evaluacionCursoSeleccionado),
            grupo = state.evaluacionCursoSeleccionado,
            criterios = criterios,
            filas = filas
        )
        if (uri != null) {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "¡Registro Global copiado al portapapeles para Séneca y archivo CSV generado!"
            )
            ShareUtils.compartirArchivo(
                context,
                uri,
                "text/csv",
                "Séneca_Global_${state.evaluacionAreaSeleccionada}"
            )
        } else {
            _uiState.value = _uiState.value.copy(
                snackbarMensaje = "Error al exportar tabla CSV del Registro Global"
            )
        }
    }

    fun exportarPdfGlobal(context: Context) {
        val state = _uiState.value
        val criterios = criteriosEvaluacionFiltrados.value
        val alumnos = alumnosEvaluacion.value
        val todasLasNotas = notasClaseActual.value

        if (alumnos.isEmpty()) {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "No hay alumnado en el grupo seleccionado para generar el informe")
            return
        }

        val filas = EvaluacionPdfExporter.calcularFilasGlobales(alumnos, criterios, todasLasNotas)

        val uri = EvaluacionPdfExporter.generarPdfGlobal(
            context = context,
            area = state.evaluacionAreaSeleccionada,
            curso = CsvParser.extraerCursoNumero(state.evaluacionCursoSeleccionado),
            grupo = state.evaluacionCursoSeleccionado,
            criterios = criterios,
            filas = filas
        )

        if (uri != null) {
            PdfExporter.abrirOCompartirPdf(context, uri, "Informe Global de Evaluación")
        } else {
            _uiState.value = _uiState.value.copy(snackbarMensaje = "Error al generar el informe PDF global")
        }
    }

    fun exportarCopiaSeguridad(context: Context) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(estaCargando = true)
            val uri = BackupManager.exportarCopiaSeguridad(context, repository)
            _uiState.value = _uiState.value.copy(estaCargando = false)
            if (uri != null) {
                BackupManager.compartirCopiaSeguridad(context, uri)
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = "Copia de seguridad generada. Elige dónde guardarla o compartirla."
                )
            } else {
                _uiState.value = _uiState.value.copy(
                    snackbarMensaje = "Error al generar la copia de seguridad."
                )
            }
        }
    }

    fun restaurarCopiaSeguridad(context: Context, uri: Uri) {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(estaCargando = true)
            try {
                val resumen = BackupManager.restaurarCopiaSeguridad(context, uri, repository)
                // Recargar configuraciones locales en memoria
                val doc = repository.getDocenteActivoConfig()
                val asignaciones = repository.getAsignacionesUnidadesAreas()
                _docenteFlow.value = doc
                _uiState.value = _uiState.value.copy(
                    docenteActivo = doc,
                    asignacionesUnidadesAreas = asignaciones,
                    estaCargando = false,
                    snackbarMensaje = "¡Copia restaurada con éxito! (${resumen.alumnos} alumnos, ${resumen.actividades} actividades, ${resumen.notas} notas, ${resumen.conductas} caritas, ${resumen.slotsHorario} clases de horario)."
                )
                repository.sincronizarDiaLectivo(_uiState.value.fechaSeleccionada, doc)
            } catch (e: Exception) {
                _uiState.value = _uiState.value.copy(
                    estaCargando = false,
                    snackbarMensaje = "Error al restaurar copia: ${e.message}"
                )
            }
        }
    }

    fun limpiarSnackbar() {
        _uiState.value = _uiState.value.copy(snackbarMensaje = null)
    }
}

enum class TipoImportacion {
    HORARIO_FET,
    ALUMNOS_SENECA,
    CLAUSTRO
}
