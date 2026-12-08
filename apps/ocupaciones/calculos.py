import calendar
from decimal import ROUND_HALF_UP, Decimal

CENTAVOS = Decimal("0.01")


def importe_proporcional(importe_mensual, fecha_ingreso):
    """RN-06: incluye el dia de ingreso; redondea una sola vez, mitad hacia arriba."""
    if fecha_ingreso.day == 1:
        return importe_mensual
    dias_mes = calendar.monthrange(fecha_ingreso.year, fecha_ingreso.month)[1]
    dias = dias_mes - fecha_ingreso.day + 1
    return (importe_mensual * dias / dias_mes).quantize(CENTAVOS, rounding=ROUND_HALF_UP)


def desglose_ingreso(renta, servicios, fecha_ingreso):
    """[(concepto, importe)] del alta: deposito completo y primer periodo."""
    filas = [("DEPOSITO", renta), ("RENTA", importe_proporcional(renta, fecha_ingreso))]
    return filas + [(c, importe_proporcional(i, fecha_ingreso)) for c, i in servicios.items()]
