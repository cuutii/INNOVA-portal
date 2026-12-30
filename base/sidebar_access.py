"""
base/sidebar_access.py

Helpers de accesibilidad para el portal del empleado de INNOVA.

El menú lateral se arma en ``horilla.config.sidebar``: cada app expone su
``MENU``/``SUBMENUS`` y puede frenar la entrada con un ``ACCESSIBILITY`` (una
ruta a una función con firma ``f(request, menu, user_perms) -> bool``).

INNOVA muestra al empleado un menú reducido: Panel, Sammy IA, Asistencia,
Mis recibos y Mis vacaciones. Las secciones de administración (Empleado,
Nómina, Rendimiento, Activos, Tickets, Offboarding, ...) quedan reservadas
para el personal de staff.
"""


def staff_only(request, menu=None, user_perms=None, *args, **kwargs):
    """True solo para superusuarios / staff (el administrador de INNOVA)."""
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return False
    return bool(user.is_superuser or user.is_staff)


def employee_portal(request, menu=None, user_perms=None, *args, **kwargs):
    """True para cualquier empleado logueado (entrada propia del portal)."""
    user = getattr(request, "user", None)
    return bool(user is not None and getattr(user, "is_authenticated", False))


def employee_from_request(request):
    """
    Devuelve el ``Employee`` del usuario logueado o ``None`` si no tiene
    fila de empleado asociada.
    """
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    try:
        from employee.models import Employee

        return Employee.objects.filter(employee_user_id=user).first()
    except Exception:
        return None
