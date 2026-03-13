# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Library update routes.

Endpoints:
- POST /api/library/update - Trigger library update
- GET  /api/library/update/stream - Stream update progress (SSE)
- POST /api/processors/reload - Reload processors.js
"""

import json
import queue
import re
import subprocess
import sys
import threading
from pathlib import Path

from flask import Blueprint, Response, jsonify, request

from ..utils import get_config_path

library_bp = Blueprint('library', __name__)

# Global queue for streaming update progress
update_queue = queue.Queue()


def run_library_update(config_path: str | None = None, kit_path: str | None = None) -> None:
    """Run library update in a separate thread."""
    try:
        update_queue.put({'type': 'status', 'message': 'Starting library update...'})

        # Build command
        script_path = Path(__file__).parent.parent.parent / 'update_library.py'
        cmd = [sys.executable, str(script_path)]

        if config_path:
            cmd.extend(['--config', config_path])
        elif kit_path:
            cmd.extend(['--kit-path', kit_path])

        update_queue.put({'type': 'status', 'message': f'Running: {" ".join(cmd)}'})

        # Run update script
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )

        # Stream output
        for line in process.stdout:
            line = line.rstrip()
            if line:
                update_queue.put({'type': 'output', 'message': line})

        process.wait()

        if process.returncode == 0:
            update_queue.put({'type': 'success', 'message': 'Library update complete!'})
        else:
            update_queue.put({'type': 'error', 'message': f'Update failed with exit code {process.returncode}'})

    except Exception as e:
        update_queue.put({'type': 'error', 'message': f'Error: {str(e)}'})
    finally:
        update_queue.put({'type': 'done'})


@library_bp.route('/api/library/update', methods=['POST'])
def update_library():
    """Trigger library update."""
    try:
        data = request.json
        config_name = data.get('configName')  # New: config name to use
        config_path = data.get('configPath')
        kit_path = data.get('kitPath')

        # Clear queue first
        while not update_queue.empty():
            update_queue.get()

        # If config name provided, switch to it and get the config path
        if config_name:
            # Switch to the new config using aif-pipeline config use
            update_queue.put({'type': 'status', 'message': f'Switching to config: {config_name}'})

            result = subprocess.run(
                ['aif-pipeline', 'config', 'use', config_name],
                capture_output=True,
                text=True
            )

            if result.returncode != 0:
                return jsonify({
                    'success': False,
                    'error': f'Failed to switch config: {result.stderr}'
                })

            update_queue.put({'type': 'status', 'message': f'Switched to {config_name}'})

            # Now get the active config path (which should be the one we just switched to)
            config_path = str(get_config_path())

        if not config_path and not kit_path:
            return jsonify({
                'success': False,
                'error': 'Either configName, configPath, or kitPath must be provided'
            })

        # Start update in background thread
        thread = threading.Thread(
            target=run_library_update,
            args=(config_path, kit_path),
            daemon=True
        )
        thread.start()

        return jsonify({
            'success': True,
            'message': 'Update started'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@library_bp.route('/api/library/update/stream')
def update_stream():
    """Stream update progress via Server-Sent Events."""
    def generate():
        while True:
            try:
                msg = update_queue.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"

                if msg.get('type') == 'done':
                    break
            except queue.Empty:
                # Send keepalive
                yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"

    return Response(generate(), mimetype='text/event-stream')


@library_bp.route('/api/processors/reload', methods=['POST'])
def reload_processors():
    """Reload processors.js and return updated data."""
    try:
        processors_file = Path(__file__).parent.parent.parent / 'processors.js'

        if not processors_file.exists():
            return jsonify({
                'success': False,
                'error': 'processors.js not found'
            })

        # Read file
        with open(processors_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # Extract processor count (rough estimate)
        matches = re.findall(r'^\s{1,100}\w+:\s{0,100}{', content, re.MULTILINE)
        count = len(matches)

        return jsonify({
            'success': True,
            'message': 'Processors reloaded',
            'count': count,
            'timestamp': processors_file.stat().st_mtime
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })
