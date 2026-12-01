"""Vercel entrypoint: expose the Django WSGI app."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config.wsgi import application  # noqa: E402

app = application
