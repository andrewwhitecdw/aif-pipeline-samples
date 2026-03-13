# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Optimization routes.

Endpoints:
- POST /api/optimize/run - Start optimization
- POST /api/optimize/cancel - Cancel running optimization
- GET  /api/optimize/stream - Stream optimization progress (SSE)
"""

import json
import re
import queue
import subprocess
import threading
from pathlib import Path

from flask import Blueprint, Response, jsonify, request

from ..utils import kill_process_tree

# Regex for tqdm-style progress bars: "  0%|" or "100%|" etc.
_PROGRESS_RE = re.compile(r'\d{1,10}%\|')

optimize_bp = Blueprint('optimize', __name__)

# Global queue for streaming optimize progress
optimize_queue = queue.Queue()

# Active subprocess reference for cancellation
_optimize_process: subprocess.Popen | None = None
_optimize_cancelled = False


def run_optimize(input_path: str, output_path: str, preset_path: str) -> None:
    """Run aif-pipeline optimize in a separate thread."""
    global _optimize_process, _optimize_cancelled
    _optimize_cancelled = False
    try:
        optimize_queue.put({'type': 'status', 'message': 'Starting optimization...'})
        optimize_queue.put({'type': 'status', 'message': f'Input: {input_path}'})
        optimize_queue.put({'type': 'status', 'message': f'Output: {output_path}'})
        optimize_queue.put({'type': 'status', 'message': f'Preset: {preset_path}'})

        # Validate inputs
        input_path_obj = Path(input_path)
        if not input_path_obj.exists():
            optimize_queue.put({'type': 'error', 'message': f'Input path not found: {input_path}'})
            optimize_queue.put({'type': 'done'})
            return

        preset_path_obj = Path(preset_path)
        if not preset_path_obj.exists():
            optimize_queue.put({'type': 'error', 'message': f'Preset not found: {preset_path}'})
            optimize_queue.put({'type': 'done'})
            return

        # Build command
        cmd = [
            'aif-pipeline',
            'optimize',
            str(input_path),
            str(output_path),
            '--preset', str(preset_path)
        ]

        optimize_queue.put({'type': 'status', 'message': f'Running: {" ".join(cmd)}'})

        # Run optimize command
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        _optimize_process = process

        # Stream output — detect tqdm progress bars and send as 'progress' type
        for line in process.stdout:
            line = line.rstrip()
            if line:
                msg_type = 'progress' if _PROGRESS_RE.search(line) else 'output'
                optimize_queue.put({'type': msg_type, 'message': line})

        process.wait()

        if _optimize_cancelled:
            optimize_queue.put({'type': 'cancelled', 'message': 'Optimization cancelled by user.'})
        elif process.returncode == 0:
            optimize_queue.put({'type': 'success', 'message': 'Optimization complete!'})
        else:
            optimize_queue.put({'type': 'error', 'message': f'Optimization failed with exit code {process.returncode}'})

    except Exception as e:
        optimize_queue.put({'type': 'error', 'message': f'Error: {str(e)}'})
    finally:
        _optimize_process = None
        optimize_queue.put({'type': 'done'})


@optimize_bp.route('/api/optimize/run', methods=['POST'])
def optimize_run():
    """Trigger optimization."""
    try:
        data = request.json
        input_path = data.get('inputPath')
        output_path = data.get('outputPath')
        preset_path = data.get('presetPath')

        if not input_path:
            return jsonify({
                'success': False,
                'error': 'Input path is required'
            })

        if not output_path:
            return jsonify({
                'success': False,
                'error': 'Output path is required'
            })

        if not preset_path:
            return jsonify({
                'success': False,
                'error': 'Preset path is required'
            })

        # Clear queue first
        while not optimize_queue.empty():
            optimize_queue.get()

        # Start optimization in background thread
        thread = threading.Thread(
            target=run_optimize,
            args=(input_path, output_path, preset_path),
            daemon=True
        )
        thread.start()

        return jsonify({
            'success': True,
            'message': 'Optimization started'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@optimize_bp.route('/api/optimize/cancel', methods=['POST'])
def optimize_cancel():
    """Cancel a running optimization by terminating the subprocess tree."""
    global _optimize_process, _optimize_cancelled
    proc = _optimize_process
    if proc is None or proc.poll() is not None:
        return jsonify({'success': False, 'error': 'No optimization is currently running'})

    try:
        _optimize_cancelled = True
        kill_process_tree(proc)
        return jsonify({'success': True, 'message': 'Optimization cancelled'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@optimize_bp.route('/api/optimize/stream')
def optimize_stream():
    """Stream optimization progress via Server-Sent Events."""
    def generate():
        while True:
            try:
                msg = optimize_queue.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"

                if msg.get('type') == 'done':
                    break
            except queue.Empty:
                # Send keepalive
                yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"

    return Response(generate(), mimetype='text/event-stream')
