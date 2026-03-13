# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Validation routes.

Endpoints:
- POST /api/validate/run - Start Kit validation (aif-pipeline validate)
- POST /api/validate/cancel - Cancel running Kit validation
- GET  /api/validate/stream - Stream Kit validation progress (SSE)
- POST /api/oav/run - Start Omni validation (uv run validate)
- GET  /api/oav/stream - Stream Omni validation progress (SSE)
"""

import json
import re
import queue
import subprocess
import threading
import time
from pathlib import Path

from flask import Blueprint, Response, jsonify, request

from ..utils import find_uv, kill_process_tree

# Regex for tqdm-style progress bars: "  0%|" or "100%|" etc.
_PROGRESS_RE = re.compile(r'\d{1,10}%\|')

validate_bp = Blueprint('validate', __name__)

# Global queues for streaming progress
validate_queue = queue.Queue()
oav_queue = queue.Queue()

# Active subprocess reference for cancellation
_validate_process: subprocess.Popen | None = None
_validate_cancelled = False

# Log files written by validation script that we skip when tailing (summary/error logs)
VALIDATE_SKIP_LOG_NAMES = {'validation_errors.log', 'timed_out.log'}

def _is_skippable_log(log_path: Path) -> bool:
    """Return True for log files that should not be tailed as validation output.
    
    Covers summary/error logs and .kit.log files left by optimize.py / cad_convert.py.
    """
    return log_path.name in VALIDATE_SKIP_LOG_NAMES or log_path.name.endswith('.kit.log')

# Path to oav directory (relative to aif-pipeline-samples root)
# validate.py -> routes/ -> server/ -> asset_processor/ -> aif-pipeline-samples/
OAV_DIR = Path(__file__).parent.parent.parent.parent / 'oav'


def _tail_logs_into_queue(output_dir: Path, log_positions: dict, stop_event: threading.Event, out_queue: queue.Queue) -> None:
    """Background: poll output_dir for *.log, read new content, push to out_queue. Skip VALIDATE_SKIP_LOG_NAMES."""
    while not stop_event.is_set():
        if not output_dir.exists() or not output_dir.is_dir():
            stop_event.wait(timeout=0.5)
            continue
        try:
            for log_path in sorted(output_dir.glob("*.log")):
                if _is_skippable_log(log_path):
                    continue
                key = str(log_path)
                try:
                    with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
                        pos = log_positions.get(key, 0)
                        f.seek(pos)
                        for line in f:
                            line = line.rstrip()
                            if line:
                                out_queue.put({'type': 'output', 'message': line})
                        log_positions[key] = f.tell()
                except (OSError, IOError):
                    pass
        except OSError:
            pass
        stop_event.wait(timeout=0.5)


def _flush_remaining_logs(output_dir: Path, log_positions: dict, out_queue: queue.Queue) -> None:
    """Read any remaining content from *.log in output_dir and push to out_queue."""
    if not output_dir.exists() or not output_dir.is_dir():
        return
    for log_path in sorted(output_dir.glob("*.log")):
        if _is_skippable_log(log_path):
            continue
        key = str(log_path)
        try:
            with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
                pos = log_positions.get(key, 0)
                f.seek(pos)
                for line in f:
                    line = line.rstrip()
                    if line:
                        out_queue.put({'type': 'output', 'message': line})
        except (OSError, IOError):
            pass


def run_validate(input_path: str, output_path: str, fix: bool = False, fix_output_path: str = None, skip_existing: bool = False) -> None:
    """Run aif-pipeline validate in a separate thread. Streams Kit .log from output dir into progress."""
    global _validate_process, _validate_cancelled
    _validate_cancelled = False
    try:
        validate_queue.put({'type': 'status', 'message': 'Starting validation...'})
        validate_queue.put({'type': 'status', 'message': f'Input: {input_path}'})
        validate_queue.put({'type': 'status', 'message': f'Output: {output_path}'})

        # Validate inputs
        input_path_obj = Path(input_path)
        if not input_path_obj.exists():
            validate_queue.put({'type': 'error', 'message': f'Input path not found: {input_path}'})
            validate_queue.put({'type': 'done'})
            return

        output_path_obj = Path(output_path).resolve()

        # Build command
        cmd = [
            'aif-pipeline',
            'validate',
            str(input_path),
            str(output_path)
        ]

        if fix:
            cmd.append('--fix')
            validate_queue.put({'type': 'status', 'message': 'Fix mode enabled'})
            if fix_output_path:
                cmd.extend(['--output-assets', str(fix_output_path)])
                validate_queue.put({'type': 'status', 'message': f'Fixed assets output: {fix_output_path}'})
            else:
                validate_queue.put({'type': 'status', 'message': 'Fixed assets: MODIFYING IN-PLACE'})

        if skip_existing:
            cmd.append('--skip-existing')
            validate_queue.put({'type': 'status', 'message': 'Skipping existing results'})

        validate_queue.put({'type': 'status', 'message': f'Running: {" ".join(cmd)}'})
        validate_queue.put({'type': 'status', 'message': 'Progress below is from Kit log(s) in the output folder (e.g. <name>.log).'})

        # Run validate command
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )
        _validate_process = process

        log_positions = {}
        stop_tailing = threading.Event()
        tail_thread = threading.Thread(
            target=_tail_logs_into_queue,
            args=(output_path_obj, log_positions, stop_tailing, validate_queue),
            daemon=True
        )
        tail_thread.start()

        # Stream aif-pipeline stdout (high-level progress)
        for line in process.stdout:
            line = line.rstrip()
            if line:
                msg_type = 'progress' if _PROGRESS_RE.search(line) else 'output'
                validate_queue.put({'type': msg_type, 'message': line})

        process.wait()
        stop_tailing.set()
        tail_thread.join(timeout=2.0)
        # Flush any remaining log content
        _flush_remaining_logs(output_path_obj, log_positions, validate_queue)

        if _validate_cancelled:
            validate_queue.put({'type': 'cancelled', 'message': 'Validation cancelled by user.'})
        elif process.returncode == 0:
            validate_queue.put({'type': 'success', 'message': 'Validation complete!'})
        else:
            validate_queue.put({'type': 'error', 'message': f'Validation failed with exit code {process.returncode}'})

    except Exception as e:
        validate_queue.put({'type': 'error', 'message': f'Error: {str(e)}'})
    finally:
        _validate_process = None
        validate_queue.put({'type': 'done'})


@validate_bp.route('/api/validate/run', methods=['POST'])
def validate_run():
    """Trigger validation."""
    try:
        data = request.json
        input_path = data.get('inputPath')
        output_path = data.get('outputPath')
        fix = data.get('fix', False)
        fix_output_path = data.get('fixOutputPath')
        skip_existing = data.get('skipExisting', False)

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
        while not validate_queue.empty():
            validate_queue.get()

        # Start validation in background thread
        thread = threading.Thread(
            target=run_validate,
            args=(input_path, output_path, fix, fix_output_path, skip_existing),
            daemon=True
        )
        thread.start()

        return jsonify({
            'success': True,
            'message': 'Validation started'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@validate_bp.route('/api/validate/cancel', methods=['POST'])
def validate_cancel():
    """Cancel a running validation by terminating the subprocess tree."""
    global _validate_process, _validate_cancelled
    proc = _validate_process
    if proc is None or proc.poll() is not None:
        return jsonify({'success': False, 'error': 'No validation is currently running'})

    try:
        _validate_cancelled = True
        kill_process_tree(proc)
        return jsonify({'success': True, 'message': 'Validation cancelled'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@validate_bp.route('/api/validate/stream')
def validate_stream():
    """Stream validation progress via Server-Sent Events."""
    def generate():
        while True:
            try:
                msg = validate_queue.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"

                if msg.get('type') == 'done':
                    break
            except queue.Empty:
                # Send keepalive
                yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"

    return Response(generate(), mimetype='text/event-stream')


# ============================================================================
# Omni Asset Validator (OAV) Routes
# ============================================================================

def run_oav_validate(input_path: str, category: str = None, rule: str = None) -> None:
    """Run omni-asset-validator validation in a separate thread."""
    try:
        oav_queue.put({'type': 'status', 'message': 'Starting Omni Asset Validator...'})
        oav_queue.put({'type': 'status', 'message': f'Input: {input_path}'})

        # Validate inputs
        input_path_obj = Path(input_path)
        if not input_path_obj.exists():
            oav_queue.put({'type': 'error', 'message': f'Input file not found: {input_path}'})
            oav_queue.put({'type': 'done'})
            return

        # Check if oav directory exists
        if not OAV_DIR.exists():
            oav_queue.put({'type': 'error', 'message': f'OAV directory not found: {OAV_DIR}'})
            oav_queue.put({'type': 'done'})
            return

        # Build command: uv run validate [options] <input>
        uv = find_uv()
        cmd = [uv, 'run', 'validate']

        if rule:
            cmd.extend(['--rule', rule])
            oav_queue.put({'type': 'status', 'message': f'Rule: {rule}'})
        elif category:
            cmd.extend(['--category', category])
            oav_queue.put({'type': 'status', 'message': f'Category: {category}'})
        else:
            oav_queue.put({'type': 'status', 'message': 'Running all available rules'})

        cmd.append(str(input_path))

        oav_queue.put({'type': 'status', 'message': f'Running: {" ".join(cmd)}'})
        oav_queue.put({'type': 'status', 'message': f'Working directory: {OAV_DIR}'})

        # Run validate command from oav directory
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True,
            cwd=str(OAV_DIR)
        )

        # Stream output
        for line in process.stdout:
            line = line.rstrip()
            if line:
                # Color-code certain outputs
                if 'PASS' in line or 'passed' in line.lower():
                    oav_queue.put({'type': 'success', 'message': line})
                elif 'FAIL' in line or 'failed' in line.lower() or 'ERROR' in line:
                    oav_queue.put({'type': 'error', 'message': line})
                elif 'WARN' in line or 'warning' in line.lower():
                    oav_queue.put({'type': 'warning', 'message': line})
                else:
                    oav_queue.put({'type': 'output', 'message': line})

        process.wait()

        if process.returncode == 0:
            oav_queue.put({'type': 'success', 'message': '✅ Validation complete - all checks passed!'})
        else:
            oav_queue.put({'type': 'warning', 'message': f'Validation complete with issues (exit code {process.returncode})'})

    except FileNotFoundError:
        oav_queue.put({'type': 'error', 'message': f'uv command not found (searched PATH and ~/.local/bin, ~/.cargo/bin). Please install uv: https://docs.astral.sh/uv/getting-started/installation/'})
    except Exception as e:
        oav_queue.put({'type': 'error', 'message': f'Error: {str(e)}'})
    finally:
        oav_queue.put({'type': 'done'})


@validate_bp.route('/api/oav/run', methods=['POST'])
def oav_run():
    """Trigger omni-asset-validator validation."""
    try:
        data = request.json
        input_path = data.get('inputPath')
        category = data.get('category', '')
        rule = data.get('rule', '')

        if not input_path:
            return jsonify({
                'success': False,
                'error': 'Input path is required'
            })

        # Clear queue first
        while not oav_queue.empty():
            oav_queue.get()

        # Start validation in background thread
        thread = threading.Thread(
            target=run_oav_validate,
            args=(input_path, category if category else None, rule if rule else None),
            daemon=True
        )
        thread.start()

        return jsonify({
            'success': True,
            'message': 'OAV validation started'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@validate_bp.route('/api/oav/stream')
def oav_stream():
    """Stream OAV validation progress via Server-Sent Events."""
    def generate():
        while True:
            try:
                msg = oav_queue.get(timeout=30)
                yield f"data: {json.dumps(msg)}\n\n"

                if msg.get('type') == 'done':
                    break
            except queue.Empty:
                # Send keepalive
                yield f"data: {json.dumps({'type': 'keepalive'})}\n\n"

    return Response(generate(), mimetype='text/event-stream')
