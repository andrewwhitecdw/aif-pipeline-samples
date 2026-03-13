# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Metadata routes.

Endpoints:
- POST /api/metadata/create - Create metadata template
- POST /api/metadata/apply - Apply metadata to USD
"""

import subprocess
from pathlib import Path

from flask import Blueprint, jsonify, request

metadata_bp = Blueprint('metadata', __name__)


@metadata_bp.route('/api/metadata/create', methods=['POST'])
def metadata_create():
    """Create metadata template using aif-pipeline metadata create."""
    try:
        data = request.json
        equipment_type = data.get('equipmentType')
        output_path = data.get('outputPath')

        if not equipment_type:
            return jsonify({
                'success': False,
                'error': 'Equipment type is required'
            })

        if not output_path:
            return jsonify({
                'success': False,
                'error': 'Output path is required'
            })

        # Ensure output directory exists
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        # Build command
        cmd = [
            'aif-pipeline',
            'metadata',
            'create',
            '--type', equipment_type,
            '--output', str(output_path)
        ]

        # Run command
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode == 0:
            return jsonify({
                'success': True,
                'message': f'Template created: {output_path}'
            })
        else:
            return jsonify({
                'success': False,
                'error': result.stderr or result.stdout or 'Unknown error'
            })

    except subprocess.TimeoutExpired:
        return jsonify({
            'success': False,
            'error': 'Command timed out'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@metadata_bp.route('/api/metadata/apply', methods=['POST'])
def metadata_apply():
    """Apply metadata to USD using aif-pipeline metadata apply."""
    try:
        data = request.json
        input_path = data.get('inputPath')
        output_path = data.get('outputPath')
        prim_name = data.get('primName')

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

        if not prim_name:
            return jsonify({
                'success': False,
                'error': 'Prim name is required'
            })

        # Verify input exists
        if not Path(input_path).exists():
            return jsonify({
                'success': False,
                'error': f'Input file not found: {input_path}'
            })

        # Ensure output directory exists
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        # Build command
        cmd = [
            'aif-pipeline',
            'metadata',
            'apply',
            str(input_path),
            '--output', str(output_path),
            '--prim', prim_name
        ]

        # Run command
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode == 0:
            return jsonify({
                'success': True,
                'message': f'Metadata applied: {output_path}'
            })
        else:
            return jsonify({
                'success': False,
                'error': result.stderr or result.stdout or 'Unknown error'
            })

    except subprocess.TimeoutExpired:
        return jsonify({
            'success': False,
            'error': 'Command timed out'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })
