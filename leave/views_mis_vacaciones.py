"""
views_mis_vacaciones.py

Sección del empleado: "Mis vacaciones" (INNOVA).

- Calendario anual con los días del empleado:
    * ✅ aprobado  (turquesa #1BB5A4)
    * ⏳ pendiente (ámbar)
    * ✗ rechazado  (rojo suave)
- Formulario para elegir días y enviar la solicitud.
- Cuando el empleador la aprueba desde "Leave Requests", el día queda
  guardado en el calendario con el OK.
"""

import calendar as calendar_mod
from datetime import date, timedelta

from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from employee.models import Employee
from horilla.decorators import login_required
from leave.models import LeaveRequest, LeaveType

MESES = [
    _("Enero"),
    _("Febrero"),
    _("Marzo"),
    _("Abril"),
    _("Mayo"),
    _("Junio"),
    _("Julio"),
    _("Agosto"),
    _("Septiembre"),
    _("Octubre"),
    _("Noviembre"),
    _("Diciembre"),
]

ESTADOS_COLOR = {
    "aprobado": "#1BB5A4",
    "pendiente": "#f59e0b",
    "rechazado": "#ef4444",
    "cancelado": "#9ca3af",
}


def _employee_of(request):
    try:
        return request.user.employee_get
    except Exception:
        return Employee.objects.filter(employee_user_id=request.user).first()


def _tipo_vacaciones():
    """El tipo de vacaciones del portal (creado en la semilla de INNOVA)."""
    return (
        LeaveType.objects.filter(name__icontains="vacacion").first()
        or LeaveType.objects.order_by("id").first()
    )


def _estado_dia(d, marcas):
    """Estado de un día concreto: aprobado > pendiente > rechazado."""
    if d in marcas["aprobado"]:
        return "aprobado"
    if d in marcas["pendiente"]:
        return "pendiente"
    if d in marcas["rechazado"]:
        return "rechazado"
    return ""


def _marcas_de_solicitudes(solicitudes):
    """Expande cada solicitud en el conjunto de fechas que abarca."""
    marcas = {"aprobado": set(), "pendiente": set(), "rechazado": set()}
    for s in solicitudes:
        if s.status in ("cancelled",):
            continue
        if s.start_date is None:
            continue
        fin = s.end_date or s.start_date
        if fin < s.start_date:
            s.start_date, fin = fin, s.start_date
        if s.status in ("approved", "cancel_requested"):
            clave = "aprobado"
        elif s.status == "requested":
            clave = "pendiente"
        else:
            clave = "rechazado"
        d = s.start_date
        while d <= fin:
            marcas[clave].add(d)
            d += timedelta(days=1)
    return marcas


@login_required
def mis_vacaciones(request):
    """Calendario anual de vacaciones + saldo + solicitudes del empleado."""
    employee = _employee_of(request)
    hoy = timezone.localdate()
    anio_param = request.GET.get("anio")

    solicitudes = (
        LeaveRequest.objects.filter(employee_id=employee).order_by("-id")
        if employee is not None
        else LeaveRequest.objects.none()
    )

    # Año por defecto: el actual si tiene días pedidos; si no, el de la
    # solicitud más reciente (así las vacaciones pedidas para el año que
    # viene se ven sin tener que navegar).
    anios_con_dias = {
        y
        for s in solicitudes
        for y in ({s.start_date.year} if s.start_date else set())
    }
    if anio_param:
        try:
            anio = int(anio_param)
        except (TypeError, ValueError):
            anio = None
    else:
        anio = None
    if anio is None:
        anio = hoy.year if hoy.year in anios_con_dias else (
            max(anios_con_dias) if anios_con_dias else hoy.year
        )
    marcas = _marcas_de_solicitudes(solicitudes)

    # --- Calendario de 12 meses ---
    meses = []
    for num_mes in range(1, 13):
        primer_dia, total_dias = calendar_mod.monthrange(anio, num_mes)
        # calendar: lunes=0 ... domingo=6 — el calendario arranca en lunes.
        celdas = [None] * primer_dia
        for dia in range(1, total_dias + 1):
            d = date(anio, num_mes, dia)
            estado = _estado_dia(d, marcas)
            celdas.append(
                {
                    "dia": dia,
                    "estado": estado,
                    "hoy": d == hoy,
                    "es_pasado": d < hoy,
                    "color": ESTADOS_COLOR.get(estado, ""),
                }
            )
        semanas = [celdas[i : i + 7] for i in range(0, len(celdas), 7)]
        # Completa la última semana a 7 celdas.
        while semanas and len(semanas[-1]) < 7:
            semanas[-1].append(None)
        meses.append({"nombre": MESES[num_mes - 1], "numero": num_mes, "semanas": semanas})

    # --- Saldo ---
    tipo = _tipo_vacaciones()
    total_dias = float(tipo.total_days or tipo.count or 0) if tipo else 0
    aprobados = sum(
        float(s.requested_days or 0)
        for s in solicitudes
        if s.status in ("approved", "cancel_requested")
    )
    pendientes = sum(
        float(s.requested_days or 0) for s in solicitudes if s.status == "requested"
    )

    estados_lbl = {
        "approved": _("Aprobado"),
        "cancel_requested": _("Cancelación pedida"),
        "requested": _("Pendiente"),
        "rejected": _("Rechazado"),
        "cancelled": _("Cancelado"),
    }

    filas = []
    for s in solicitudes:
        filas.append(
            {
                "solicitud": s,
                "estado_lbl": estados_lbl.get(s.status, s.status),
                "rango": f"{s.start_date:%d/%m/%Y}"
                + (f" — {s.end_date:%d/%m/%Y}" if s.end_date and s.end_date != s.start_date else ""),
            }
        )

    return render(
        request,
        "leave/mis_vacaciones/calendario.html",
        {
            "anio": anio,
            "meses": meses,
            "filas": filas,
            "tipo": tipo,
            "saldo_total": total_dias,
            "aprobados": aprobados,
            "pendientes": pendientes,
            "disponible": total_dias - aprobados,
            "estados_color": ESTADOS_COLOR,
            "tiene_solicitudes": solicitudes.exists(),
        },
    )


