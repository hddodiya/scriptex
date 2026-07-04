"""
wsgi.py — WSGI entry point for production.

Use with gunicorn:
    gunicorn -w 4 -b 0.0.0.0:8000 wsgi:app
"""

from app import create_app

# Create application instance
app = create_app('production')

if __name__ == '__main__':
    app.run()
