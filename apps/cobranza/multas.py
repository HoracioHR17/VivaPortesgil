from datetime import timedelta


def dias_de_atraso(obligaciones, hasta):
    """RN-12. obligaciones: [(vencimiento, fecha_liquidacion|None, tope|None)]. Cada dia cuenta una vez."""
    dias = set()
    for vencimiento, liquidacion, tope in obligaciones:
        fin = min(f for f in (liquidacion, tope, hasta) if f)
        dia = vencimiento + timedelta(days=1)
        while dia <= fin:
            dias.add(dia)
            dia += timedelta(days=1)
    return dias
