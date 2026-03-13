# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Main Flask application factory and entry point.

This module creates and configures the Flask application with all route blueprints.
"""

import argparse
import os

from flask import Flask, jsonify, render_template, send_from_directory
from flask_cors import CORS
from flask_wtf.csrf import CSRFError, CSRFProtect, generate_csrf

from .routes import (
    config_bp,
    convert_bp,
    files_bp,
    library_bp,
    metadata_bp,
    optimize_bp,
    run_bp,
    validate_bp,
)


def _session_secret() -> bytes:
    """Return a secret for Flask session signing (CSRF tokens, etc.).

    Reads ``FLASK_SECRET_KEY`` from the environment when set, otherwise
    generates a random 32-byte key on each startup.  A per-run random key
    is acceptable for this local development tool.
    """
    env = os.environ.get('FLASK_SECRET_KEY')
    return env.encode() if env else os.urandom(32)


def create_app(static_folder: str = '.') -> Flask:
    """
    Create and configure the Flask application.
    
    Args:
        static_folder: Path to the static files folder (default: current directory)
    
    Returns:
        Configured Flask application
    """
    app = Flask(__name__, static_folder=static_folder, template_folder=static_folder)
    app.config.update(SECRET_KEY=_session_secret())
    CORS(app, origins=[r"http://localhost:\d+", r"http://127\.0\.0\.1:\d+"])
    CSRFProtect(app)

    # Register blueprints
    app.register_blueprint(config_bp)
    app.register_blueprint(convert_bp)
    app.register_blueprint(files_bp)
    app.register_blueprint(library_bp)
    app.register_blueprint(metadata_bp)
    app.register_blueprint(optimize_bp)
    app.register_blueprint(run_bp)
    app.register_blueprint(validate_bp)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        """Return JSON with a fresh token so the client can retry."""
        return jsonify({
            'success': False,
            'error': 'csrf_expired',
            'csrf_token': generate_csrf(),
        }), 400

    @app.route('/api/csrf-token')
    def csrf_token_endpoint():
        """Return a fresh CSRF token (establishes a new session if needed)."""
        return jsonify({'csrf_token': generate_csrf()})

    # Health check
    @app.route('/api/health')
    def health():
        """Simple health check endpoint."""
        return jsonify({'ok': True})

    # Static file routes
    @app.route('/')
    def index():
        """Serve the main HTML page (rendered via Jinja2 for CSRF token injection)."""
        resp = app.make_response(render_template('index.html'))
        resp.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        return resp

    @app.route('/index.html')
    def index_html():
        """Redirect /index.html to / so Jinja2 renders the CSRF token."""
        return index()

    @app.route('/<path:path>')
    def serve_file(path):
        """Serve static files."""
        return send_from_directory(static_folder, path)

    return app


def _find_available_port(host: str, start_port: int, max_attempts: int = 20) -> int:
    """Find an available port starting from *start_port*."""
    import socket
    for offset in range(max_attempts):
        port = start_port + offset
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind((host, port))
                return port
        except OSError:
            continue
    raise RuntimeError(f"No available port found in range {start_port}-{start_port + max_attempts - 1}")


def main():
    """Main entry point for the server."""
    parser = argparse.ArgumentParser(
        description='AIF Asset Processor - Web Server'
    )
    parser.add_argument(
        '--port',
        type=int,
        default=8080,
        help='Preferred port (default: 8080). If taken, the next available port is used automatically.'
    )
    parser.add_argument(
        '--host',
        default='127.0.0.1',
        help='Host to bind to (default: 127.0.0.1)'
    )
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Run in debug mode'
    )

    args = parser.parse_args()

    # Get the static folder path (parent of server/ package)
    static_folder = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    app = create_app(static_folder=static_folder)

    port = _find_available_port(args.host, args.port)
    if port != args.port:
        print(f"Note: Port {args.port} is in use, using port {port} instead.")

    print("=" * 70)
    print("AIF Asset Processor - Web Server")
    print("=" * 70)
    print(f"\nServer starting on http://{args.host}:{port}")
    print(f"\nOpen your browser to: http://{args.host}:{port}")
    print("\nPress Ctrl+C to stop the server")
    print("=" * 70)

    try:
        app.run(
            host=args.host,
            port=port,
            debug=args.debug,
            threaded=True
        )
    except KeyboardInterrupt:
        print("\n\nServer stopped.")


if __name__ == '__main__':
    main()
