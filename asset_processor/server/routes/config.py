# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Configuration management routes.

Endpoints:
- POST /api/configs/add - Add named config from Kit install path (config add <name> --from <path>)
- POST /api/configs/delete - Delete a named config
- GET  /api/configs/list - List all configurations
- GET  /api/config/find - Find default config
- POST /api/config/validate - Validate a config file
- POST /api/kit/validate - Validate a Kit executable path
- POST /api/config/switch - Switch to a different config
- GET  /api/config/get-optimization - Get optimization settings
- POST /api/config/save-optimization - Save optimization settings
- GET  /api/config/get-conversion - Get conversion settings
- POST /api/config/save-conversion - Save conversion settings
- GET  /api/config/get-validation - Get validation settings
- POST /api/config/save-validation - Save validation settings
- GET  /api/debug/test-aif-pipeline - Test if aif-pipeline is accessible
"""

import subprocess
import sys
from pathlib import Path

import yaml
from flask import Blueprint, jsonify, request

from ..utils import (
    extract_comments_from_config,
    find_active_named_config,
    get_config_path,
    get_kit_path_from_config,
    hash_config_file,
    parse_config_list_output,
    read_config,
    update_named_config,
    update_named_configs,
    write_config,
)

config_bp = Blueprint('config', __name__)


@config_bp.route('/api/debug/test-aif-pipeline', methods=['GET'])
def test_aif_pipeline():
    """Test if aif-pipeline is accessible."""
    try:
        result = subprocess.run(
            ['aif-pipeline', 'config', 'list'],
            capture_output=True,
            text=True,
            timeout=10
        )
        return jsonify({
            'returncode': result.returncode,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'success': result.returncode == 0
        })
    except Exception as e:
        return jsonify({
            'error': str(e),
            'type': type(e).__name__
        })


@config_bp.route('/api/configs/add', methods=['POST'])
def add_config():
    """Add a named config from a Kit install path: aif-pipeline config add <name> --from <path>."""
    try:
        data = request.json or {}
        name = (data.get('name') or '').strip()
        from_path = (data.get('fromPath') or data.get('from_path') or '').strip()

        if not name:
            return jsonify({
                'success': False,
                'error': 'Config name is required'
            })
        if not from_path:
            return jsonify({
                'success': False,
                'error': 'Kit install location is required'
            })

        # Sanitize name for CLI (no path separators)
        if '/' in name or '\\' in name:
            return jsonify({
                'success': False,
                'error': 'Config name cannot contain path separators'
            })

        install_path = Path(from_path).expanduser()
        if not install_path.exists():
            return jsonify({
                'success': False,
                'error': f'Path does not exist: {from_path}'
            })
        if not install_path.is_dir():
            return jsonify({
                'success': False,
                'error': 'Kit install location must be a directory. Point to the Kit project root (the folder containing repo.bat/repo.sh or the NGC extract directory), not a file.'
            })

        config_dir = Path.home() / '.aif-pipeline'

        # Check for duplicate name
        existing_file = config_dir / f'{name}_config.yaml'
        if existing_file.exists():
            return jsonify({
                'success': False,
                'error': f'A configuration named "{name}" already exists. Choose a different name or delete the existing one first.'
            })

        # Check for duplicate Kit install path among ALL existing configs
        # (config.yaml and *_config.yaml). Uses two strategies:
        #   1. is_relative_to: existing Kit exe is under the new install root
        #   2. Direct Kit exe path comparison (case-insensitive on Windows)
        #   3. release_dir ancestor comparison
        if config_dir.exists():
            _ci = sys.platform == 'win32'
            resolved_install = install_path.resolve()

            cfg_files = list(config_dir.glob('*_config.yaml'))
            default_cfg = config_dir / 'config.yaml'
            if default_cfg.exists() and default_cfg not in cfg_files:
                cfg_files.append(default_cfg)

            for cfg_file in cfg_files:
                try:
                    with open(cfg_file, 'r', encoding='utf-8') as f:
                        cfg_data = yaml.safe_load(f)
                    existing_kit_path = get_kit_path_from_config(cfg_data)
                    if not existing_kit_path:
                        continue

                    if cfg_file.name == 'config.yaml':
                        existing_name = 'config (default)'
                    else:
                        existing_name = cfg_file.stem.replace('_config', '')
                    dup_msg = f'This Kit installation is already registered as "{existing_name}". Adding it again would create duplicate configurations.'

                    # Primary check: compare the raw kit.path string against
                    # the install root the user typed, normalising only slashes
                    # and case. This avoids resolve() which can follow junctions
                    # or subst drives and break the relationship.
                    norm_existing = existing_kit_path.replace('/', '\\').lower() if _ci else existing_kit_path
                    norm_install = str(install_path).replace('/', '\\').lower() if _ci else str(install_path)
                    if norm_existing.startswith(norm_install + ('\\' if _ci else '/')):
                        return jsonify({'success': False, 'error': dup_msg})

                    # Fallback: resolve() + is_relative_to for cases where the
                    # user types an equivalent but textually different path.
                    try:
                        if Path(existing_kit_path).resolve().is_relative_to(resolved_install):
                            return jsonify({'success': False, 'error': dup_msg})
                    except (ValueError, OSError):
                        pass
                except Exception:
                    pass

        result = subprocess.run(
            ['aif-pipeline', 'config', 'add', name, '--from', str(install_path.resolve())],
            capture_output=True,
            text=True,
            timeout=60
        )

        if result.returncode != 0:
            err = (result.stderr or result.stdout or 'Unknown error').strip()
            return jsonify({
                'success': False,
                'error': err or f'config add failed (exit code {result.returncode})'
            })

        # Auto-activate if this is the very first config
        activated = False
        try:
            list_result = subprocess.run(
                ['aif-pipeline', 'config', 'list'],
                capture_output=True, text=True, timeout=10
            )
            configs = parse_config_list_output(list_result.stdout)
            if len(configs) == 1:
                subprocess.run(
                    ['aif-pipeline', 'config', 'use', name],
                    capture_output=True, text=True, timeout=10
                )
                activated = True
        except Exception:
            pass

        msg = f'Added config "{name}"'
        if activated:
            msg += ' (set as active)'

        return jsonify({
            'success': True,
            'message': msg,
            'name': name,
            'activated': activated
        })

    except subprocess.TimeoutExpired:
        return jsonify({
            'success': False,
            'error': 'Command timed out'
        })
    except FileNotFoundError:
        return jsonify({
            'success': False,
            'error': 'aif-pipeline command not found. Is the CLI installed and venv activated?'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/configs/delete', methods=['POST'])
def delete_config():
    """Delete a named configuration file and handle active-config fallback.

    Three cases:
    1. Only one named config exists → delete config.yaml first, then the
       named file.  UI shows "no configs — add one."
    2. Many configs, deleted one is NOT active → just remove the named file.
    3. Many configs, deleted one IS active → pick another to activate (copies
       its content into config.yaml via ``config use``), then remove the file.
    """
    try:
        data = request.json or {}
        name = (data.get('name') or '').strip()

        if not name:
            return jsonify({'success': False, 'error': 'Config name is required'})

        config_dir = Path.home() / '.aif-pipeline'
        active_yaml = config_dir / 'config.yaml'
        config_file = config_dir / f'{name}_config.yaml'

        if not config_file.exists():
            return jsonify({
                'success': False,
                'error': f'Configuration "{name}" not found'
            })

        was_active = False
        active_hash = hash_config_file(str(active_yaml))
        deleted_hash = hash_config_file(str(config_file))
        if active_hash and deleted_hash and active_hash == deleted_hash:
            was_active = True

        named_before = sorted(config_dir.glob('*_config.yaml'))
        is_last = len(named_before) == 1 and named_before[0] == config_file

        # Case 1: last config — wipe config.yaml first, then the named file.
        if is_last:
            if active_yaml.exists():
                active_yaml.unlink()
            config_file.unlink()
            return jsonify({
                'success': True,
                'message': f'Deleted configuration "{name}". All configurations removed.',
                'wasActive': was_active,
                'activatedName': None
            })

        # Case 2 & 3: multiple configs exist.
        activated_name = None

        if was_active:
            # Pick the first remaining config that isn't the one being deleted.
            new_active = None
            for cfg in named_before:
                if cfg != config_file:
                    new_active = cfg.stem.replace('_config', '')
                    break
            if new_active:
                subprocess.run(
                    ['aif-pipeline', 'config', 'use', new_active],
                    capture_output=True, text=True, timeout=10
                )
                activated_name = new_active

        config_file.unlink()

        msg = f'Deleted configuration "{name}"'
        if activated_name:
            msg += f'. "{activated_name}" is now active.'

        return jsonify({
            'success': True,
            'message': msg,
            'wasActive': was_active,
            'activatedName': activated_name
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})


@config_bp.route('/api/configs/list', methods=['GET'])
def list_configs():
    """List all aif-pipeline configurations using CLI command."""
    try:
        # Run aif-pipeline config list command
        result = subprocess.run(
            ['aif-pipeline', 'config', 'list'],
            capture_output=True,
            text=True,
            timeout=10
        )

        if result.returncode != 0:
            return jsonify({
                'success': False,
                'error': f'aif-pipeline config list failed: {result.stderr}',
                'configs': []
            })

        configs = parse_config_list_output(result.stdout)

        if not configs:
            return jsonify({
                'success': False,
                'error': 'No configurations found',
                'configs': [],
                'hint': 'Click the +Add button above to add a Kit configuration. Point it to the Kit project root — the folder containing repo.bat / repo.sh (Kit App Template) or the top-level NGC extract directory. Do not point to _build/ or a subdirectory.'
            })

        return jsonify({
            'success': True,
            'configs': configs
        })

    except subprocess.TimeoutExpired:
        return jsonify({
            'success': False,
            'error': 'Command timeout',
            'configs': []
        })
    except FileNotFoundError:
        return jsonify({
            'success': False,
            'error': 'aif-pipeline command not found. Is the venv activated?',
            'configs': []
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'configs': []
        })


@config_bp.route('/api/config/find', methods=['GET'])
def find_config():
    """Find aif-pipeline config file."""
    try:
        default_config = get_config_path()

        if default_config.exists():
            config = read_config()
            kit_path = get_kit_path_from_config(config) if config else None

            return jsonify({
                'success': True,
                'configPath': str(default_config),
                'kitPath': kit_path,
                'config': config
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Config file not found',
                'defaultPath': str(default_config)
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/config/validate', methods=['POST'])
def validate_config():
    """Validate a config file path."""
    try:
        data = request.json
        config_path = Path(data.get('configPath', ''))

        if not config_path.exists():
            return jsonify({
                'success': False,
                'error': f'File not found: {config_path}'
            })

        # Read and parse config
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)

        kit_path = None
        if 'kit_exe' in config:
            kit_path = config['kit_exe']
        elif 'kit' in config and 'executable' in config['kit']:
            kit_path = config['kit']['executable']

        if not kit_path:
            return jsonify({
                'success': False,
                'error': 'No kit_exe found in config'
            })

        # Check if Kit executable exists
        kit_exe = Path(kit_path)
        if not kit_exe.exists():
            return jsonify({
                'success': False,
                'error': f'Kit executable not found: {kit_path}'
            })

        return jsonify({
            'success': True,
            'kitPath': str(kit_exe),
            'config': config
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/kit/validate', methods=['POST'])
def validate_kit_path():
    """Validate a Kit executable path."""
    try:
        data = request.json
        kit_path = Path(data.get('kitPath', ''))

        if not kit_path.exists():
            return jsonify({
                'success': False,
                'error': f'Kit executable not found: {kit_path}'
            })

        if not kit_path.is_file():
            return jsonify({
                'success': False,
                'error': f'Not a file: {kit_path}'
            })

        return jsonify({
            'success': True,
            'kitPath': str(kit_path)
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/config/switch', methods=['POST'])
def switch_config():
    """Switch to a different named config (config only, no library update)."""
    try:
        data = request.json
        config_name = data.get('configName')

        if not config_name or config_name == 'Active':
            return jsonify({
                'success': False,
                'error': 'Config name required'
            })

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

        return jsonify({
            'success': True,
            'message': f'Switched to {config_name}'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


# ============================================================================
# Settings endpoints
# ============================================================================

@config_bp.route('/api/config/get-optimization', methods=['GET'])
def get_optimization_settings():
    """Get optimization settings from config.yaml with comments as tooltips."""
    try:
        config = read_config()
        if not config:
            return jsonify({
                'success': False,
                'error': 'config.yaml not found'
            })

        optimization_settings = dict(config.get('optimization', {}))
        
        # Extract comments for tooltips
        comments = extract_comments_from_config('optimization')

        return jsonify({
            'success': True,
            'settings': optimization_settings,
            'tooltips': comments
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/config/save-optimization', methods=['POST'])
def save_optimization_settings():
    """Save optimization settings to both config.yaml and named config, preserving comments."""
    try:
        data = request.json
        new_settings = data.get('settings', {})

        config = read_config()
        if config is None:
            return jsonify({
                'success': False,
                'error': 'config.yaml not found'
            })

        # Find active named config BEFORE writing config.yaml (hashes must match)
        active_named = find_active_named_config()

        # Update optimization section
        if 'optimization' not in config:
            config['optimization'] = {}

        # Update each setting individually to preserve comments
        for key, value in new_settings.items():
            config['optimization'][key] = value

        # Write back to config.yaml
        write_config(config)

        # Update the active named config
        update_named_config(active_named, 'optimization', new_settings)

        return jsonify({
            'success': True,
            'message': 'Settings saved successfully'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/config/get-conversion', methods=['GET'])
def get_conversion_settings():
    """Get conversion settings from config.yaml with comments as tooltips."""
    try:
        config = read_config()
        if not config:
            return jsonify({
                'success': False,
                'error': 'config.yaml not found'
            })

        conversion_settings = dict(config.get('conversion', {}))
        
        # Extract comments for tooltips
        comments = extract_comments_from_config('conversion')

        return jsonify({
            'success': True,
            'settings': conversion_settings,
            'tooltips': comments
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/config/save-conversion', methods=['POST'])
def save_conversion_settings():
    """Save conversion settings to both config.yaml and named config, preserving comments."""
    try:
        data = request.json
        new_settings = data.get('settings', {})

        config = read_config()
        if config is None:
            return jsonify({
                'success': False,
                'error': 'config.yaml not found'
            })

        # Find active named config BEFORE writing config.yaml (hashes must match)
        active_named = find_active_named_config()

        # Update conversion section
        if 'conversion' not in config:
            config['conversion'] = {}

        # Update each setting individually to preserve comments
        for key, value in new_settings.items():
            config['conversion'][key] = value

        # Write back to config.yaml
        write_config(config)

        # Update the active named config
        update_named_config(active_named, 'conversion', new_settings)

        return jsonify({
            'success': True,
            'message': 'Settings saved successfully'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/config/get-validation', methods=['GET'])
def get_validation_settings():
    """Get validation settings from config.yaml with comments as tooltips."""
    try:
        config = read_config()
        if not config:
            return jsonify({
                'success': False,
                'error': 'config.yaml not found'
            })

        validation_settings = dict(config.get('validation', {}))
        
        # Convert nested CommentedMap to dict for JSON serialization
        if 'feature' in validation_settings and validation_settings['feature']:
            validation_settings['feature'] = dict(validation_settings['feature'])
        
        # Extract comments for tooltips
        comments = extract_comments_from_config('validation')

        return jsonify({
            'success': True,
            'settings': validation_settings,
            'tooltips': comments
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })


@config_bp.route('/api/config/save-validation', methods=['POST'])
def save_validation_settings():
    """Save validation settings to both config.yaml and named config, preserving comments."""
    try:
        data = request.json
        new_settings = data.get('settings', {})

        config = read_config()
        if config is None:
            return jsonify({
                'success': False,
                'error': 'config.yaml not found'
            })

        # Find active named config BEFORE writing config.yaml (hashes must match)
        active_named = find_active_named_config()

        # Update validation section
        if 'validation' not in config:
            config['validation'] = {}

        validation = config['validation']
        
        # Update each setting individually to preserve comments
        for key, value in new_settings.items():
            if key == 'feature':
                # Handle nested feature settings
                if value:
                    if 'feature' not in validation:
                        validation['feature'] = {}
                    for fkey, fvalue in value.items():
                        validation['feature'][fkey] = fvalue
                # If mode is 'standard', we keep feature commented out (don't delete)
            else:
                validation[key] = value

        # Write back to config.yaml
        write_config(config)

        # Update the active named config
        update_named_config(active_named, 'validation', new_settings)

        return jsonify({
            'success': True,
            'message': 'Settings saved successfully'
        })

    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })
