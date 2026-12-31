"""
WSGI config for horilla project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/4.1/howto/deployment/wsgi/
"""

import os
import sys

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "horilla.settings")

# Run migrations and create superuser automatically on startup (for Render free plan without shell access)
if os.environ.get("RENDER"):
    try:
        import django
        django.setup()
        from django.core.management import call_command
        call_command("migrate", "--run-syncdb", verbosity=0)
        print("Migrations completed", file=sys.stderr)
        
        # Create superuser if it doesn't exist
        from horilla_auth.models import HorillaUser
        if not HorillaUser.objects.filter(username="admin").exists():
            HorillaUser.objects.create_superuser("admin", "admin@innova.com", "Innova2026!")
            print("Superuser 'admin' created", file=sys.stderr)
    except Exception as e:
        print(f"Startup warning: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)

from django.core.wsgi import get_wsgi_application

application = get_wsgi_application()
