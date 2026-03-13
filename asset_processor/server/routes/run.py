# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Pipeline run routes.

Endpoints:
- POST /api/run/start  - Start end-to-end pipeline
- POST /api/run/cancel  - Cancel running pipeline
- GET  /api/run/stream  - Stream pipeline progress (SSE)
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
# Regex for step headers (bold text from rich console)
_STEP_RE = re.compile(r'Step \d{1,10}/\d{1,10}')

run_bp = Blueprint('run', __name__)

# Global queue for streaming run progress
run_queue: queue.Queue = queue.Queue()

# Active subprocess reference for cancellation
_run_process: subprocess.Popen | None = None
_run_cancelled = False


def execute_pipeline(input_path: str, output_path: str,
                     spec_path: str | None, preset_path: str | None,
                     steps: list[str], skip_existing: bool) -> None:
    """Run aif-pipeline run in a separate thread."""
    global _run_process, _run_cancelled
    _run_cancelled = False
    try:
        run_queue.put({'type': 'status', 'message': 'Starting pipeline...'})
        run_queue.put({'type': 'status', 'message': f'Input: {input_path}'})
        run_queue.put({'type': 'status', 'message': f'Output: {output_path}'})
        run_queue.put({'type': 'status', 'message': f'Steps: {", ".join(steps)}'})

        # Validate inputs
        input_path_obj = Path(input_path)
        if not input_path_obj.exists():
            run_queue.put({'type': 'error', 'message': f'Input path not found: {input_path}'})
            run_queue.put({'type': 'done'})
            return

        # Build command
        cmd = [
            'aif-pipeline',
            'run',
            str(input_path),
            str(output_path),
        ]

        # Optional spec
        if spec_path:
            spec_path_obj = Path(spec_path)
            if spec_path_obj.exists():
                cmd.extend(['--spec', str(spec_path)])
                run_queue.put({'type': 'status', 'message': f'Spec: {spec_path}'})
            else:
                run_queue.put({'type': 'status', 'message': f'Warning: Spec file not found: {spec_path}, using config default'})

        # Optional preset
        if preset_path:
            preset_path_obj = Path(preset_path)
            if preset_path_obj.exists():
                cmd.extend(['--preset', str(preset_path)])
                run_queue.put({'type': 'status', 'message': f'Preset: {preset_path}'})
            else:
                run_queue.put({'type': 'status', 'message': f'Warning: Preset file not found: {preset_path}, using config default'})

        # Steps (only if not running all three)
        all_steps = {'convert', 'optimize', 'validate'}
        if set(steps) != all_steps:
            if 'validate' not in steps:
                cmd.append('--no-validate')
            else:
                cmd.extend(['--steps', ','.join(steps)])

        # Skip existing
        if skip_existing:
            cmd.append('--skip-existing')

        run_queue.put({'type': 'status', 'message': f'Running: {" ".join(cmd)}'})

        # Run the command
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        _run_process = process

        # Stream output
        for line in process.stdout:
            line = line.rstrip()
            if line:
                if _PROGRESS_RE.search(line):
                    msg_type = 'progress'
                elif _STEP_RE.search(line):
                    msg_type = 'step'
                else:
                    msg_type = 'output'
                run_queue.put({'type': msg_type, 'message': line})

        process.wait()

        if _run_cancelled:
            run_queue.put({'type': 'cancelled', 'message': 'Pipeline cancelled by user.'})
        elif process.returncode == 0:
            run_queue.put({'type': 'success', 'message': 'Pipeline completed successfully!'})
        else:
            run_queue.put({'type': 'error', 'message': f'Pipeline failed with exit code {process.returncode}'})

    except Exception as e:
        run_queue.put({'type': 'error', 'message': f'Error: {str(e)}'})
    finally:
        _run_process = None
        run_queue.put({'type': 'done'})


@run_bp.route('/api/run/start', methods=['POST'])
def run_start():
    """Trigger pipeline execution."""
    try:
        data = request.json
        input_path = data.get('inputPath')
        output_path = data.get('outputPath')
        spec_path = data.get('specPath')
        preset_path = data.get('presetPath')
        steps = data.get('steps', ['convert', 'optimize', 'validate'])
        skip_existing = data.get('skipExisting', False)

        if not input_path:
            return jsonify({'success': False, 'error': 'Input path is required'})
        if not output_path:
            return jsonify({'success': False, 'error': 'Output path is required'})

        # Clear queue
        while not run_queue.empty():
            run_queue.get()

        # Start in background thread
        thread = threading.Thread(
            target=execute_pipeline,
            args=(input_path, output_path, spec_path, preset_path, steps, skip_existing),
            daemon=True
        )
        thread.start()

        return jsonify({'success': True, 'message': 'Pipeline started'})

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@run_bp.route('/api/run/cancel', methods=['POST'])
def run_cancel():
    """Cancel a running pipeline by terminating the subprocess tree."""
    global _run_process, _run_cancelled
    proc = _run_process
    if proc is None or proc.poll() is not None:
        return jsonify({'success': False, 'error': 'No pipeline is currently running'})

    try:
        _run_cancelled = True
        kill_process_tree(proc)
        return jsonify({'success': True, 'message': 'Pipeline cancelled'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@run_bp.route('/api/run/stream')
def run_stream():
    """Stream pipeline progress via Server-Sent Events."""
    def generate():
        while True:
            try:
                msg = run_queue.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"

                if msg.get('type') == 'done':
                    break
            except queue.Empty:
                # Send keepalive
                yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"

    return Response(generate(), mimetype='text/event-stream')
