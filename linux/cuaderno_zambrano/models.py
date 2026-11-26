from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Alumno:
    id: int = 0
    nie: str = ""
    nombreCompleto: str = ""
    primerApellido: str = ""
    segundoApellido: str = ""
    nombre: str = ""
    curso: str = ""
    unidad: str = ""
    unidadNormalizada: str = ""
    telefonoUrgencia: str = ""
    email: str = ""

    @property
    def nombre_seneca(self) -> str:
        if self.primerApellido.strip():
            apellidos = (
                f"{self.primerApellido} {self.segundoApellido}"
                if self.segundoApellido.strip()
                else self.primerApellido
            )
            return f"{apellidos}, {self.nombre}".strip()
        return self.nombreCompleto


@dataclass
class CompaneroCen:
    id: int = 0
    nombre: str = ""
    email: str = ""


@dataclass
class HorarioSlot:
    id: int = 0
    docente: str = ""
    diaSemana: int = 1  # 1=Lunes .. 5=Viernes
    horaInicio: str = "09:00"
    horaFin: str = "10:00"
    grupo: str = ""
    asignatura: str = ""
    aula: str = ""
    colorHex: str = "#1E88E5"

    @property
    def tramo_horario(self) -> str:
        return f"{self.horaInicio} - {self.horaFin}" if self.horaFin.strip() else self.horaInicio

    @property
    def etiqueta_completa(self) -> str:
        if self.asignatura.strip() and self.grupo.strip():
            return f"{self.grupo} - {self.asignatura}"
        if self.grupo.strip():
            return self.grupo
        if self.asignatura.strip():
            return self.asignatura
        return "Clase"


@dataclass
class DiarioClase:
    id: int = 0
    fecha: str = ""          # yyyy-MM-dd
    fechaVisible: str = ""   # dd/MM/yyyy
    hora: str = ""
    grupo: str = ""
    actividad: str = ""
    observaciones: str = ""
    completada: bool = False
    llaveUnica: str = ""     # yyyyMMdd_HHmm
    orden: int = 0


@dataclass
class RegistroConducta:
    id: int = 0
    alumnoId: int = 0
    fecha: str = ""          # yyyy-MM-dd
    hora: str = ""           # HH:mm
    tipo: str = "POSITIVO"   # POSITIVO | NEGATIVO | OBSERVACION
    observacion: str = ""
    timestamp: int = 0


@dataclass
class CriterioEvaluacion:
    id: int = 0
    area: str = ""
    ciclo: str = ""
    curso: str = ""          # 1º .. 6º
    ceNumero: str = ""
    codigo: str = ""         # e.g. 1.1.a
    descripcion: str = ""
    saberesBasicos: str = ""
    competencia: str = ""


@dataclass
class ActividadEvaluacion:
    id: int = 0
    nombre: str = ""
    area: str = ""
    curso: str = ""
    grupo: str = ""
    unidadSda: str = "SA1"   # SA1 .. SA12
    criteriosCodigosJson: str = "[]"
    fechaCreacion: int = 0


@dataclass
class NotaEvaluacion:
    id: int = 0
    alumnoNombre: str = ""
    actividadId: int = 0
    area: str = ""
    curso: str = ""
    grupo: str = ""
    unidadSda: str = "SA1"
    criterioCodigo: str = ""
    valor: Optional[float] = None


@dataclass
class ConfiguracionApp:
    clave: str = ""
    valor: str = ""


@dataclass
class ResumenCopiaSeguridad:
    alumnos: int = 0
    companeros: int = 0
    slotsHorario: int = 0
    clasesDiario: int = 0
    conductas: int = 0
    actividades: int = 0
    notas: int = 0
    configs: int = 0
    fechaExportacion: str = ""


@dataclass
class FilaAlumnoGlobal:
    alumno: Alumno
    mediasCriterios: dict[str, float] = field(default_factory=dict)
    mediaGlobal: Optional[float] = None
