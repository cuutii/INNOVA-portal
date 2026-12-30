"""
consultas.py

INNOVA: Sección "Mis consultas" del empleado.

- El empleado escribe una consulta (asunto + mensaje) y la envía.
- Ve el listado de sus consultas con el estado y la respuesta.
- El staff ve todas las consultas desde el panel de administración
  y puede responderlas.
"""

from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from base.models import EmployeeConsulta
from employee.models import Employee
from horilla.decorators import login_required


def _employee_of(request):
    try:
        return request.user.employee_get
    except Exception:
        return Employee.objects.filter(employee_user_id=request.user).first()


def _is_staff(user):
    return bool(user.is_superuser or user.is_staff)


@login_required
def mis_consultas(request):
    """Listado de consultas del empleado logueado."""
    employee = _employee_of(request)
    consultas = (
        EmployeeConsulta.objects.filter(employee=employee)
        if employee is not None
        else EmployeeConsulta.objects.none()
    )
    return render(
        request,
        "base/consultas/lista.html",
        {
            "consultas": consultas,
            "total": consultas.count(),
            "pendientes": consultas.filter(estado="pendiente").count(),
        },
    )


@login_required
def consulta_nueva(request):
    """Formulario para crear una consulta."""
    employee = _employee_of(request)
    if employee is None:
        messages.error(request, _("Tu usuario no tiene un empleado asociado."))
        return redirect("my-dashboard")

    if request.method == "POST":
        asunto = (request.POST.get("asunto") or "").strip()
        mensaje = (request.POST.get("mensaje") or "").strip()

        if not asunto or not mensaje:
            messages.error(request, _("Completá el asunto y el mensaje."))
            return redirect("consulta-nueva")

        EmployeeConsulta.objects.create(
            employee=employee,
            asunto=asunto[:200],
            mensaje=mensaje,
            estado="pendiente",
        )
        messages.success(
            request,
            _("Consulta enviada. Te vamos a responder lo antes posible."),
        )
        return redirect("mis-consultas")

    return render(request, "base/consultas/nueva.html", {})


@login_required
def consulta_detalle(request, id):
    """Detalle de una consulta propia (o cualquiera, para staff)."""
    consulta = get_object_or_404(EmployeeConsulta, id=id)
    employee = _employee_of(request)
    if not _is_staff(request.user):
        if employee is None or consulta.employee_id != employee.id:
            raise Http404
    return render(
        request,
        "base/consultas/detalle.html",
        {"consulta": consulta, "es_staff": _is_staff(request.user)},
    )


@login_required
@require_POST
def consulta_responder(request, id):
    """Staff responde una consulta."""
    consulta = get_object_or_404(EmployeeConsulta, id=id)
    if not _is_staff(request.user):
        messages.error(request, _("No tenés permiso para responder consultas."))
        return redirect("mis-consultas")

    respuesta = (request.POST.get("respuesta") or "").strip()
    if not respuesta:
        messages.error(request, _("Escribí una respuesta."))
        return redirect("consulta-detalle", id=id)

    consulta.respuesta = respuesta
    consulta.estado = "respondida"
    consulta.respondida_por = request.user
    consulta.respondida_at = timezone.now()
    consulta.save()

    messages.success(request, _("Respuesta enviada al empleado."))
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True})
    return redirect("consulta-detalle", id=id)


@login_required
@require_POST
def consulta_eliminar(request, id):
    """Empleado elimina su propia consulta pendiente."""
    consulta = get_object_or_404(EmployeeConsulta, id=id)
    employee = _employee_of(request)
    if employee is None or consulta.employee_id != employee.id:
        messages.error(request, _("No podés eliminar esta consulta."))
        return redirect("mis-consultas")

    if consulta.estado != "pendiente":
        messages.error(
            request,
            _("Solo podés eliminar consultas que todavía están pendientes."),
        )
        return redirect("mis-consultas")

    consulta.delete()
    messages.success(request, _("Consulta eliminada."))
    return redirect("mis-consultas")


@login_required
def staff_consultas(request):
    """Panel de administración: todas las consultas."""
    if not _is_staff(request.user):
        raise Http404

    consultas = EmployeeConsulta.objects.all()
    filtro = request.GET.get("estado", "")
    if filtro in ("pendiente", "respondida"):
        consultas = consultas.filter(estado=filtro)

    return render(
        request,
        "base/consultas/staff_lista.html",
        {
            "consultas": consultas,
            "total": consultas.count(),
            "pendientes": EmployeeConsulta.objects.filter(
                estado="pendiente"
            ).count(),
            "filtro": filtro,
        },
    )
