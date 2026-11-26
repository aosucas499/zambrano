from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from .database import DatabaseManager
from .models import (
    ActividadEvaluacion,
    Alumno,
    CompaneroCen,
    ConfiguracionApp,
    DiarioClase,
    HorarioSlot,
    NotaEvaluacion,
    RegistroConducta,
    ResumenCopiaSeguridad,
)


def nombre_archivo_copia_defecto() -> str:
    fecha_str = datetime.now().strftime("%Y%m%d_%H%M")
    return f"copia_seguridad_cuaderno_zambrano_{fecha_str}.json"


def generar_dict_copia_seguridad(db: DatabaseManager) -> dict:
    alumnos = db.get_todos_alumnos_directo()
    companeros = db.get_todos_companeros_directo()
    slots = db.get_todos_slots_directo()
    diarios = db.get_todos_diarios_directo()
    conductas = db.get_todas_conductas_directo()
    actividades = db.get_todas_actividades_directo()
    notas = db.get_todas_notas_directo()
    configs = db.get_todas_configs()

    json_notas = []
    for n in notas:
        obj = {
            "id": n.id,
            "alumnoNombre": n.alumnoNombre,
            "actividadId": n.actividadId,
            "area": n.area,
            "curso": n.curso,
            "grupo": n.grupo,
            "unidadSda": n.unidadSda,
            "criterioCodigo": n.criterioCodigo,
        }
        if n.valor is not None:
            obj["valor"] = n.valor
        json_notas.append(obj)

    return {
        "version": 1,
        "app": "Cuaderno de Zambrano",
        "fechaExportacion": datetime.now().isoformat(timespec="seconds"),
        "alumnos": [
            {
                "id": a.id,
                "nie": a.nie,
                "nombreCompleto": a.nombreCompleto,
                "primerApellido": a.primerApellido,
                "segundoApellido": a.segundoApellido,
                "nombre": a.nombre,
                "curso": a.curso,
                "unidad": a.unidad,
                "unidadNormalizada": a.unidadNormalizada,
                "telefonoUrgencia": a.telefonoUrgencia,
                "email": a.email,
            }
            for a in alumnos
        ],
        "companeros": [
            {"id": c.id, "nombre": c.nombre, "email": c.email}
            for c in companeros
        ],
        "horario": [
            {
                "id": s.id,
                "docente": s.docente,
                "diaSemana": s.diaSemana,
                "horaInicio": s.horaInicio,
                "horaFin": s.horaFin,
                "grupo": s.grupo,
                "asignatura": s.asignatura,
                "aula": s.aula,
                "colorHex": s.colorHex,
            }
            for s in slots
        ],
        "diario": [
            {
                "id": d.id,
                "fecha": d.fecha,
                "fechaVisible": d.fechaVisible,
                "hora": d.hora,
                "grupo": d.grupo,
                "actividad": d.actividad,
                "observaciones": d.observaciones,
                "completada": bool(d.completada),
                "llaveUnica": d.llaveUnica,
                "orden": d.orden,
            }
            for d in diarios
        ],
        "conducta": [
            {
                "id": c.id,
                "alumnoId": c.alumnoId,
                "fecha": c.fecha,
                "hora": c.hora,
                "tipo": c.tipo,
                "observacion": c.observacion,
                "timestamp": c.timestamp,
            }
            for c in conductas
        ],
        "actividades": [
            {
                "id": act.id,
                "nombre": act.nombre,
                "area": act.area,
                "curso": act.curso,
                "grupo": act.grupo,
                "unidadSda": act.unidadSda,
                "criteriosCodigosJson": act.criteriosCodigosJson,
                "fechaCreacion": act.fechaCreacion,
            }
            for act in actividades
        ],
        "notas": json_notas,
        "configuracion": [
            {"clave": cfg.clave, "valor": cfg.valor}
            for cfg in configs
        ],
    }


def exportar_copia_seguridad(db: DatabaseManager, ruta_destino: Path | str) -> ResumenCopiaSeguridad:
    payload = generar_dict_copia_seguridad(db)
    path = Path(ruta_destino)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return ResumenCopiaSeguridad(
        alumnos=len(payload["alumnos"]),
        companeros=len(payload["companeros"]),
        slotsHorario=len(payload["horario"]),
        clasesDiario=len(payload["diario"]),
        conductas=len(payload["conducta"]),
        actividades=len(payload["actividades"]),
        notas=len(payload["notas"]),
        configs=len(payload["configuracion"]),
        fechaExportacion=payload["fechaExportacion"],
    )


