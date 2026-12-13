from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Optional

from . import csv_parser
from .models import ActividadEvaluacion, Alumno


@dataclass
class ResultadoImportacionNotasCsv:
    ok: bool
    mensaje_error: str = ""
    alumnos_actualizados: int = 0
    no_encontrados: list[str] = field(default_factory=list)
    notas_por_alumno: dict[str, dict[str, Optional[float]]] = field(default_factory=dict)


def normalizar_clave(texto: str) -> str:
    sin_bom = texto.replace("\uFEFF", "")
    nfd = unicodedata.normalize("NFD", sin_bom)
    sin_acentos = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return re.sub(r"\s+", " ", sin_acentos.lower()).strip()


def _extraer_codigos_criterios(actividad: ActividadEvaluacion) -> list[str]:
    try:
        arr = json.loads(actividad.criteriosCodigosJson or "[]")
        return [str(c).strip() for c in arr if str(c).strip()]
    except Exception:
        return []


def parsear_celda_notas(raw: str, codigos_criterios: list[str]) -> Optional[dict[str, Optional[float]]]:
    limpio = raw.strip()
    if not limpio or limpio in ("—", "-") or limpio.upper() == "N/A":
        return None

    partes = [p.strip() for p in re.split(r"[·/|]+", limpio) if p.strip() and p.strip() not in ("—", "-")]
    if not partes:
        return None

    valores: list[float] = []
    for token in partes:
        normalizado = token.replace(",", ".")
        m = re.search(r"-?\d+(?:\.\d+)?", normalizado)
        if m:
            try:
                valores.append(float(m.group(0)))
            except ValueError:
                pass

    if not valores:
        return None
    if not codigos_criterios:
        return {}

    resultado: dict[str, Optional[float]] = {}
    if len(valores) == 1:
        val = valores[0]
        normal: Optional[float] = min(10.0, val) if val > 0.0 else None
        for cod in codigos_criterios:
            resultado[cod] = normal
    else:
        for idx, cod in enumerate(codigos_criterios):
            if idx < len(valores):
                v = valores[idx]
                resultado[cod] = min(10.0, v) if v > 0.0 else None
    return resultado


def importar_notas_actividad_csv(
    raw_bytes: bytes,
    actividad: ActividadEvaluacion,
    alumnos_grupo: list[Alumno],
) -> ResultadoImportacionNotasCsv:
    lineas = [l for l in csv_parser.decodificar_bytes_csv(raw_bytes) if l.strip()]
    if not lineas:
        return ResultadoImportacionNotasCsv(ok=False, mensaje_error="El archivo CSV está vacío.")

    cabeceras = csv_parser.parse_csv_line(lineas[0])
    idx_nombre = next(
        (
            i
            for i, raw in enumerate(cabeceras)
            if normalizar_clave(raw) in ("apellidos, nombre", "apellidos nombre")
        ),
        -1,
    )
    if idx_nombre == -1:
        return ResultadoImportacionNotasCsv(
            ok=False,
            mensaje_error='La cabecera del CSV debe incluir exactamente la columna "Apellidos, Nombre".',
        )

    objetivo_act = normalizar_clave(actividad.nombre)
    idx_actividad = next(
        (i for i, raw in enumerate(cabeceras) if normalizar_clave(raw) == objetivo_act),
        -1,
    )
    if idx_actividad == -1:
        return ResultadoImportacionNotasCsv(
            ok=False,
            mensaje_error=f'No se encontró ninguna columna con el nombre exacto de la actividad: "{actividad.nombre}".',
        )

    codigos_criterios = _extraer_codigos_criterios(actividad)
    if not codigos_criterios:
        return ResultadoImportacionNotasCsv(
            ok=False,
            mensaje_error=f'La actividad "{actividad.nombre}" no tiene criterios configurados.',
        )

    mapa_alumnos: dict[str, Alumno] = {}
    for al in alumnos_grupo:
        clave_sen = normalizar_clave(al.nombre_seneca)
        mapa_alumnos.setdefault(clave_sen, al)
        mapa_alumnos.setdefault(normalizar_clave(al.nombreCompleto), al)
        mapa_alumnos.setdefault(clave_sen.replace(",", ""), al)

    notas_por_alumno: dict[str, dict[str, Optional[float]]] = {}
    no_encontrados: list[str] = []

    for linea in lineas[1:]:
        tokens = csv_parser.parse_csv_line(linea)
        raw_alumno = tokens[idx_nombre].strip() if idx_nombre < len(tokens) else ""
        if not raw_alumno:
            continue

        clave_al = normalizar_clave(raw_alumno)
        alumno = mapa_alumnos.get(clave_al) or mapa_alumnos.get(clave_al.replace(",", ""))
        if alumno is None:
            no_encontrados.append(raw_alumno)
            continue

        raw_nota = tokens[idx_actividad] if idx_actividad < len(tokens) else ""
        mapa_notas = parsear_celda_notas(raw_nota, codigos_criterios)
        if mapa_notas:
            notas_por_alumno[alumno.nombreCompleto] = mapa_notas

    return ResultadoImportacionNotasCsv(
        ok=True,
        alumnos_actualizados=len(notas_por_alumno),
        no_encontrados=no_encontrados,
        notas_por_alumno=notas_por_alumno,
    )
