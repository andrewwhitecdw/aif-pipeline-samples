# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
r"""
Generate config.yaml files for AIF Pipeline from Kit installation directories.

Point <install_dir> at the **Kit project root** -- the directory containing
repo.bat / repo.sh (Kit App Template) or the top-level NGC extract directory.
Do NOT pass a subdirectory such as _build/ or _build/linux-x86_64/release/.
The script finds the Kit executable and release directory automatically.

Detected layouts:
  Kit App Template:  <install_dir>/_build/<platform>/release/kit/kit(.exe)
  NGC / fat package: <install_dir>/kit/kit(.exe)

Usage:
    python generate_config.py <install_dir> <config_name>

Examples:
    # Windows -- Kit App Template
    python generate_config.py "D:\build\kit-app-template" kat_109
    # Windows -- NGC manual install
    python generate_config.py "D:\build\ngc\USD_Composer_109.0.3" ngc_109

    # Linux -- Kit App Template
    python generate_config.py ~/kit-app-template kat_109
    # Linux -- NGC manual install
    python generate_config.py ~/build/ngc/USD_Composer_109.0.3 ngc_109

This will generate: <config_name>_config.yaml
"""

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Optional, Dict, Any

# Add parent directory to path to import from aif_pipeline
sys.path.insert(0, str(Path(__file__).parent.parent))
from aif_pipeline.config import Config


def _kit_exe_name() -> str:
    """Return the Kit executable name for the current platform."""
    return "kit.exe" if sys.platform == "win32" else "kit"


def _platform_build_dir() -> str:
    """Return the platform-specific build subdirectory name."""
    return "windows-x86_64" if sys.platform == "win32" else "linux-x86_64"


def find_kit_exe(install_dir: Path) -> Optional[Path]:
    """Find the Kit executable in the installation directory
    
    Handles two types of builds:
    1. Standard NGC build: _build/<platform>/release/kit/kit(.exe)
    2. Fat-packaged build: kit/kit(.exe) (install_dir is already the release dir)
    """
    exe_name = _kit_exe_name()

    # Check for fat-packaged build
    fat_kit_path = install_dir / "kit" / exe_name
    if fat_kit_path.exists():
        return fat_kit_path
    
    # Standard NGC build location (platform-specific)
    kit_path = install_dir / "_build" / _platform_build_dir() / "release" / "kit" / exe_name
    if kit_path.exists():
        return kit_path
    
    # Search recursively as fallback
    for kit_file in install_dir.rglob(exe_name):
        if "test" not in str(kit_file).lower() and "backup" not in str(kit_file).lower():
            return kit_file
    
    return None


def find_release_dir(install_dir: Path) -> Optional[Path]:
    """Find the release directory
    
    Handles two types of builds:
    1. Standard NGC build: _build/<platform>/release
    2. Fat-packaged build: install_dir itself is the release directory
    """
    # Check if install_dir is already a fat-packaged release directory
    # (has kit/, apps/, extscache/ subdirectories)
    if ((install_dir / "kit").exists() and 
        (install_dir / "apps").exists() and 
        (install_dir / "extscache").exists()):
        return install_dir
    
    # Standard NGC build location (platform-specific)
    release_dir = install_dir / "_build" / _platform_build_dir() / "release"
    if release_dir.exists():
        return release_dir
    
    # Look for any release directory matching this platform
    platform_dir = _platform_build_dir()
    for path in install_dir.rglob("release"):
        if path.is_dir() and platform_dir in str(path):
            return path
    
    return None


def find_app_name(install_dir: Path) -> Optional[str]:
    """Find the app .kit file name
    
    Handles multiple locations:
    1. Fat-packaged: apps/*.kit (in install_dir/apps/)
    2. NGC built: _build/<platform>/release/apps/*.kit
    3. NGC source: source/apps/*.kit
    
    Selection logic:
    - If only one .kit file exists, use it
    - If multiple exist, prioritize one with "composer" in the name
    """
    release_dir = find_release_dir(install_dir)
    
    # Check release apps directory (works for both fat-packaged and NGC)
    if release_dir:
        release_apps = release_dir / "apps"
        if release_apps.exists():
            # Exclude template files
            kit_files = [f for f in release_apps.glob("*.kit") if "template" not in f.name.lower()]
            
            if len(kit_files) == 1:
                # Only one app, use it
                return kit_files[0].name
            elif len(kit_files) > 1:
                # Multiple apps: find one with "composer" in the name
                composer_apps = [f for f in kit_files if "composer" in f.name.lower()]
                if composer_apps:
                    return composer_apps[0].name
                # Fallback: return first non-internal
                non_internal = [f for f in kit_files if "nv_internal" not in f.name]
                if non_internal:
                    return non_internal[0].name
                return kit_files[0].name
    
    # Check source apps directory (NGC only)
    source_apps = install_dir / "source" / "apps"
    if source_apps.exists():
        kit_files = [f for f in source_apps.glob("*.kit") if "template" not in f.name.lower()]
        
        if len(kit_files) == 1:
            return kit_files[0].name
        elif len(kit_files) > 1:
            # Look for composer
            composer_apps = [f for f in kit_files if "composer" in f.name.lower()]
            if composer_apps:
                return composer_apps[0].name
            return kit_files[0].name
    
    # Search recursively for .kit files (excluding tests)
    for kit_file in install_dir.rglob("*.kit"):
        if "apps" in str(kit_file) and "test" not in str(kit_file).lower() and "composer" in kit_file.name.lower():
            return kit_file.name
    
    return "my_company.my_usd_composer.kit"  # Default


