"""
views_mis_ropa.py

Pedidos de ropa (INNOVA): cambio de talle / retiro de uniforme.

- ``mi_ropa`` (POST): el empleado crea su pedido desde "Mi panel" y vuelve
  al panel.
- ``pedidos_ropa_admin``: el admin ve todos los pedidos y los aprueba o
  rechaza. Cada decisión queda con fecha, hora y quién la tomó.
"""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from employee.models import Employee, SolicitudRopa
from horilla.decorators import login_required


def _employee_of(request):
    try:
        return request.user.employee_get
    except Exception:
        return Employee.objects.filter(employee_user_id=request.user).first()


def _es_staff(user):
    return bool(user.is_superuser or user.is_staff)


@login_required
@require_POST
def mi_ropa(request):
    """Crea un pedido de ropa del empleado y lo manda de vuelta al panel."""
    employee = _employee_of(request)
    if employee is None:
        messages.error(request, _("Tu usuario no tiene un empleado asociado."))
        return redirect("ess-dashboard")

    tipo = request.POST.get("tipo", "cambio")
    if tipo not in ("cambio", "retiro"):
        tipo = "cambio"

    talla_actual = (request.POST.get("talla_actual", "") or "").strip()
    talla_pedida = (request.POST.get("talla_pedida", "") or "").strip()
    detalle = (request.POST.get("detalle", "") or "").strip()

    if not detalle and tipo == "cambio" and not talla_pedida:
        messages.error(
            request,
            _("Contá qué necesitás: la talla pedida o el motivo del cambio."),
        )
        return redirect("ess-dashboard")

    SolicitudRopa.objects.create(
        employee_id=employee,
        tipo=tipo,
        talla_actual=talla_actual,
        talla_pedida=talla_pedida,
        detalle=detalle or (
            _("Pedido de cambio de ropa") if tipo == "cambio" else _("Retiro de ropa")
        ),
        estado="requested",
    )
    messages.success(
        request,
        _(
            "Pedido enviado: %(tipo)s. Tu empleador lo tiene que aprobar "
            "(queda en Pendientes)."
        )
        % {"tipo": _("Cambio de ropa") if tipo == "cambio" else _("Retiro de ropa")},
    )
    return redirect("ess-dashboard")


@login_required
def pedidos_ropa_admin(request):
    """Panel del admin: todos los pedidos de ropa con aprobar / rechazar."""
    if not _es_staff(request.user):
        messages.error(request, _("Esta sección es solo para administradores."))
        return redirect("ess-dashboard")

    pedidos = SolicitudRopa.objects.select_related(
        "employee_id", "decidido_por"
    ).order_by("-id")

    filas = []
    for p in pedidos:
        tallas = ""
        if p.talla_actual or p.talla_pedida:
            parts = []
            if p.talla_actual:
                parts.append(_("Talla actual: %s") % p.talla_actual)
            if p.talla_pedida:
                parts.append(_("Talla pedida: %s") % p.talla_pedida)
            tallas = " · ".join(parts)
        filas.append(
            {
                "pedido": p,
                "empleado": p.employee_id.get_full_name()
                or str(p.employee_id),
                "detalle": p.detalle,
                "tallas": tallas,
                "tipo_lbl": p.get_tipo_display(),
                "estado_lbl": p.get_estado_display(),
                "fecha": timezone.localtime(p.created_at).strftime("%d/%m/%Y %H:%M")
                if p.created_at
                else "",
                "decision": (
                    timezone.localtime(p.decidido_at).strftime("%d/%m/%Y %H:%M")
                    if p.decidido_at
                    else ""
                ),
                "decidio": (
                    p.decidido_por.get_full_name()
                    or str(p.decidido_por)
                    if p.decidido_por
                    else ""
                ),
                "nota": p.nota,
            }
        )

    pendientes = sum(1 for f in filas if f["pedido"].estado == "requested")
    return render(
        request,
        "employee/pedidos_ropa.html",
        {"filas": filas, "pendientes": pendientes, "total": len(filas)},
    )


@login_required
@require_POST
def decidir_pedido_ropa(request, id, accion):
    """Aprueba o rechaza un pedido de ropa (solo staff)."""
    if not _es_staff(request.user):
        messages.error(request, _("Esta sección es solo para administradores."))
        return redirect("ess-dashboard")

    pedido = get_object_or_404(SolicitudRopa, id=id)
    if accion not in ("aprobar", "rechazar"):
        messages.error(request, _("Acción no válida."))
        return redirect("pedidos-ropa")

    if pedido.estado != "requested":
        messages.info(request, _("Este pedido ya fue respondido."))
        return redirect("pedidos-ropa")

    pedido.estado = "approved" if accion == "aprobar" else "rejected"
    pedido.decidido_at = timezone.now()
    pedido.decidido_por = request.user
    pedido.nota = (request.POST.get("nota", "") or "").strip()
    pedido.save()

    messages.success(
        request,
        _("Pedido de %(empleado)s: %(estado)s.")
        % {
            "empleado": pedido.employee_id.get_full_name() or pedido.employee_id,
            "estado": _("aprobado") if accion == "aprobar" else _("rechazado"),
        },
    )
    return redirect("pedidos-ropa")
