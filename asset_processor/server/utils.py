# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Shared utility functions for the server.
"""

import hashlib
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

import yaml
from ruamel.yaml import YAML

# Create a ruamel.yaml instance configured to preserve comments
_yaml_rt = YAML()
_yaml_rt.preserve_quotes = True
_yaml_rt.indent(mapping=2, sequence=2, offset=2)


def find_uv() -> str:
    """Locate the ``uv`` executable.

    ``shutil.which`` relies on the process PATH, which may not include
    user-local directories (``~/.local/bin``, ``~/.cargo/bin``) when the
    server is started from a non-login shell, systemd, or similar context.
    This helper checks common install locations as a fallback.
    """
    found = shutil.which('uv')
    if found:
        return found

    home = Path.home()
    candidates = [
        home / '.local' / 'bin' / 'uv',
        home / '.cargo' / 'bin' / 'uv',
    ]
    if sys.platform == 'win32':
        local_app = os.environ.get('LOCALAPPDATA', '')
        if local_app:
            candidates.append(Path(local_app) / 'uv' / 'uv.exe')

    for path in candidates:
        if path.is_file():
            return str(path)

    return 'uv'


def kill_process_tree(proc: subprocess.Popen, timeout: float = 5.0) -> None:
    """Terminate a subprocess and all its children.

    On Windows, uses 'taskkill /T /F' to kill the entire process tree.
    On POSIX, sends SIGTERM then SIGKILL after *timeout* seconds.
    """
    if proc.poll() is not None:
        return  # already finished

    pid = proc.pid
    if sys.platform == 'win32':
        # /T = kill child processes, /F = force
        try:
            subprocess.run(
                ['taskkill', '/T', '/F', '/PID', str(pid)],
                capture_output=True,
                timeout=timeout
            )
        except Exception:
            proc.kill()
    else:
        proc.terminate()
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()


def get_kit_version_from_config(config_data: dict) -> str:
    """Extract Kit version from config."""
    try:
        release_dir = config_data.get('kit', {}).get('release_dir')
        if release_dir:
            version_file = Path(release_dir) / 'VERSION'
            if version_file.exists():
                return version_file.read_text().strip()
    except Exception as e:
        print(f"Error getting kit version: {e}")
    return 'Unknown'


def get_kit_path_from_config(config_data: dict) -> str | None:
    """Extract Kit executable path from config."""
    try:
        return config_data.get('kit', {}).get('path')
    except:
        return None


def hash_config_file(file_path: str) -> str | None:
    """Compute SHA256 hash of config file contents."""
    try:
        with open(file_path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception as e:
        print(f"Error hashing {file_path}: {e}")
        return None


def _normalize_box_drawing(text: str) -> str:
    """Replace Unicode box-drawing characters with ASCII equivalents.

    Rich uses ``│``, ``─``, ``┼``, etc. when stdout supports Unicode (common
    on Linux).  The table parser below expects plain ASCII ``|``, ``-``, ``+``.
    """
    _map = str.maketrans({
        '\u2502': '|',  # │
        '\u2500': '-',  # ─
        '\u253c': '+',  # ┼
        '\u250c': '+',  # ┌
        '\u2510': '+',  # ┐
        '\u2514': '+',  # └
        '\u2518': '+',  # ┘
        '\u251c': '+',  # ├
        '\u2524': '+',  # ┤
        '\u252c': '+',  # ┬
        '\u2534': '+',  # ┴
        '\u2550': '-',  # ═  (double horizontal)
        '\u2551': '|',  # ║  (double vertical)
    })
    return text.translate(_map)


def parse_config_list_output(output: str) -> list[dict]:
    r"""Parse the output from aif-pipeline config list.

    Example output:
    +-----------------------------------------------------------------------------+
    |     | Name                 | Location              | Kit Version            |
    |-----+----------------------+-----------------------+------------------------|
    | *   | config.yaml (active) | C:\Users\...          | 109.0.3                |
    +-----------------------------------------------------------------------------+
    """
    configs = []
    active_config_hash = None  # Track the hash of the active config
    output = _normalize_box_drawing(output)
    lines = output.split('\n')

    # First pass: find config.yaml and compute its hash
    for line in lines:
        if '|' not in line or line.strip().startswith('+') or '-----+' in line:
            continue
        if 'Name' in line and 'Location' in line:
            continue

        parts = [p.strip() for p in line.split('|')]
        parts = [p for p in parts if p]

        if len(parts) >= 3:
            name = parts[1] if len(parts) >= 4 else parts[0]
            location = parts[2] if len(parts) >= 4 else parts[1]

            # If this is config.yaml, compute its hash
            if 'config.yaml' in name:
                config_yaml_path = location
                if '…' in location or location.endswith('...'):
                    config_yaml_path = str(Path.home() / '.aif-pipeline' / 'config.yaml')

                active_config_hash = hash_config_file(config_yaml_path)
                break

    # Second pass: parse named configs and mark the one with matching hash
    for line in lines:
        if '|' not in line or line.strip().startswith('+') or '-----+' in line:
            continue
        if 'Name' in line and 'Location' in line:
            continue

        parts = [p.strip() for p in line.split('|')]
        parts = [p for p in parts if p]

        if len(parts) >= 3:
            name = parts[1] if len(parts) >= 4 else parts[0]
            location = parts[2] if len(parts) >= 4 else parts[1]
            kit_version = parts[3] if len(parts) >= 4 else (parts[2] if len(parts) >= 3 else 'Unknown')

            # Skip config.yaml - we only show named configs
            if 'config.yaml' in name:
                continue

            # Extract config name
            display_name = name.replace(' (active)', '').strip()
            config_name = display_name

            # Handle truncated paths or names (contain … or ...)
            if '…' in location or location.endswith('...') or '…' in config_name:
                config_dir = Path.home() / '.aif-pipeline'
                
                # If name is truncated, try to find matching file
                if '…' in config_name:
                    # Get prefix before the ellipsis
                    prefix = config_name.split('…')[0]
                    # Look for matching files in config directory
                    matching_files = list(config_dir.glob(f'{prefix}*_config.yaml'))
                    if matching_files:
                        location = str(matching_files[0])
                        # Update config_name from actual filename
                        actual_name = matching_files[0].stem.replace('_config', '')
                        config_name = actual_name
                        display_name = actual_name
                    else:
                        # Skip this config if we can't find the file
                        print(f"Skipping truncated config '{config_name}' - could not find matching file")
                        continue
                else:
                    location = str(config_dir / f'{config_name}_config.yaml')

            # Verify the file exists before trying to read it
            if not Path(location).exists():
                print(f"Skipping config '{config_name}' - file not found: {location}")
                continue

            # Get kit path from config file
            kit_path = None
            try:
                with open(location, 'r', encoding='utf-8') as f:
                    config_data = yaml.safe_load(f)
                    kit_path = get_kit_path_from_config(config_data)
            except Exception as e:
                print(f"Warning: Could not read kit path from {location}: {e}")

            # Compute hash of this config and compare with active config hash.
            # Only the first match is marked active to avoid multiple active
            # cards when duplicate configs exist with identical content.
            config_hash = hash_config_file(location)
            is_active = bool(active_config_hash and config_hash and config_hash == active_config_hash)
            if is_active:
                active_config_hash = None

            configs.append({
                'name': config_name,
                'displayName': display_name,
                'path': location,
                'kitVersion': kit_version,
                'kitPath': kit_path or 'Unknown',
                'isActive': is_active
            })

    return configs


def get_config_path() -> Path:
    """Get the default config.yaml path."""
    return Path.home() / '.aif-pipeline' / 'config.yaml'


def read_config():
    """Read the config.yaml file, preserving comments for round-trip editing."""
    config_path = get_config_path()
    if not config_path.exists():
        return None
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return _yaml_rt.load(f)


def read_config_simple() -> dict | None:
    """Read the config.yaml file as a simple dict (for read-only access)."""
    config_path = get_config_path()
    if not config_path.exists():
        return None
    
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


def write_config(config) -> None:
    """Write the config.yaml file, preserving comments."""
    config_path = get_config_path()
    with open(config_path, 'w', encoding='utf-8') as f:
        _yaml_rt.dump(config, f)


def extract_comments_from_config(section: str = None) -> dict:
    """
    Extract inline comments from config.yaml for use as tooltips.
    
    Returns a dict mapping keys to their comment text.
    Example: {'concurrent': 'Number of concurrent conversion processes'}
    """
    config_path = get_config_path()
    if not config_path.exists():
        return {}
    
    comments = {}
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = _yaml_rt.load(f)
        
        if config is None:
            return {}
        
        def extract_from_section(data, prefix=''):
            """Recursively extract comments from a CommentedMap."""
            if not hasattr(data, 'ca'):
                return
            
            # Get comments from the CommentedMap's comment attribute
            ca = data.ca
            
            for key in data:
                full_key = f"{prefix}.{key}" if prefix else key
                
                # Check for end-of-line comment on this key
                if hasattr(ca, 'items') and key in ca.items:
                    item_comment = ca.items.get(key)
                    if item_comment and len(item_comment) > 2 and item_comment[2]:
                        # item_comment[2] is the end-of-line comment
                        comment_token = item_comment[2]
                        if comment_token:
                            comment_text = comment_token.value.strip()
                            # Remove leading '# ' from comment
                            if comment_text.startswith('#'):
                                comment_text = comment_text[1:].strip()
                            # Keep only the first logical line (block/section comments can be
                            # attached to the next key and produce wrong tooltips)
                            if comment_text:
                                first_line = comment_text.split('\n')[0].strip()
                                # If rest of file comment was concatenated (e.g. "hint # ====..."),
                                # take only the part before " # ="
                                if ' # =' in first_line or ' # ' in first_line:
                                    first_line = first_line.split(' # ', 1)[0].strip()
                                if first_line and '=====' not in first_line and 'Feature Validation' not in first_line:
                                    comments[full_key] = first_line
                
                # Recurse into nested dicts
                value = data[key]
                if hasattr(value, 'ca'):
                    extract_from_section(value, full_key)
        
        if section and section in config:
            extract_from_section(config[section], section)
        else:
            extract_from_section(config)
        
    except Exception as e:
        print(f"Error extracting comments: {e}")
    
    return comments


def find_active_named_config() -> Path | None:
    """Find the named config file that matches config.yaml (the active one).
    
    Returns the Path to the active named config, or None if not found.
    Call this BEFORE writing to config.yaml so the hashes still match.
    """
    config_dir = Path.home() / '.aif-pipeline'
    active_yaml = config_dir / 'config.yaml'
    if not active_yaml.exists():
        return None
    active_hash = hash_config_file(str(active_yaml))
    if not active_hash:
        return None
    for config_file in sorted(config_dir.glob('*_config.yaml')):
        if config_file.name == 'config.yaml':
            continue
        file_hash = hash_config_file(str(config_file))
        if file_hash and file_hash == active_hash:
            return config_file
    return None


def update_named_config(named_config_path: Path | None, section: str, settings: dict) -> None:
    """Update a section in the given named config, preserving comments.
    
    Args:
        named_config_path: Path returned by find_active_named_config().
                           If None, does nothing.
        section: Config section to update (e.g. 'conversion', 'optimization', 'validation').
        settings: Dict of key/value pairs to set in the section.
    """
    if named_config_path is None or not named_config_path.exists():
        return

    try:
        with open(named_config_path, 'r', encoding='utf-8') as f:
            named_config = _yaml_rt.load(f)

        if named_config is None:
            named_config = {}

        if section not in named_config:
            named_config[section] = {}

        for key, value in settings.items():
            named_config[section][key] = value

        with open(named_config_path, 'w', encoding='utf-8') as f:
            _yaml_rt.dump(named_config, f)

        print(f"Updated active named config: {named_config_path.name} [{section}]")
    except Exception as e:
        print(f"Warning: Could not update {named_config_path}: {e}")


def update_named_configs(section: str, settings: dict) -> None:
    """Legacy wrapper: find active named config and update it.
    
    NOTE: This only works if called BEFORE config.yaml has been modified
    (hashes must still match). Prefer find_active_named_config() +
    update_named_config() for explicit ordering.
    """
    active = find_active_named_config()
    update_named_config(active, section, settings)
