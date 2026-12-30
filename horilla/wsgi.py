"""
WSGI config for horilla project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.1/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "horilla.settings")

# Run migrations and create superuser automatically on startup (for Render free plan without shell access)
if os.environ.get("RENDER") or os.environ.get("RUN_MAIN"):
    import django
    django.setup()
    from django.core.management import call_command
    try:
        call_command("migrate", "--run-syncdb", verbosity=0)
    except Exception as e:
        print(f"Migration warning: {e}")
    # Create superuser if it doesn't exist
    try:
        from horilla_auth.models import HorillaUser
        if not HorillaUser.objects.filter(username="admin").exists():
            HorillaUser.objects.create_superuser("admin", "admin@innova.com", "Innova2026!")
            print("Superuser 'admin' created")
    except Exception as e:
        print(f"Superuser warning: {e}")

application = get_wsgi_application()
