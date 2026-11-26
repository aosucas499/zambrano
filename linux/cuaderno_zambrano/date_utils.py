from __future__ import annotations

from datetime import date, timedelta

DIAS_SEMANA = {
    1: "Lunes",
    2: "Martes",
    3: "Miércoles",
    4: "Jueves",
    5: "Viernes",
    6: "Sábado",
    7: "Domingo",
}

MESES = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}


def formato_fecha_larga(d: date) -> str:
    dia_nombre = DIAS_SEMANA.get(d.isoweekday(), "")
    mes_nombre = MESES.get(d.month, "")
    return f"{dia_nombre}, {d.day} de {mes_nombre} de {d.year}"


def formato_fecha_corta(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def es_fin_de_semana(d: date) -> bool:
    return d.isoweekday() in (6, 7)


def siguiente_dia_lectivo(d: date) -> date:
    prox = d + timedelta(days=1)
    while es_fin_de_semana(prox):
        prox += timedelta(days=1)
    return prox


def anterior_dia_lectivo(d: date) -> date:
    ant = d - timedelta(days=1)
    while es_fin_de_semana(ant):
        ant -= timedelta(days=1)
    return ant
