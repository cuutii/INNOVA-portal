"""
mis_recibos.py

Sección del empleado: "Mis recibos de sueldo" (INNOVA).

El empleado ve la lista de sus recibos, el detalle de cada uno y puede
firmarlos. La firma queda registrada en ``PayslipSignature`` con fecha,
usuario e IP.
"""

from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST

from employee.models import Employee
from horilla.decorators import login_required
from payroll.models.models import Payslip, PayslipSignature

STATUS_LABELS = {
    "draft": _("Borrador"),
    "review_ongoing": _("En revisión"),
    "confirmed": _("Confirmado"),
    "paid": _("Pagado"),
}


def _employee_of(request):
    """Empleado dueño de la sesión; None si el usuario no tiene fila."""
    try:
        employee = request.user.employee_get
    except Exception:
        employee = Employee.objects.filter(employee_user_id=request.user).first()
    return employee


def _own_or_staff(request, payslip):
    """True si el recibo es del empleado logueado o el usuario es staff."""
    employee = _employee_of(request)
    if employee is not None and payslip.employee_id_id == employee.id:
        return True
    return bool(
        request.user.is_superuser
        or request.user.is_staff
        or request.user.has_perm("payroll.view_payslip")
    )


def _context(recibo, firmas):
    """Contexto común para lista y detalle."""
    data = recibo.pay_head_data or {}
    firmada = firmas.filter(payslip=recibo).first()
    return {
        "recibo": recibo,
        "estado": STATUS_LABELS.get(recibo.status, recibo.status),
        "periodo": f"{recibo.start_date:%d/%m/%Y} — {recibo.end_date:%d/%m/%Y}"
        if recibo.start_date and recibo.end_date
        else "",
        "basico": float(recibo.basic_pay or data.get("basic_pay") or 0),
        "allowances": data.get("allowances") or [],
        "deductions": data.get("deductions") or [],
        "bruto": float(recibo.gross_pay or 0),
        "deduccion": float(recibo.deduction or 0),
        "neto": float(recibo.net_pay or 0),
        "firmada": firmada,
    }


@login_required
def mis_recibos(request):
    """Lista de recibos del empleado logueado."""
    employee = _employee_of(request)
    recibos = (
        Payslip.objects.filter(employee_id=employee)
        .order_by("-start_date", "-id")
        if employee is not None
        else Payslip.objects.none()
    )
    firmas = (
        PayslipSignature.objects.filter(employee=employee)
        if employee is not None
        else PayslipSignature.objects.none()
    )
    firmados_ids = set(firmas.values_list("payslip_id", flat=True))

    filas = []
    for recibo in recibos:
        ctx = _context(recibo, firmas)
        ctx["firmado"] = recibo.id in firmados_ids
        filas.append(ctx)

    return render(
        request,
        "payroll/mis_recibos/lista.html",
        {
            "filas": filas,
            "empleado": employee,
            "total": len(filas),
            "firmados": len(firmados_ids),
        },
    )


@login_required
def recibo_detalle(request, id):
    """Detalle de un recibo propio (o de cualquiera, para staff)."""
    recibo = get_object_or_404(Payslip, id=id)
    if not _own_or_staff(request, recibo):
        raise Http404
    firmas = PayslipSignature.objects.filter(payslip=recibo)
    ctx = _context(recibo, firmas)
    ctx["firmado"] = firmas.exists()
    return render(request, "payroll/mis_recibos/detalle.html", ctx)


@login_required
@require_POST
def recibo_firmar(request, id):
    """Firma un recibo propio. Idempotente: si ya está firmado, no duplica."""
    recibo = get_object_or_404(Payslip, id=id)
    employee = _employee_of(request)
    if employee is None or recibo.employee_id_id != employee.id:
        if not (
            request.user.is_superuser
            or request.user.is_staff
            or request.user.has_perm("payroll.change_payslip")
        ):
            messages.error(request, _("No podés firmar un recibo que no es tuyo."))
            return redirect("mis-recibos")

    firma, created = PayslipSignature.objects.get_or_create(
        payslip=recibo,
        employee=recibo.employee_id,
        defaults={
            "signed_by": request.user,
            "ip_address": request.META.get("REMOTE_ADDR", ""),
        },
    )
    if created:
        messages.success(
            request,
            _("Recibo %(ref)s firmado el %(fecha)s.")
            % {
                "ref": recibo.reference or recibo.id,
                "fecha": timezone.localtime(firma.signed_at).strftime("%d/%m/%Y %H:%M"),
            },
        )
    else:
        messages.info(request, _("Este recibo ya estaba firmado."))

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"ok": True, "firmado": True})
    return redirect("recibo-detalle", id=recibo.id)
