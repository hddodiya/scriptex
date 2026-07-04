"""
run.py — Application entry point.

Starts the Flask development server.
For production, use wsgi.py with gunicorn.
"""

import os
from app import create_app

# Create application instance
app = create_app()

if __name__ == '__main__':
    # Development server
    # Port 5000 is reserved by AirPlay Receiver on macOS Monterey+, which
    # prevents iOS/Safari connections to the dev server on a Mac.
    # Using 5001 avoids this conflict. Override via the PORT env variable.
    app.run(
        host='0.0.0.0',
        port=int(os.environ.get('PORT', 5001)),
        debug=True
    )
