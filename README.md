# Viva Portesgil

Aplicación web para administrar 25 unidades en renta: altas y bajas, cobros por transferencia con
referencia, multas, depósitos, mantenimiento y auditoría. Django 5.2, PostgreSQL 16, Bootstrap 5.

## Instalación local (Linux: Ubuntu / Pop!_OS)

```bash
sudo apt install postgresql python3-venv      # si aún no están
bash scripts/instalar.sh --demo               # con datos ficticios
bash scripts/iniciar.sh                       # http://127.0.0.1:8000
```

Cuentas de la demostración (contraseña `Demo-local-2026!`): `admin@ejemplo.com`, `ana@ejemplo.com`, `beto@ejemplo.com`.
Sin `--demo` se instala vacío (25 unidades y tarifas) y se pide la cuenta del administrador.
El instalador crea los roles `vp_owner` (esquema) y `vp_app` (ejecución) y escribe `.env` con claves aleatorias.

| Tarea | Comando |
|---|---|
| Pruebas | `bash scripts/pruebas.sh` |
| Aplicar cambios de base de datos | `bash scripts/actualizar.sh` |
| Cargos del mes y multas (diario, repetible) | `.venv/bin/python manage.py tareas_diarias` |
| Quitar el bloqueo de una cuenta | `.venv/bin/python manage.py desbloquear correo` |
| Respaldo de base y fotografías | `bash scripts/respaldo.sh [carpeta]` |
| Restaurar (borra lo actual) | `bash scripts/restaurar.sh respaldos/vp-FECHA.dump` |

## Uso

**Administrador**
1. Inquilinos → nuevo. Se muestra una sola vez la contraseña temporal.
2. En su ficha: *Nueva ocupación* (cobra depósito y proporcional) o *Incorporar arrendamiento existente*
   (quien ya vive ahí; sin cobros de ingreso).
3. Solicitudes → localizar el comprobante en el correo por la referencia → confirmar o rechazar.
4. Con los pagos de ingreso confirmados, *Activar ocupación*.
5. Corrección de un pago: anular (con motivo) y volver a registrar.
6. Baja: iniciar, inspeccionar, registrar daños, aplicar depósito, completar.

**Inquilino**: Estado de cuenta → *Registrar pago* → enviar el comprobante al correo indicado con la referencia
en el asunto. El pago cuenta hasta que el administrador lo confirma. Los reportes se envían en Mantenimiento.

**Puesta en marcha con inquilinos actuales**: si el inicio del control es el día 1 del mes en curso, ese mes
aparece vencido y acumula multa hasta registrar los pagos **con su fecha real**. Para evitarlo, use como inicio
del control el día 1 del mes siguiente.

## Publicación en un servidor

Copiar a `/srv/vivaportesgil`, instalar, poner en `.env` `DJANGO_DEBUG=False`, el dominio en
`DJANGO_ALLOWED_HOSTS` y el correo real en `CORREO_COMPROBANTES`; después `manage.py collectstatic`.
Plantillas en `deploy/`: servicio systemd (gunicorn), nginx con HTTPS y crontab (tareas y respaldo diario).
Copie los respaldos fuera del servidor. Ensaye una restauración antes de operar.

## Reglas supuestas (confirmar con el propietario)

- Agua, luz e internet: $500 **cada uno** (confirmado). Moneda MXN, zona horaria de la Ciudad de México.
- Depósitos de inquilinos actuales: se capturan como ya entregados, sin cobrarlos.
- Reserva sin activar: el panel avisa a los 7 días; se cancela manualmente con motivo.
- Multas ($50 por día natural con atraso, una sola vez por día): al ponerse al corriente se convierten en un
  cargo con referencia propia, que se paga como cualquier otro. Las reservas sin activar no generan multa.
- Deuda mayor que el depósito: queda como saldo por cobrar después de la baja.
- Una sola solicitud en revisión por concepto. Bloqueo: 5 intentos, 15 minutos.

## Diferencias contra la documentación (actualizar VP-DOC-02, 07 y VP-MAN-02)

- Dos roles de base de datos y un trigger que impide modificar la auditoría.
- Tabla nueva `tarifa_servicio`; columnas nuevas `ocupacion.es_existente`, `obligacion.cubierto_deposito`,
  `multa_diaria.cargo`; concepto nuevo `MULTA`. No existe el estado de ocupación "pendiente".
- La unicidad por periodo aplica a renta, servicios y depósito, no a daños ni multas.
- El primer pago puede registrarse antes del mes de ingreso. Al activar se generan los meses transcurridos.
- Un solo comando diario `tareas_diarias` sustituye a `generar_obligaciones` y `calcular_multas`.
- Las unidades se cargan con una migración, no con `loaddata`. El respaldo incluye las fotografías.

## Limitaciones

- No envía correos ni conecta con el banco: el comprobante se envía y se revisa a mano.
- El mensaje de cuenta bloqueada permite deducir que el correo existe.
- Cambiar el correo de contacto no cambia el correo de acceso.
- Las plantillas de `deploy/` no se han probado en un servidor real.
- La confirmación explícita de pagos, rechazos, anulaciones y bajas (RNF-02) es un diálogo del navegador: requiere JavaScript.
- Los reportes de mantenimiento no guardan «responsable de atención» (aparece en la 2.ª entrega, no en VP-DOC-02).