def restaurar_copia_seguridad(db: DatabaseManager, ruta_origen: Path | str) -> ResumenCopiaSeguridad:
    path = Path(ruta_origen)
    raw = path.read_text(encoding="utf-8-sig")
    root = json.loads(raw)
    if not isinstance(root, dict):
        raise ValueError("El archivo JSON no tiene una estructura válida de copia de seguridad.")

    alumnos = [
        Alumno(
            id=int(obj.get("id", 0)),
            nie=str(obj.get("nie", "")),
            nombreCompleto=str(obj.get("nombreCompleto", "")),
            primerApellido=str(obj.get("primerApellido", "")),
            segundoApellido=str(obj.get("segundoApellido", "")),
            nombre=str(obj.get("nombre", "")),
            curso=str(obj.get("curso", "")),
            unidad=str(obj.get("unidad", "")),
            unidadNormalizada=str(obj.get("unidadNormalizada", "")),
            telefonoUrgencia=str(obj.get("telefonoUrgencia", "")),
            email=str(obj.get("email", "")),
        )
        for obj in (root.get("alumnos") or [])
    ]

    companeros = [
        CompaneroCen(
            id=int(obj.get("id", 0)),
            nombre=str(obj.get("nombre", "")),
            email=str(obj.get("email", "")),
        )
        for obj in (root.get("companeros") or [])
    ]

    slots = [
        HorarioSlot(
            id=int(obj.get("id", 0)),
            docente=str(obj.get("docente", "")),
            diaSemana=int(obj.get("diaSemana", 1)),
            horaInicio=str(obj.get("horaInicio", "09:00")),
            horaFin=str(obj.get("horaFin", "10:00")),
            grupo=str(obj.get("grupo", "")),
            asignatura=str(obj.get("asignatura", "")),
            aula=str(obj.get("aula", "")),
            colorHex=str(obj.get("colorHex", "#1E88E5")),
        )
        for obj in (root.get("horario") or [])
    ]

    diarios = [
        DiarioClase(
            id=int(obj.get("id", 0)),
            fecha=str(obj.get("fecha", "")),
            fechaVisible=str(obj.get("fechaVisible", "")),
            hora=str(obj.get("hora", "")),
            grupo=str(obj.get("grupo", "")),
            actividad=str(obj.get("actividad", "")),
            observaciones=str(obj.get("observaciones", "")),
            completada=bool(obj.get("completada", False)),
            llaveUnica=str(obj.get("llaveUnica", "")),
            orden=int(obj.get("orden", 0)),
        )
        for obj in (root.get("diario") or [])
    ]

    now_ms = int(time.time() * 1000)
    conductas = [
        RegistroConducta(
            id=int(obj.get("id", 0)),
            alumnoId=int(obj.get("alumnoId", 0)),
            fecha=str(obj.get("fecha", "")),
            hora=str(obj.get("hora", "")),
            tipo=str(obj.get("tipo", "POSITIVO")),
            observacion=str(obj.get("observacion", "")),
            timestamp=int(obj.get("timestamp", now_ms)),
        )
        for obj in (root.get("conducta") or [])
    ]

    actividades = [
        ActividadEvaluacion(
            id=int(obj.get("id", 0)),
            nombre=str(obj.get("nombre", "")),
            area=str(obj.get("area", "")),
            curso=str(obj.get("curso", "")),
            grupo=str(obj.get("grupo", "")),
            unidadSda=str(obj.get("unidadSda", "SA1")),
            criteriosCodigosJson=str(obj.get("criteriosCodigosJson", "[]")),
            fechaCreacion=int(obj.get("fechaCreacion", now_ms)),
        )
        for obj in (root.get("actividades") or [])
    ]

    notas = []
    for obj in (root.get("notas") or []):
        raw_val = obj.get("valor", None)
        val = float(raw_val) if raw_val is not None else None
        notas.append(
            NotaEvaluacion(
                id=int(obj.get("id", 0)),
                alumnoNombre=str(obj.get("alumnoNombre", "")),
                actividadId=int(obj.get("actividadId", 0)),
                area=str(obj.get("area", "")),
                curso=str(obj.get("curso", "")),
                grupo=str(obj.get("grupo", "")),
                unidadSda=str(obj.get("unidadSda", "SA1")),
                criterioCodigo=str(obj.get("criterioCodigo", "")),
                valor=val,
            )
        )

    configs = [
        ConfiguracionApp(
            clave=str(obj.get("clave", "")),
            valor=str(obj.get("valor", "")),
        )
        for obj in (root.get("configuracion") or [])
    ]

    db.restaurar_base_de_datos_completa(
        alumnos=alumnos,
        companeros=companeros,
        slots=slots,
        diarios=diarios,
        conductas=conductas,
        actividades=actividades,
        notas=notas,
        configs=configs,
    )

    return ResumenCopiaSeguridad(
        alumnos=len(alumnos),
        companeros=len(companeros),
        slotsHorario=len(slots),
        clasesDiario=len(diarios),
        conductas=len(conductas),
        actividades=len(actividades),
        notas=len(notas),
        configs=len(configs),
        fechaExportacion=str(root.get("fechaExportacion", "")),
    )
