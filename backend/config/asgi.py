"""
ASGI config for BSK City Property Management & Operations Platform.
"""

import os
import sys
from pathlib import Path
from django.core.asgi import get_asgi_application

base_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(base_dir))
sys.path.insert(0, str(base_dir / "apps"))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

django_asgi_app = get_asgi_application()

try:
    from channels.routing import ProtocolTypeRouter, URLRouter
    # URLRouter will be configured as websocket consumers are created
    application = ProtocolTypeRouter({
        "http": django_asgi_app,
        # "websocket": ...
    })
except ImportError:
    application = django_asgi_app