def extract_version_from_extension(ext_name: str, pattern: str) -> Optional[str]:
    """Extract version from extension name using regex pattern
    
    Args:
        ext_name: Extension directory name (e.g., "omni.services.convert.cad-507.2.2+109.0.0.wx64.r.cp312.u81f")
        pattern: Regex pattern to extract version
    
    Returns:
        Extracted version string or None
    """
    match = re.search(pattern, ext_name)
    if match:
        return match.group(1)
    return None


def find_extension_version(extscache_dir: Path, extension_prefix: str, pattern: str) -> Optional[str]:
    """Find version of an extension in extscache directory
    
    Args:
        extscache_dir: Path to extscache directory
        extension_prefix: Extension name prefix (e.g., "omni.services.convert.cad")
        pattern: Regex pattern to extract version (should have one capture group)
    
    Returns:
        Version string or None
    """
    if not extscache_dir.exists():
        return None
    
    for ext_dir in extscache_dir.iterdir():
        if ext_dir.is_dir() and ext_dir.name.startswith(extension_prefix):
            version = extract_version_from_extension(ext_dir.name, pattern)
            if version:
                return version
    
    return None


def find_cad_version(install_dir: Path) -> Optional[str]:
    """Find CAD converter version
    
    Expected format: omni.services.convert.cad-507.2.2+109.0.0.wx64.r.cp312.u81f
    Extract: 507.2.2+109.0.0.wx64.r.cp312.u81f (everything after the dash)
    """
    release_dir = find_release_dir(install_dir)
    if not release_dir:
        return None
    
    extscache_dir = release_dir / "extscache"
    
    # Pattern: omni.services.convert.cad-{VERSION}
    pattern = r"^omni\.services\.convert\.cad-(.+)$"
    version = find_extension_version(extscache_dir, "omni.services.convert.cad-", pattern)
    
    return version


def find_validator_version(install_dir: Path) -> Optional[str]:
    """Find asset validator core version
    
    Expected format: omni.asset_validator.core-1.9.2
    Extract: 1.9.2 (version after the dash)
    """
    release_dir = find_release_dir(install_dir)
    if not release_dir:
        return None
    
    extscache_dir = release_dir / "extscache"
    
    # Pattern: omni.asset_validator.core-{VERSION}
    pattern = r"^omni\.asset_validator\.core-(.+?)(?:\+|$)"
    version = find_extension_version(extscache_dir, "omni.asset_validator.core-", pattern)
    
    return version


def find_so_validator_version(install_dir: Path) -> Optional[str]:
    """Find scene optimizer validator version
    
    Expected format: omni.scene.optimizer.validators-109.0.3+109.0.0
    Extract: 109.0.3 (version between dash and plus)
    """
    release_dir = find_release_dir(install_dir)
    if not release_dir:
        return None
    
    extscache_dir = release_dir / "extscache"
    
    # Pattern: omni.scene.optimizer.validators-{VERSION}+...
    pattern = r"^omni\.scene\.optimizer\.validators-(.+?)\+"
    version = find_extension_version(extscache_dir, "omni.scene.optimizer.validators-", pattern)
    
    return version


def path_to_forward_slashes(path: Path) -> str:
    """Convert Path to string with forward slashes"""
    return str(path).replace("\\", "/")


def generate_config(install_dir: Path, config_name: str, output_dir: Path = None) -> Dict[str, Any]:
    """Generate configuration dictionary from installation directory
    
    Args:
        install_dir: Path to Kit installation directory (or fat-packaged release directory)
        config_name: Name for the config (used in filename)
        output_dir: Directory to save config file (default: current directory)
    
    Returns:
        Configuration dictionary
    """
    print(f"Scanning installation directory: {install_dir}")
    
    # Detect build type
    is_fat_package = ((install_dir / "kit").exists() and 
                      (install_dir / "apps").exists() and 
                      (install_dir / "extscache").exists())
    
    build_type = "Fat-packaged build" if is_fat_package else "Standard NGC build"
    print(f"Build type: {build_type}")
    print("=" * 70)
    
    # Find components
    kit_exe = find_kit_exe(install_dir)
    release_dir = find_release_dir(install_dir)
    app_name = find_app_name(install_dir)
    cad_version = find_cad_version(install_dir)
    validator_version = find_validator_version(install_dir)
    so_validator_version = find_so_validator_version(install_dir)
    
    # Print findings
    print(f"Kit executable:           {kit_exe if kit_exe else 'NOT FOUND'}")
    print(f"Release directory:        {release_dir if release_dir else 'NOT FOUND'}")
    print(f"App name:                 {app_name}")
    print(f"CAD version:              {cad_version if cad_version else 'NOT FOUND'}")
    print(f"Validator version:        {validator_version if validator_version else 'NOT FOUND'}")
    print(f"SO validator version:     {so_validator_version if so_validator_version else 'NOT FOUND'}")
    print("=" * 70)
    
    # Build config dictionary with auto-detected values
    config_data = {
        "kit": {
            "path": path_to_forward_slashes(kit_exe) if kit_exe else None,
            "release_dir": path_to_forward_slashes(release_dir) if release_dir else None,
            "app": app_name,
            "cad_version": cad_version,
        },
        "validation": {
            "validator_version": validator_version,
            "so_validator_version": so_validator_version,
        },
    }
    
    return config_data


