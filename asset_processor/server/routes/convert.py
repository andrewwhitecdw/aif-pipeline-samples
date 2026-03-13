# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Conversion routes.

Endpoints:
- POST /api/convert/run - Start conversion
- POST /api/convert/cancel - Cancel running conversion
- GET  /api/convert/stream - Stream conversion progress (SSE)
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

convert_bp = Blueprint('convert', __name__)

# Global queue for streaming convert progress
convert_queue = queue.Queue()

# Active subprocess reference for cancellation
_convert_process: subprocess.Popen | None = None
_convert_cancelled = False


def run_convert(input_path: str, output_path: str, spec_path: str | None) -> None:
    """Run aif-pipeline convert in a separate thread."""
    global _convert_process, _convert_cancelled
    _convert_cancelled = False
    try:
        convert_queue.put({'type': 'status', 'message': 'Starting conversion...'})
        convert_queue.put({'type': 'status', 'message': f'Input: {input_path}'})
        convert_queue.put({'type': 'status', 'message': f'Output: {output_path}'})

        # Validate inputs
        input_path_obj = Path(input_path)
        if not input_path_obj.exists():
            convert_queue.put({'type': 'error', 'message': f'Input path not found: {input_path}'})
            convert_queue.put({'type': 'done'})
            return

        # Build command
        cmd = [
            'aif-pipeline',
            'convert',
            str(input_path),
            str(output_path)
        ]

        if spec_path:
            spec_path_obj = Path(spec_path)
            if spec_path_obj.exists():
                cmd.extend(['--spec', str(spec_path)])
                convert_queue.put({'type': 'status', 'message': f'Spec: {spec_path}'})
            else:
                convert_queue.put({'type': 'status', 'message': 'Warning: Spec file not found, using config default'})
        else:
            convert_queue.put({'type': 'status', 'message': 'Using spec from config.yaml'})

        convert_queue.put({'type': 'status', 'message': f'Running: {" ".join(cmd)}'})

        # Run convert command
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        _convert_process = process

        # Stream output — detect tqdm progress bars and send as 'progress' type
        for line in process.stdout:
            line = line.rstrip()
            if line:
                msg_type = 'progress' if _PROGRESS_RE.search(line) else 'output'
                convert_queue.put({'type': msg_type, 'message': line})

        process.wait()

        if _convert_cancelled:
            convert_queue.put({'type': 'cancelled', 'message': 'Conversion cancelled by user.'})
        elif process.returncode == 0:
            convert_queue.put({'type': 'success', 'message': 'Conversion complete!'})
        else:
            convert_queue.put({'type': 'error', 'message': f'Conversion failed with exit code {process.returncode}'})

    except Exception as e:
        convert_queue.put({'type': 'error', 'message': f'Error: {str(e)}'})
    finally:
        _convert_process = None
        convert_queue.put({'type': 'done'})


@convert_bp.route('/api/convert/run', methods=['POST'])
def convert_run():
    """Trigger conversion."""
    try:
        data = request.json
        input_path = data.get('inputPath')
        output_path = data.get('outputPath')
        spec_path = data.get('specPath')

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

        # Clear queue first
        while not convert_queue.empty():
            convert_queue.get()

        # Start conversion in background thread
        thread = threading.Thread(
            target=run_convert,
            args=(input_path, output_path, spec_path),
            daemon=True
        )
        thread.start()

        return jsonify({
            'success': True,
            'message': 'Conversion started'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@convert_bp.route('/api/convert/cancel', methods=['POST'])
def convert_cancel():
    """Cancel a running conversion by terminating the subprocess tree."""
    global _convert_process, _convert_cancelled
    proc = _convert_process
    if proc is None or proc.poll() is not None:
        return jsonify({'success': False, 'error': 'No conversion is currently running'})

    try:
        _convert_cancelled = True
        kill_process_tree(proc)
        return jsonify({'success': True, 'message': 'Conversion cancelled'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@convert_bp.route('/api/convert/stream')
def convert_stream():
    """Stream conversion progress via Server-Sent Events."""
    def generate():
        while True:
            try:
                msg = convert_queue.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"

                if msg.get('type') == 'done':
                    break
            except queue.Empty:
                # Send keepalive
                yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"

    return Response(generate(), mimetype='text/event-stream')


@convert_bp.route('/api/convert/specs', methods=['GET'])
def list_specs():
    """List available converter spec files from scripts/data/."""
    try:
        # asset_processor/server/routes/convert.py -> asset_processor/ -> aif-pipeline-samples/
        repo_root = Path(__file__).parent.parent.parent.parent
        data_dir = repo_root / 'scripts' / 'data'

        specs = []
        if data_dir.exists():
            for f in sorted(data_dir.glob('*_spec.json')):
                specs.append({
                    'name': f.stem,            # e.g. "creo_spec"
                    'filename': f.name,        # e.g. "creo_spec.json"
                    'path': str(f),            # absolute path
                })

        return jsonify({
            'success': True,
            'specs': specs,
            'dataDir': str(data_dir)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e), 'specs': []})