@login_required
def solicitud_vacaciones(request):
    """Elegir días y enviar la solicitud de vacaciones."""
    employee = _employee_of(request)
    if employee is None:
        messages.error(request, _("Tu usuario no tiene un empleado asociado."))
        return redirect("my-dashboard")

    tipo = _tipo_vacaciones()
    if tipo is None:
        messages.error(request, _("No hay un tipo de vacaciones configurado."))
        return redirect("mis-vacaciones")

    hoy = timezone.localdate()
    solicitudes = LeaveRequest.objects.filter(employee_id=employee)
    marcas = _marcas_de_solicitudes(solicitudes)
    total_dias = float(tipo.total_days or tipo.count or 0)
    aprobados = sum(
        float(s.requested_days or 0)
        for s in solicitudes
        if s.status in ("approved", "cancel_requested")
    )

    if request.method == "POST":
        inicio_s = request.POST.get("start_date", "").strip()
        fin_s = request.POST.get("end_date", "").strip() or inicio_s
        motivo = (request.POST.get("description", "") or "").strip()

        try:
            inicio = date.fromisoformat(inicio_s)
            fin = date.fromisoformat(fin_s)
        except ValueError:
            messages.error(request, _("Fechas inválidas. Elegí el inicio y el fin."))
            return redirect("solicitud-vacaciones")

        if fin < inicio:
            messages.error(request, _("La fecha de fin no puede ser anterior al inicio."))
            return redirect("solicitud-vacaciones")

        dias = (fin - inicio).days + 1
        if dias <= 0:
            messages.error(request, _("Elegí al menos un día."))
            return redirect("solicitud-vacaciones")

        # Solapamiento con solicitudes que no estén rechazadas/canceladas.
        solapes = [
            s
            for s in solicitudes
            if s.status not in ("rejected", "cancelled")
            and s.start_date
            and (s.end_date or s.start_date) >= inicio
            and s.start_date <= fin
        ]
        if solapes:
            messages.error(
                request,
                _("Esos días ya tienen una solicitud pedidos (o aprobados)."),
            )
            return redirect("solicitud-vacaciones")

        if aprobados + dias > total_dias + 0.001:
            messages.error(
                request,
                _(
                    "No te alcanzan los días: te quedan %(dispo)s disponibles "
                    "y pedís %(pides)s."
                )
                % {"dispo": total_dias - aprobados, "pides": dias},
            )
            return redirect("solicitud-vacaciones")

        LeaveRequest.objects.create(
            employee_id=employee,
            leave_type_id=tipo,
            start_date=inicio,
            end_date=fin,
            requested_days=dias,
            description=motivo or _("Solicitud desde Mis vacaciones"),
            status="requested",
            requested_date=hoy,
            created_by=employee,
        )
        messages.success(
            request,
            _(
                "Solicitud enviada: %(dias)s día(s) del %(inicio)s al %(fin)s. "
                "Tu empleador la tiene que aprobar."
            )
            % {"dias": dias, "inicio": inicio.strftime("%d/%m/%Y"), "fin": fin.strftime("%d/%m/%Y")},
        )
        return redirect("mis-vacaciones")

    context = {
        "tipo": tipo,
        "hoy": hoy,
        "saldo_total": total_dias,
        "aprobados": aprobados,
        "disponible": total_dias - aprobados,
        "default_inicio": hoy.isoformat(),
        "default_fin": hoy.isoformat(),
    }
    return render(request, "leave/mis_vacaciones/solicitar.html", context)
