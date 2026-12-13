from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from .models import Alumno, CompaneroCen, CriterioEvaluacion, HorarioSlot


def _parece_utf8_valido(raw: bytes) -> bool:
    if raw.startswith(b"\xEF\xBB\xBF"):
        return True
    sample = raw[:4096]
    saw_high = any(b >= 0x80 for b in sample)
    if not saw_high:
        return False
    try:
        raw.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def decodificar_bytes_csv(raw: bytes) -> list[str]:
    if _parece_utf8_valido(raw):
        text = raw.decode("utf-8-sig", errors="replace")
    else:
        try:
            text = raw.decode("iso-8859-15")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
    return text.splitlines()


def _contar_fuera_comillas(line: str, sep: str) -> int:
    in_quotes = False
    count = 0
    i = 0
    while i < len(line):
        c = line[i]
        if c == '"':
            if in_quotes and i + 1 < len(line) and line[i + 1] == '"':
                i += 1
            else:
                in_quotes = not in_quotes
        elif c == sep and not in_quotes:
            count += 1
        i += 1
    return count


def detectar_delimitador(lines: list[str]) -> str | None:
    for line in lines:
        if not line.strip():
            continue
        tabs = _contar_fuera_comillas(line, "\t")
        semis = _contar_fuera_comillas(line, ";")
        commas = _contar_fuera_comillas(line, ",")
        if tabs > 0 and tabs >= semis and tabs >= commas:
            return "\t"
        if semis > 0 and semis >= commas:
            return ";"
        if commas > 0:
            return ","
    return None


def parse_csv_line(line: str, delimiter: str | None = None) -> list[str]:
    """Divide una línea CSV respetando comillas y detectando tabulador, punto y coma o coma."""
    result: list[str] = []
    cur: list[str] = []
    in_quotes = False
    i = 0
    if delimiter is None:
        tabs = _contar_fuera_comillas(line, "\t")
        semis = _contar_fuera_comillas(line, ";")
        commas = _contar_fuera_comillas(line, ",")
        if tabs > 0 and tabs >= semis and tabs >= commas:
            delimiter = "\t"
        elif semis > 0 and semis >= commas:
            delimiter = ";"
        else:
            delimiter = ","

    while i < len(line):
        c = line[i]
        if c == '"':
            if in_quotes and i + 1 < len(line) and line[i + 1] == '"':
                cur.append('"')
                i += 1
            else:
                in_quotes = not in_quotes
        elif c == delimiter and not in_quotes:
            result.append("".join(cur).strip())
            cur.clear()
        else:
            cur.append(c)
        i += 1

    result.append("".join(cur).strip())
    cleaned = []
    for item in result:
        if len(item) >= 2 and item.startswith('"') and item.endswith('"'):
            item = item[1:-1]
        cleaned.append(item.strip())
    return cleaned


def _normalizar_cabecera(h: str) -> str:
    return h.lower().replace("º", "").replace("ª", "").strip()


def normalizar_unidad(u: str) -> str:
    raw = u.strip().upper()
    mapping = [
        (("3 AÑOS B", "INF3B"), "Inf3B"),
        (("3 AÑOS A", "INF3A"), "Inf3A"),
        (("4 AÑOS B", "INF4B"), "Inf4B"),
        (("4 AÑOS A", "INF4A"), "Inf4A"),
        (("5 AÑOS B", "INF5B"), "Inf5B"),
        (("5 AÑOS A", "INF5A"), "Inf5A"),
        (("6ºA", "6A"), "6A"),
        (("6ºB", "6B"), "6B"),
        (("5ºA", "5A"), "5A"),
        (("5ºB", "5B"), "5B"),
        (("4ºA", "4A"), "4A"),
        (("4ºB", "4B"), "4B"),
        (("3ºA", "3A"), "3A"),
        (("3ºB", "3B"), "3B"),
        (("2ºA", "2A"), "2A"),
        (("2ºB", "2B"), "2B"),
        (("1ºA", "1A"), "1A"),
        (("1ºB", "1B"), "1B"),
    ]
    for keys, target in mapping:
        if any(k in raw for k in keys):
            return target
    return raw.replace("º", "").replace(" ", "").strip()


# ---------------------------------------------------------------------------
# HORARIO FET (horario.csv)
# ---------------------------------------------------------------------------

@dataclass
class _FetEntry:
    day_code: str
    hour_range: str
    hour_start: str
    hour_end: str
    group: str
    subject: str
    teachers: list[str]
    room: str


def extract_all_teachers(raw: bytes) -> list[str]:
    teachers: set[str] = set()
    lines = decodificar_bytes_csv(raw)
    for line in lines[1:]:
        tokens = parse_csv_line(line)
        if len(tokens) >= 6:
            raw_teachers = tokens[5]
            if raw_teachers.strip():
                for part in re.split(r"[+,]", raw_teachers):
                    clean = part.strip()
                    if clean:
                        teachers.add(clean)
    return sorted(teachers)


