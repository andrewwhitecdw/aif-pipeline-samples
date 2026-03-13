# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
File system routes.

Endpoints:
- POST /api/files/browse - Browse files and folders
- POST /api/files/read - Read file contents
- POST /api/files/write - Write file contents
- POST /api/files/mkdir - Create a directory
"""

import sys
from pathlib import Path

from flask import Blueprint, jsonify, request

files_bp = Blueprint('files', __name__)


@files_bp.route('/api/files/browse', methods=['POST'])
def browse_files():
    """Browse files and folders on the server."""
    try:
        data = request.json or {}
        current_path = data.get('path') or str(Path.home())
        mode = data.get('mode', 'files')  # 'files', 'folders', or 'both'
        # Optional: list of allowed extensions (e.g. ['.usd', '.json']).
        # Pass '*' or None/empty to show all files.
        allowed_ext = data.get('extensions', None)

        # Special case: if path is "drives" on Windows, list available drives
        if current_path == 'drives' and sys.platform == 'win32':
            items = []
            import string
            for letter in string.ascii_uppercase:
                drive = f"{letter}:\\"
                if Path(drive).exists():
                    items.append({
                        'name': f"{letter}:",
                        'path': drive,
                        'type': 'directory',
                        'isParent': False,
                        'isDrive': True
                    })
            return jsonify({
                'success': True,
                'currentPath': 'drives',
                'items': items
            })

        current_path = Path(current_path)

        # Resolve and validate path
        try:
            current_path = current_path.resolve()
        except OSError:
            current_path = Path.home()

        if not current_path.exists() or not current_path.is_dir():
            current_path = Path.home()

        # List directory contents
        items = []

        # Add parent directory or drives option
        if current_path.parent != current_path:
            items.append({
                'name': '..',
                'path': str(current_path.parent),
                'type': 'directory',
                'isParent': True
            })
        elif sys.platform == 'win32':
            # At drive root on Windows - add option to see all drives
            items.append({
                'name': '💻 Change Drive...',
                'path': 'drives',
                'type': 'directory',
                'isParent': True,
                'isDriveSelector': True
            })

        # List directories
        try:
            for item in sorted(current_path.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
                try:
                    if item.is_dir():
                        items.append({
                            'name': item.name,
                            'path': str(item),
                            'type': 'directory',
                            'isParent': False
                        })
                    elif (mode == 'files' or mode == 'both') and item.is_file():
                        # Filter by extension unless caller allows all ('*')
                        default_extensions = ['.usd', '.usda', '.usdc', '.usdz', '.json', '.yaml', '.yml']
                        exts = default_extensions if not allowed_ext else (
                            None if allowed_ext == '*' else [e.lower() if e.startswith('.') else f'.{e.lower()}' for e in allowed_ext]
                        )
                        if exts is None or item.suffix.lower() in exts:
                            items.append({
                                'name': item.name,
                                'path': str(item),
                                'type': 'file',
                                'size': item.stat().st_size,
                                'isParent': False
                            })
                except PermissionError:
                    continue
        except PermissionError:
            pass

        return jsonify({
            'success': True,
            'currentPath': str(current_path),
            'items': items
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@files_bp.route('/api/files/mkdir', methods=['POST'])
def mkdir():
    """Create a directory. Request body: { "path": "<parent_dir>", "name": "<folder_name>" }."""
    try:
        data = request.json or {}
        parent = data.get('path')
        name = (data.get('name') or '').strip()
        if not parent:
            return jsonify({'success': False, 'error': 'path is required'})
        if not name:
            return jsonify({'success': False, 'error': 'name is required'})
        if '/' in name or '\\' in name or name in ('.', '..'):
            return jsonify({'success': False, 'error': 'Invalid folder name'})
        parent_path = Path(parent)
        if not parent_path.exists() or not parent_path.is_dir():
            return jsonify({'success': False, 'error': 'Parent path does not exist or is not a directory'})
        new_path = parent_path / name
        new_path.mkdir(parents=False, exist_ok=True)
        return jsonify({'success': True, 'path': str(new_path)})
    except PermissionError:
        return jsonify({'success': False, 'error': 'Permission denied'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@files_bp.route('/api/files/read', methods=['POST'])
def read_file():
    """Read contents of a file."""
    try:
        data = request.json
        file_path = data.get('path')

        if not file_path:
            return jsonify({
                'success': False,
                'error': 'File path is required'
            })

        file_path = Path(file_path)

        if not file_path.exists():
            return jsonify({
                'success': False,
                'error': f'File not found: {file_path}'
            })

        if not file_path.is_file():
            return jsonify({
                'success': False,
                'error': 'Path is not a file'
            })

        with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()

        return jsonify({
            'success': True,
            'content': content
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@files_bp.route('/api/files/write', methods=['POST'])
def write_file():
    """Write contents to a file."""
    try:
        data = request.json
        file_path = data.get('path')
        content = data.get('content')

        if not file_path:
            return jsonify({
                'success': False,
                'error': 'File path is required'
            })

        if content is None:
            return jsonify({
                'success': False,
                'error': 'Content is required'
            })

        file_path = Path(file_path)

        # Ensure parent directory exists
        file_path.parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)

        return jsonify({
            'success': True,
            'message': f'File saved: {file_path}'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })
