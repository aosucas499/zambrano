from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from . import date_utils
from .models import ActividadEvaluacion, Alumno, CriterioEvaluacion, DiarioClase, FilaAlumnoGlobal, NotaEvaluacion

if TYPE_CHECKING:
    pass


def formatear_texto_whatsapp(fecha_visible: str, clases: list[DiarioClase]) -> str:
    lineas = [
        f"📋 *PROGRAMACIÓN DOCENTE - {fecha_visible}*",
        "═══════════════════════════",
        "",
    ]
    if not clases:
        lineas.append("No hay sesiones programadas para este día.")
    else:
        for clase in clases:
            estado = "✅" if clase.completada else "⏰"
            lineas.append(f"{estado} *{clase.hora}* | *{clase.grupo}*")
            act = clase.actividad.strip() or "Sin actividad definida"
            lineas.append(f"  • Actividad: {act}")
            if clase.observaciones.strip():
                lineas.append(f"  📌 Obs: {clase.observaciones}")
            lineas.append("")

    lineas.append("═══════════════════════════")
    lineas.append("Generado con *Cuaderno de Zambrano*")
    return "\n".join(lineas)


def construir_datos_seneca_sda(
    alumnos: list[Alumno],
    actividades: list[ActividadEvaluacion],
    notas: list[NotaEvaluacion],
) -> tuple[str, str]:
    """Devuelve (texto_tabulado_portapapeles, contenido_csv_con_bom)."""
    alumnos_ordenados = sorted(
        alumnos,
        key=lambda a: (a.primerApellido.lower(), a.segundoApellido.lower(), a.nombre.lower()),
    )

    cabeceras = ["Apellidos, Nombre"] + [act.nombre for act in actividades]
    lineas_tsv = ["\t".join(cabeceras)]
    lineas_csv = [";".join(f'"{c}"' for c in cabeceras)]

    for al in alumnos_ordenados:
        nombre_seneca = al.nombre_seneca
        fila_tsv = [nombre_seneca]
        fila_csv = [f'"{nombre_seneca}"']
        al_low = al.nombreCompleto.lower()

        for act in actividades:
            notas_act = [
                n for n in notas
                if n.alumnoNombre.lower() == al_low and n.actividadId == act.id
            ]
            valores = [float(n.valor) for n in notas_act if n.valor is not None]
            if valores:
                texto_nota = " · ".join(f"{v:.1f}" for v in valores)
            else:
                texto_nota = "—"
            fila_tsv.append(texto_nota)
            fila_csv.append(f'"{texto_nota}"')

        lineas_tsv.append("\t".join(fila_tsv))
        lineas_csv.append(";".join(fila_csv))

    tsv_str = "\n".join(lineas_tsv) + "\n"
    csv_str = "\uFEFF" + "\n".join(lineas_csv) + "\n"
    return tsv_str, csv_str


def exportar_seneca_csv(
    ruta_destino: Path | str,
    alumnos: list[Alumno],
    actividades: list[ActividadEvaluacion],
    notas: list[NotaEvaluacion],
) -> tuple[str, Path]:
    tsv_str, csv_str = construir_datos_seneca_sda(alumnos, actividades, notas)
    path = Path(ruta_destino)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(csv_str, encoding="utf-8")
    return tsv_str, path


def nombre_sugerido_seneca_csv(area: str, grupo: str, unidad_sda: str) -> str:
    clean_area = re.sub(r"[^a-zA-Z0-9]", "_", area)
    clean_grupo = re.sub(r"[^a-zA-Z0-9]", "_", grupo)
    return f"Seneca_{unidad_sda}_{clean_area}_{clean_grupo}.csv"


def _csv_escapar(valor: str) -> str:
    return '"' + valor.replace('"', '""') + '"'


def construir_datos_seneca_global(
    criterios: list[CriterioEvaluacion],
    filas: list[FilaAlumnoGlobal],
) -> tuple[str, str]:
    """Devuelve (texto_tabulado_portapapeles, contenido_csv_con_bom) para Registro Global."""
    filas_ordenadas = sorted(
        filas,
        key=lambda f: (
            f.alumno.primerApellido.lower(),
            f.alumno.segundoApellido.lower(),
            f.alumno.nombre.lower(),
        ),
    )

    cabeceras = ["Apellidos, Nombre", "Media Global"]
    for crit in criterios:
        desc_limpia = " ".join((crit.descripcion or "").split())
        cabecera = f"{crit.codigo} - {desc_limpia}" if desc_limpia else crit.codigo
        cabeceras.append(cabecera)

    lineas_tsv = ["\t".join(c.replace("\t", " ") for c in cabeceras)]
    lineas_csv = [";".join(_csv_escapar(c) for c in cabeceras)]

    for f in filas_ordenadas:
        nombre_seneca = f.alumno.nombre_seneca
        media_txt = f"{f.mediaGlobal:.2f}".replace(".", ",") if f.mediaGlobal is not None else "—"
        fila_tsv = [nombre_seneca, media_txt]
        fila_csv = [_csv_escapar(nombre_seneca), _csv_escapar(media_txt)]

        for crit in criterios:
            nota = f.mediasCriterios.get(crit.codigo)
            nota_txt = f"{nota:.1f}".replace(".", ",") if nota is not None else "—"
            fila_tsv.append(nota_txt)
            fila_csv.append(_csv_escapar(nota_txt))

        lineas_tsv.append("\t".join(fila_tsv))
        lineas_csv.append(";".join(fila_csv))

    tsv_str = "\n".join(lineas_tsv) + "\n"
    csv_str = "\uFEFF" + "\n".join(lineas_csv) + "\n"
    return tsv_str, csv_str


def exportar_seneca_global_csv(
    ruta_destino: Path | str,
    criterios: list[CriterioEvaluacion],
    filas: list[FilaAlumnoGlobal],
) -> tuple[str, Path]:
    tsv_str, csv_str = construir_datos_seneca_global(criterios, filas)
    path = Path(ruta_destino)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(csv_str, encoding="utf-8")
    return tsv_str, path


def nombre_sugerido_seneca_global_csv(area: str, grupo: str) -> str:
    clean_area = re.sub(r"[^a-zA-Z0-9]", "_", area)
    clean_grupo = re.sub(r"[^a-zA-Z0-9]", "_", grupo)
    return f"Seneca_Global_{clean_area}_{clean_grupo}.csv"


def _dividir_texto_en_lineas(texto: str, metrics, ancho_max: int) -> list[str]:
    lineas_resultado: list[str] = []
    for parrafo in texto.split("\n"):
        if not parrafo.strip():
            lineas_resultado.append("")
            continue
        palabras = parrafo.split(" ")
        actual = ""
        for palabra in palabras:
            prueba = palabra if not actual else f"{actual} {palabra}"
            if metrics.horizontalAdvance(prueba) <= ancho_max:
                actual = prueba
            else:
                if actual:
                    lineas_resultado.append(actual)
                actual = palabra
        if actual:
            lineas_resultado.append(actual)
    return lineas_resultado or [""]


def generar_pdf_programacion(
    ruta_destino: Path | str,
    fecha_visible: str,
    fecha_larga: str,
    clases: list[DiarioClase],
) -> Path:
    from PySide6.QtCore import QMarginsF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QFontMetrics, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

    path = Path(ruta_destino)
    path.parent.mkdir(parents=True, exist_ok=True)

    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageOrientation(QPageLayout.Orientation.Portrait)
    writer.setResolution(72)  # 72 DPI -> coordenadas en puntos A4 (595 x 842)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    page_w = 595
    page_h = 842
    margin_l = 40
    margin_r = 555
    margin_top = 50
    margin_bottom = 790
    content_w = margin_r - margin_l

    font_title = QFont("Sans Serif", 18, QFont.Weight.Bold)
    font_sub = QFont("Sans Serif", 11, QFont.Weight.Normal)
    font_class = QFont("Sans Serif", 13, QFont.Weight.Bold)
    font_label = QFont("Sans Serif", 10, QFont.Weight.Bold)
    font_body = QFont("Sans Serif", 10, QFont.Weight.Normal)
    font_footer = QFont("Sans Serif", 8, QFont.Weight.Normal)

    color_title = QColor(21, 101, 192)
    color_sub = QColor(100, 116, 139)
    color_class = QColor(30, 41, 59)
    color_label = QColor(15, 23, 42)
    color_obs = QColor(211, 47, 47)
    color_body = QColor(51, 65, 85)
    color_divider = QColor(226, 232, 240)
    color_bg = QColor(241, 245, 249)
    color_footer = QColor(148, 163, 184)

    page_num = 1
    y = margin_top

    def dibujar_encabezado():
        nonlocal y
        painter.setFont(font_title)
        painter.setPen(color_title)
        painter.drawText(margin_l, y, "PROGRAMACIÓN DOCENTE")
        y += 20
        painter.setFont(font_sub)
        painter.setPen(color_sub)
        painter.drawText(margin_l, y, fecha_larga)
        y += 12
        painter.setPen(QPen(color_divider, 1))
        painter.drawLine(margin_l, y, margin_r, y)
        y += 22

    def dibujar_pie():
        painter.setFont(font_footer)
        painter.setPen(color_footer)
        painter.drawText(
            margin_l,
            page_h - 30,
            f"Cuaderno de Zambrano • Página {page_num} • Documento generado para seguimiento pedagógico",
        )

    dibujar_encabezado()

    if not clases:
        painter.setFont(font_body)
        painter.setPen(color_body)
        painter.drawText(margin_l, y, "No hay sesiones de clase registradas para esta jornada.")
    else:
        fm_body = QFontMetrics(font_body)
        for clase in clases:
            if y > margin_bottom - 95:
                dibujar_pie()
                writer.newPage()
                page_num += 1
                y = margin_top
                dibujar_encabezado()

            painter.fillRect(QRectF(margin_l, y - 14, content_w, 26), color_bg)
            check = "[Realizada] " if clase.completada else ""
            painter.setFont(font_class)
            painter.setPen(color_class)
            painter.drawText(margin_l + 8, y + 4, f"{check}{clase.hora}   |   {clase.grupo}")
            y += 28

            painter.setFont(font_label)
            painter.setPen(color_label)
            painter.drawText(margin_l + 8, y, "ACTIVIDAD:")
            y += 15

            painter.setFont(font_body)
            painter.setPen(color_body)
            act_txt = clase.actividad.strip() or "Sin actividad registrada"
            for linea in _dividir_texto_en_lineas(act_txt, fm_body, content_w - 20):
                painter.drawText(margin_l + 12, y, linea)
                y += 14

            if clase.observaciones.strip():
                y += 6
                painter.setFont(font_label)
                painter.setPen(color_obs)
                painter.drawText(margin_l + 8, y, "OBSERVACIONES / TAREAS:")
                y += 15
                painter.setFont(font_body)
                painter.setPen(color_body)
                for linea in _dividir_texto_en_lineas(clase.observaciones, fm_body, content_w - 20):
                    painter.drawText(margin_l + 12, y, linea)
                    y += 14

            y += 10
            painter.setPen(QPen(color_divider, 1))
            painter.drawLine(margin_l, y, margin_r, y)
            y += 18

    dibujar_pie()
    painter.end()
    return path


def generar_pdf_global(
    ruta_destino: Path | str,
    area: str,
    curso: str,
    grupo: str,
    criterios: list[CriterioEvaluacion],
    filas: list[FilaAlumnoGlobal],
) -> Path:
    from PySide6.QtCore import QMarginsF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen

    path = Path(ruta_destino)
    path.parent.mkdir(parents=True, exist_ok=True)

    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageOrientation(QPageLayout.Orientation.Landscape)
    writer.setResolution(72)  # 72 DPI -> A4 Landscape (842 x 595 pt)
    writer.setPageMargins(QMarginsF(0, 0, 0, 0))

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    margin_l = 35
    margin_r = 807
    margin_top = 40
    margin_bottom = 560

    font_title = QFont("Sans Serif", 15, QFont.Weight.Bold)
    font_sub = QFont("Sans Serif", 9.5, QFont.Weight.Normal)
    font_header = QFont("Sans Serif", 7.5, QFont.Weight.Bold)
    font_cell = QFont("Sans Serif", 8.0, QFont.Weight.Normal)
    font_media = QFont("Sans Serif", 8.5, QFont.Weight.Bold)

    color_title = QColor(44, 62, 80)
    color_sub = QColor(80, 90, 100)
    color_header_bg = QColor(44, 62, 80)
    color_media_bg = QColor(39, 174, 96)
    color_row_alt = QColor(248, 250, 252)
    color_border = QColor(226, 232, 240)
    color_text = QColor(30, 41, 59)
    color_media_num = QColor(21, 101, 192)

    alumnos_por_pagina = 18
    total_paginas = max(1, (len(filas) + alumnos_por_pagina - 1) // alumnos_por_pagina)

    col_nombre_w = 160.0
    col_media_w = 55.0
    num_criterios = max(1, len(criterios))
    espacio_disponible = (margin_r - margin_l) - col_nombre_w - col_media_w
    col_crit_w = espacio_disponible / float(num_criterios)

    fecha_hoy = date.today()
    fecha_larga_str = f"{fecha_hoy.day} de {date_utils.MESES[fecha_hoy.month]} de {fecha_hoy.year}"

    for pagina in range(total_paginas):
        if pagina > 0:
            writer.newPage()

        y = margin_top
        painter.setFont(font_title)
        painter.setPen(color_title)
        painter.drawText(margin_l, y, "CUADERNO DE ZAMBRANO — REGISTRO GLOBAL DE EVALUACIÓN LOMLOE")
        y += 15

        painter.setFont(font_sub)
        painter.setPen(color_sub)
        painter.drawText(
            margin_l,
            y,
            f"Área: {area}   |   Curso: {curso}   |   Grupo: {grupo}   |   Fecha: {fecha_larga_str}   |   Página {pagina + 1} de {total_paginas}",
        )
        y += 14

        header_h = 22.0
        # Columna Alumno
        painter.fillRect(QRectF(margin_l, y, col_nombre_w, header_h), color_header_bg)
        painter.setFont(font_header)
        painter.setPen(QColor(255, 255, 255))
        painter.drawText(
            QRectF(margin_l + 6, y, col_nombre_w - 8, header_h),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            "Alumnado (Apellidos, Nombre)",
        )

        # Columna Media al lado del alumno (como en la tabla de la app)
        curr_x = margin_l + col_nombre_w
        painter.fillRect(QRectF(curr_x, y, col_media_w, header_h), color_media_bg)
        painter.drawText(
            QRectF(curr_x, y, col_media_w, header_h),
            Qt.AlignmentFlag.AlignCenter,
            "MEDIA",
        )
        curr_x += col_media_w

        # Criterios hacia la derecha
        for crit in criterios:
            painter.fillRect(QRectF(curr_x, y, col_crit_w, header_h), color_header_bg)
            painter.drawText(
                QRectF(curr_x, y, col_crit_w, header_h),
                Qt.AlignmentFlag.AlignCenter,
                crit.codigo,
            )
            curr_x += col_crit_w

        y += int(header_h)
        row_h = 20.0
        inicio_idx = pagina * alumnos_por_pagina
        fin_idx = min(inicio_idx + alumnos_por_pagina, len(filas))

        for i in range(inicio_idx, fin_idx):
            f = filas[i]
            if i % 2 == 1:
                painter.fillRect(QRectF(margin_l, y, margin_r - margin_l, row_h), color_row_alt)

            nombre_seneca = f.alumno.nombre_seneca
            nombre_trunc = nombre_seneca[:26] + "…" if len(nombre_seneca) > 28 else nombre_seneca

            painter.setFont(font_cell)
            painter.setPen(color_text)
            painter.drawText(
                QRectF(margin_l + 6, y, col_nombre_w - 8, row_h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                nombre_trunc,
            )

            # Media Global
            x_curr = margin_l + col_nombre_w
            media_txt = f"{f.mediaGlobal:.2f}" if f.mediaGlobal is not None else "—"
            painter.setFont(font_media)
            painter.setPen(color_media_num if f.mediaGlobal is not None else color_sub)
            painter.drawText(
                QRectF(x_curr, y, col_media_w, row_h),
                Qt.AlignmentFlag.AlignCenter,
                media_txt,
            )
            x_curr += col_media_w

            # Criterios
            painter.setFont(font_cell)
            painter.setPen(color_text)
            for crit in criterios:
                nota = f.mediasCriterios.get(crit.codigo)
                nota_txt = f"{nota:.1f}" if nota is not None else "—"
                painter.drawText(
                    QRectF(x_curr, y, col_crit_w, row_h),
                    Qt.AlignmentFlag.AlignCenter,
                    nota_txt,
                )
                x_curr += col_crit_w

            painter.setPen(QPen(color_border, 0.5))
            painter.drawLine(margin_l, int(y + row_h), margin_r, int(y + row_h))
            y += int(row_h)

        painter.setFont(font_sub)
        painter.setPen(color_sub)
        painter.drawText(margin_l, margin_bottom + 15, "Generado por Cuaderno de Zambrano • Sistema de Evaluación Continua LOMLOE")

    painter.end()
    return path