def parse_fet_horario(raw: bytes, docente_seleccionado: str) -> list[HorarioSlot]:
    entries: list[_FetEntry] = []
    lines = decodificar_bytes_csv(raw)

    for line in lines[1:]:
        tokens = parse_csv_line(line)
        if len(tokens) >= 6:
            day_code = tokens[1].strip()
            hour_range = tokens[2].strip()
            group = tokens[3].strip()
            subject = tokens[4].strip()
            raw_teachers = tokens[5].strip()
            room = tokens[6].strip() if len(tokens) > 6 else ""

            if day_code.startswith("D") and "-" in hour_range:
                hours = hour_range.split("-")
                start = hours[0].strip() if len(hours) > 0 else ""
                end = hours[1].strip() if len(hours) > 1 else ""
                teachers_list = [t.strip() for t in re.split(r"[+,]", raw_teachers) if t.strip()]

                coincide = (not docente_seleccionado.strip()) or any(
                    t.lower() == docente_seleccionado.strip().lower() for t in teachers_list
                )
                if coincide and start and end:
                    entries.append(
                        _FetEntry(
                            day_code=day_code,
                            hour_range=hour_range,
                            hour_start=start,
                            hour_end=end,
                            group=group,
                            subject=subject,
                            teachers=teachers_list,
                            room=room,
                        )
                    )

    dia_order = {"D1": 1, "D2": 2, "D3": 3, "D4": 4, "D5": 5}
    sorted_entries = sorted(entries, key=lambda e: (dia_order.get(e.day_code, 99), e.hour_start))

    merged: list[HorarioSlot] = []
    for entry in sorted_entries:
        dia_semana = dia_order.get(entry.day_code)
        if dia_semana is None:
            continue
        last = merged[-1] if merged else None
        if (
            last is not None
            and last.diaSemana == dia_semana
            and last.grupo.lower() == entry.group.lower()
            and last.asignatura.lower() == entry.subject.lower()
            and last.horaFin == entry.hour_start
        ):
            last.horaFin = entry.hour_end
            if not last.aula.strip():
                last.aula = entry.room
        else:
            merged.append(
                HorarioSlot(
                    docente=docente_seleccionado,
                    diaSemana=dia_semana,
                    horaInicio=entry.hour_start,
                    horaFin=entry.hour_end,
                    grupo=entry.group,
                    asignatura=entry.subject,
                    aula=entry.room,
                )
            )
    return merged


# ---------------------------------------------------------------------------
# ALUMNADO SÉNECA (RegAlum.csv / RegMisAlu.csv)
# ---------------------------------------------------------------------------

def extraer_unidades_disponibles(raw: bytes) -> list[str]:
    unidades: set[str] = set()
    lines = decodificar_bytes_csv(raw)
    idx_unidad = -1
    cabecera_encontrada = False

    for line in lines:
        tokens = parse_csv_line(line)
        if not cabecera_encontrada:
            for idx, raw_header in enumerate(tokens):
                h = _normalizar_cabecera(raw_header)
                if h == "unidad" or "unidad" in h:
                    idx_unidad = idx
                    cabecera_encontrada = True
        else:
            if tokens and idx_unidad != -1 and idx_unidad < len(tokens):
                u = tokens[idx_unidad].strip()
                if u and u.lower() != "unidad":
                    unidades.add(u)
    return sorted(unidades)


def parse_seneca_alumnos(raw: bytes, unidades_filtro: Iterable[str] = ()) -> list[Alumno]:
    filtro = set(unidades_filtro)
    alumnos: list[Alumno] = []
    lines = decodificar_bytes_csv(raw)

    idx_alumno = -1
    idx_unidad = -1
    idx_curso = -1
    idx_nie = -1
    idx_cuenta_google = -1
    cabecera_encontrada = False

    for line in lines:
        tokens = parse_csv_line(line)
        if not cabecera_encontrada:
            for idx, raw_header in enumerate(tokens):
                h = _normalizar_cabecera(raw_header)
                if idx_alumno == -1 and (
                    h in ("alumno/a", "alumno") or h.startswith("alumno/a") or h.startswith("alumno")
                ):
                    idx_alumno = idx
                    cabecera_encontrada = True
                if h == "unidad":
                    idx_unidad = idx
                if h == "curso":
                    idx_curso = idx
                if "id. escolar" in h or "nie" in h or h == "n id. escolar":
                    idx_nie = idx
                if "cuenta google" in h:
                    idx_cuenta_google = idx
        else:
            if tokens and idx_alumno != -1 and idx_alumno < len(tokens):
                nombre_completo = tokens[idx_alumno].strip()
                if (
                    nombre_completo
                    and nombre_completo.lower() not in ("alumno/a", "alumno")
                ):
                    unidad = (
                        tokens[idx_unidad].strip()
                        if idx_unidad != -1 and idx_unidad < len(tokens) and tokens[idx_unidad].strip()
                        else "General"
                    )
                    if filtro and unidad not in filtro:
                        continue

                    curso = tokens[idx_curso].strip() if idx_curso != -1 and idx_curso < len(tokens) else ""
                    nie = tokens[idx_nie].strip() if idx_nie != -1 and idx_nie < len(tokens) else ""
                    cuenta_google = (
                        tokens[idx_cuenta_google].strip()
                        if idx_cuenta_google != -1 and idx_cuenta_google < len(tokens)
                        else ""
                    )

                    partes = nombre_completo.split(",")
                    apellidos = partes[0].strip() if len(partes) > 0 else ""
                    nombre_pila = partes[1].strip() if len(partes) > 1 else ""
                    ap_tokens = [p for p in apellidos.split(" ") if p.strip()]
                    primer_ap = ap_tokens[0] if ap_tokens else apellidos
                    segundo_ap = " ".join(ap_tokens[1:]) if len(ap_tokens) > 1 else ""

                    alumnos.append(
                        Alumno(
                            nie=nie,
                            nombreCompleto=nombre_completo,
                            primerApellido=primer_ap,
                            segundoApellido=segundo_ap,
                            nombre=nombre_pila if nombre_pila else nombre_completo,
                            curso=curso,
                            unidad=unidad,
                            unidadNormalizada=normalizar_unidad(unidad),
                            telefonoUrgencia="",
                            email=cuenta_google,
                        )
                    )
    return alumnos


# ---------------------------------------------------------------------------
# CLAUSTRO (RelPerCen.csv)
# ---------------------------------------------------------------------------

def extraer_nombre_de_pila(nombre_completo: str) -> str:
    partes = nombre_completo.split(",")
    return partes[1].strip() if len(partes) > 1 else nombre_completo.strip()


def parse_rel_per_cen(raw: bytes) -> list[CompaneroCen]:
    lista: list[CompaneroCen] = []
    lines = decodificar_bytes_csv(raw)
    idx_empleado = -1
    idx_cuenta = -1
    cabecera_encontrada = False

    for line in lines:
        tokens = parse_csv_line(line)
        if not cabecera_encontrada:
            for idx, raw_h in enumerate(tokens):
                h = _normalizar_cabecera(raw_h)
                if any(k in h for k in ("empleado", "empleada", "profesor", "nombre")):
                    idx_empleado = idx
                    cabecera_encontrada = True
                if any(k in h for k in ("cuenta google", "cuenta", "correo", "email")):
                    idx_cuenta = idx
        else:
            if tokens:
                raw_nombre = (
                    tokens[idx_empleado].strip()
                    if idx_empleado != -1 and idx_empleado < len(tokens)
                    else (tokens[1].strip() if len(tokens) > 1 else "")
                )
                raw_email = (
                    tokens[idx_cuenta].strip()
                    if idx_cuenta != -1 and idx_cuenta < len(tokens)
                    else (tokens[0].strip() if len(tokens) > 0 else "")
                )
                if raw_nombre and raw_email:
                    lista.append(CompaneroCen(nombre=raw_nombre, email=raw_email))

    return sorted(lista, key=lambda c: extraer_nombre_de_pila(c.nombre).lower())


# ---------------------------------------------------------------------------
# CRITERIOS OFICIALES CE-PRIMARIA (ce_primaria.csv)
# ---------------------------------------------------------------------------

def parse_criterios_evaluacion(raw: bytes) -> list[CriterioEvaluacion]:
    lines = decodificar_bytes_csv(raw)
    lista: list[CriterioEvaluacion] = []
    cabecera_procesada = False

    for line in lines:
        if not line.strip():
            continue
        tokens = parse_csv_line(line)
        if not cabecera_procesada:
            cabecera_procesada = True
            continue
        if len(tokens) >= 5:
            area = tokens[0].strip()
            ciclo = tokens[1].strip() if len(tokens) > 1 else ""
            curso = tokens[2].strip() if len(tokens) > 2 else ""
            ce_num = tokens[3].strip() if len(tokens) > 3 else ""
            codigo = tokens[4].strip() if len(tokens) > 4 else ""
            descripcion = tokens[5].strip() if len(tokens) > 5 else codigo
            saberes = tokens[6].strip() if len(tokens) > 6 else ""

            if area and curso and codigo:
                comp = codigo.split(".")[0].strip()
                lista.append(
                    CriterioEvaluacion(
                        area=area,
                        ciclo=ciclo,
                        curso=curso,
                        ceNumero=ce_num,
                        codigo=codigo,
                        descripcion=descripcion,
                        saberesBasicos=saberes,
                        competencia=comp,
                    )
                )
    return lista


def casar_area_con_catalogo(area_original: str) -> str:
    a = area_original.lower().strip()
    if any(k in a for k in ("cono", "medio", "natural", "social", "ciencia")):
        return "Cono"
    if "mate" in a:
        return "Matemáticas"
    if any(k in a for k in ("lengua", "castell", "literatura")):
        return "Lengua"
    if any(k in a for k in ("ingl", "english")):
        return "Inglés"
    if any(k in a for k in ("franc", "french")):
        return "Francés"
    if any(k in a for k in ("físic", "fisic", "e.f", "ef", "deporte")):
        return "Ed. Física"
    if any(k in a for k in ("artíst", "artist", "plást", "plast", "músic", "music")):
        return "Ed. Artística"
    return area_original.strip()


def extraer_curso_numero(cadena: str) -> str:
    match = re.search(r"(\d+)", cadena)
    return f"{match.group(1)}º" if match else cadena
