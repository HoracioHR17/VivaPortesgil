from django import forms, template
from django.utils.html import format_html

register = template.Library()

# RNF-02: el color acompaña al texto del estado, nunca lo sustituye.
COLORES = {
    "disponible": "success", "reservada": "warning", "ocupada": "primary", "mantenimiento": "info", "inactiva": "secondary",
    "activa": "success", "en_baja": "warning", "finalizada": "secondary", "cancelada": "secondary", "cancelado": "secondary",
    "pendiente": "warning", "activo": "success", "baja": "secondary",
    "pagada": "success", "en_revision": "info", "aprobada": "success", "rechazada": "danger", "anulada": "dark",
    "vigente": "success", "anulado": "dark",
    "reportado": "warning", "en_atencion": "primary", "resuelto": "success",
    "iniciada": "warning", "inspeccionada": "info", "completada": "success",
    "alta": "danger", "media": "warning",
    "Pagada": "success", "En revisión": "info", "Vencida": "danger", "Pendiente": "warning",
}


@register.simple_tag
def insignia(valor, etiqueta=None):
    return format_html('<span class="badge text-bg-{}">{}</span>', COLORES.get(str(valor), "secondary"), etiqueta or valor)


@register.filter
def mxn(valor):
    try:
        return f"${valor:,.2f}"
    except (TypeError, ValueError):
        return "—"


@register.filter
def legible(valor):
    return str(valor).replace("_", " ").capitalize()


@register.filter
def bs(campo):
    """Dibuja un campo de formulario con las clases de Bootstrap."""
    widget = campo.field.widget
    clase = ("form-check-input" if isinstance(widget, forms.CheckboxInput)
             else "form-select" if isinstance(widget, forms.Select) else "form-control")
    return campo.as_widget(attrs={"class": clase + (" is-invalid" if campo.errors else "")})