def save_config(config_data: Dict[str, Any], output_path: Path):
    """Save configuration using the Config class
    
    Args:
        config_data: Configuration dictionary with detected values
        output_path: Path to output YAML file
    """
    # Create a Config instance (loads defaults)
    config = Config()
    
    # Update with detected values
    for section, values in config_data.items():
        if section in config.data:
            if isinstance(config.data[section], dict) and isinstance(values, dict):
                config.data[section].update(values)
            else:
                config.data[section] = values
    
    # Set the output path and save
    config.config_file = output_path
    config.save()
    
    print(f"\n[SUCCESS] Config file generated: {output_path.name}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate AIF Pipeline config.yaml from Kit installation directory",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=r"""
Examples:
  # Windows -- Kit App Template (contains repo.bat)
  python generate_config.py "D:\build\kit-app-template" kat_109
  # Windows -- NGC manual install
  python generate_config.py "D:\build\ngc\USD_Composer_109.0.3" ngc_109

  # Linux -- Kit App Template (contains repo.sh)
  python generate_config.py ~/kit-app-template kat_109
  # Linux -- NGC manual install
  python generate_config.py ~/build/ngc/USD_Composer_109.0.3 ngc_109

  # Custom output directory
  python generate_config.py /path/to/kit-install kit_110 -o ./configs

Output:
  Creates <config_name>_config.yaml in ~/.aif-pipeline/ by default
  (or specified output directory with -o option)
        """
    )
    
    parser.add_argument(
        "install_dir",
        type=str,
        help="Kit project root -- the directory containing repo.bat/repo.sh (Kit App Template) or the NGC extract directory. Do NOT pass _build/ or a subdirectory."
    )
    
    parser.add_argument(
        "config_name",
        type=str,
        help="Name for the config (e.g., ngc_109.0.3)"
    )
    
    parser.add_argument(
        "-o", "--output-dir",
        type=str,
        default=None,
        help="Output directory for config file (default: ~/.aif-pipeline/)"
    )
    
    args = parser.parse_args()
    
    # Convert to Path objects
    install_dir = Path(args.install_dir)
    
    # Default output to user's .aif-pipeline directory
    if args.output_dir is None:
        output_dir = Path.home() / ".aif-pipeline"
        output_dir.mkdir(parents=True, exist_ok=True)
        print(f"Using default output directory: {output_dir}\n")
    else:
        output_dir = Path(args.output_dir)
    
    # Validate install directory
    if not install_dir.exists():
        print(f"ERROR: Installation directory does not exist: {install_dir}", file=sys.stderr)
        sys.exit(1)
    
    if not install_dir.is_dir():
        print(f"ERROR: Installation path is not a directory: {install_dir}", file=sys.stderr)
        sys.exit(1)
    
    # Generate config
    try:
        config_data = generate_config(install_dir, args.config_name, output_dir)
        
        # Write config file
        config_filename = f"{args.config_name}_config.yaml"
        output_path = output_dir / config_filename
        save_config(config_data, output_path)
        
        # Warn about missing components
        warnings = []
        if config_data["kit"]["path"] is None:
            warnings.append(f"[WARNING] Kit executable ({_kit_exe_name()}) not found")
        if config_data["kit"]["release_dir"] is None:
            warnings.append("[WARNING] Release directory not found")
        if config_data["kit"]["cad_version"] is None:
            warnings.append("[WARNING] CAD converter version not found")
        if config_data["validation"]["validator_version"] is None:
            warnings.append("[WARNING] Asset validator version not found")
        if config_data["validation"]["so_validator_version"] is None:
            warnings.append("[WARNING] Scene Optimizer validator version not found")
        
        if warnings:
            print("\nWarnings:")
            for warning in warnings:
                print(f"  {warning}")
            print("\nVerify you passed the Kit project root (the directory with repo.bat/repo.sh or the NGC extract directory), not a _build/ subdirectory.")
            print("If the project has not been built yet, run 'repo.bat build' (Windows) or './repo.sh build' (Linux) first.")
        
    except Exception as e:
        print(f"\nERROR: Failed to generate config: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
