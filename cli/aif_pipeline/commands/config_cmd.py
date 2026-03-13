# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Config Command - Configuration management
"""

import os
import sys
import yaml
import subprocess
from pathlib import Path
from rich.console import Console
from rich.table import Table
from ..config import Config

console = Console()

# Named configs go directly in the .aif-pipeline directory
NAMED_CONFIGS_DIR = Config.DEFAULT_CONFIG_DIR


def run_config_add(name: str = None, install_dir: str = None, project: bool = False):
    """Add a named configuration, or a project-local override with --project.
    
    Args:
        name: Name for the config (e.g., 'ngc_109'). Required unless project=True.
        install_dir: Kit installation directory to auto-detect paths
        project: If True, write to ./aif-pipeline.yaml instead of a named config
    """
    if project:
        config_path = Config.PROJECT_CONFIG_FILE
        display_label = f"project config ({config_path})"
        console.print(f"[cyan]Creating project configuration:[/cyan] {config_path}")
    else:
        NAMED_CONFIGS_DIR.mkdir(parents=True, exist_ok=True)
        config_filename = f"{name}_config.yaml"
        config_path = NAMED_CONFIGS_DIR / config_filename
        display_label = name
        console.print(f"[cyan]Creating named configuration:[/cyan] {name}")
        console.print(f"[cyan]Location:[/cyan] {config_path}\n")
    
    if config_path.exists():
        console.print(f"[yellow]Configuration '{display_label}' already exists[/yellow]")
        if not click_confirm("Overwrite?"):
            console.print("Aborted.")
            return
    
    console.print(f"[cyan]Auto-detecting Kit paths from:[/cyan] {install_dir}")
    
    # Import detection functions from utils
    utils_dir = Path(__file__).parent.parent.parent / "utils"
    sys.path.insert(0, str(utils_dir))
    
    try:
        from generate_config import (
            find_kit_exe,
            find_release_dir,
            find_app_name,
            find_cad_version,
            find_validator_version,
            find_so_validator_version,
            path_to_forward_slashes
        )
        
        install_path = Path(install_dir)
        
        # Detect build type
        is_fat_package = ((install_path / "kit").exists() and 
                          (install_path / "apps").exists() and 
                          (install_path / "extscache").exists())
        has_repo_script = ((install_path / "repo.bat").exists() or
                           (install_path / "repo.sh").exists())
        
        if is_fat_package:
            build_type = "Fat-packaged / NGC build"
        elif has_repo_script:
            build_type = "Kit App Template"
        else:
            build_type = "Custom install"
        console.print(f"[cyan]Build type:[/cyan] {build_type}")
        
        # Auto-detect paths
        kit_exe = find_kit_exe(install_path)
        release_dir = find_release_dir(install_path)
        app_name = find_app_name(install_path)
        cad_version = find_cad_version(install_path)
        validator_version = find_validator_version(install_path)
        so_validator_version = find_so_validator_version(install_path)
        
        # Create config with defaults
        config = Config(config_path)
        
        # Update config with detected values
        if kit_exe:
            config.set("kit.path", path_to_forward_slashes(kit_exe))
            console.print(f"[green]OK[/green] Kit executable: {kit_exe}")
        
        if release_dir:
            config.set("kit.release_dir", path_to_forward_slashes(release_dir))
            console.print(f"[green]OK[/green] Release directory: {release_dir}")
        
        if app_name:
            config.set("kit.app", app_name)
            console.print(f"[green]OK[/green] App name: {app_name}")
        
        if cad_version:
            config.set("kit.cad_version", cad_version)
            console.print(f"[green]OK[/green] CAD version: {cad_version}")
        
        if validator_version:
            config.set("validation.validator_version", validator_version)
            console.print(f"[green]OK[/green] Validator version: {validator_version}")
        
        if so_validator_version:
            config.set("validation.so_validator_version", so_validator_version)
            console.print(f"[green]OK[/green] SO validator version: {so_validator_version}")
        
        config.save()
        
        if project:
            console.print(f"\n[green]OK - Project configuration created[/green]")
            console.print(f"[dim]This config overrides user configs when working in this directory.[/dim]")
        else:
            # Auto-activate when this is the first (or only) named config.
            active_config = Config.DEFAULT_CONFIG_FILE
            other_named = [
                f for f in NAMED_CONFIGS_DIR.glob('*_config.yaml')
                if f != config_path
            ]
            if not other_named:
                import shutil
                shutil.copy2(config_path, active_config)
                console.print(f"\n[green]OK - Configuration '{name}' created and activated[/green]")
            else:
                console.print(f"\n[green]OK - Configuration '{name}' created[/green]")
                console.print(f"\nTo use this config:")
                console.print(f"  aif-pipeline config use {name}")
                console.print(f"  aif-pipeline --config {name} convert ...")
        
        if not kit_exe or not release_dir:
            console.print("\nWarnings:")
            if not kit_exe:
                console.print("  [yellow]WARNING[/yellow] Kit executable not found")
            if not release_dir:
                console.print("  [yellow]WARNING[/yellow] Release directory not found")
            console.print("  [dim]Verify you passed the Kit project root (the directory with")
            console.print("  repo.bat/repo.sh or the NGC extract directory), not _build/.[/dim]")
        
    except ImportError as e:
        console.print(f"[red]Error: Could not import auto-detection functions: {e}[/red]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Error detecting Kit paths: {e}[/red]")
        import traceback
        traceback.print_exc()
        sys.exit(1)


def get_kit_version(config: Config) -> str:
    """Get Kit version from VERSION file in release directory
    
    Args:
        config: Config object
        
    Returns:
        Kit version string or "Unknown" if not found
    """
    try:
        release_dir = config.get("kit.release_dir")
        if not release_dir:
            return "Unknown"
        
        version_file = Path(release_dir) / "VERSION"
        if version_file.exists():
            return version_file.read_text().strip()
        return "Unknown"
    except Exception:
        return "Unknown"


def run_config_list():
    """List all available configurations"""
    console.print("\n[bold cyan]Available Configurations:[/bold cyan]\n")
    
    # Check for active user config
    active_config = Config.DEFAULT_CONFIG_FILE
    has_active = active_config.exists()
    
    # Check for project config
    project_config = Config.PROJECT_CONFIG_FILE
    has_project = project_config.exists()
    
    # Get named configs
    named_configs = []
    if NAMED_CONFIGS_DIR.exists():
        named_configs = sorted(NAMED_CONFIGS_DIR.glob("*_config.yaml"))
    
    # Create table
    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("", width=3)  # Indicator
    table.add_column("Name", style="cyan")
    table.add_column("Location")
    table.add_column("Kit Version", style="dim")
    
    # Add active user config
    if has_active:
        try:
            config = Config(active_config)
            kit_version = get_kit_version(config)
            table.add_row("*", "config.yaml (active)", str(active_config), kit_version)
        except:
            table.add_row("*", "config.yaml (active)", str(active_config), "Error loading")
    
    # Add named configs
    for config_file in named_configs:
        try:
            config = Config(config_file)
            kit_version = get_kit_version(config)
            name = config_file.stem.replace("_config", "")
            table.add_row("", name, str(config_file), kit_version)
        except:
            name = config_file.stem.replace("_config", "")
            table.add_row("", name, str(config_file), "Error loading")
    
    if has_active or named_configs:
        console.print(table)
    else:
        console.print("[yellow]No configurations found[/yellow]")
        console.print("\nCreate one with:")
        console.print("  aif-pipeline config add <name> --from <install_dir>")
    
    # Show project config if exists
    if has_project:
        console.print(f"\n[bold yellow]Project Override:[/bold yellow] {project_config}")
        console.print("[dim]This will override the active user config when in this directory[/dim]")
    
    console.print("\n[dim]Priority: Project config > User config > Named configs (with --config flag)[/dim]")


def run_config_use(name: str):
    """Switch to a different configuration
    
    Args:
        name: Name of the config to activate (partial or full filename)
    """
    # Handle both partial name (ngc_109) and full filename (ngc_109_config.yaml)
    if name.endswith('_config.yaml'):
        # User provided full filename - strip to get the base name
        config_filename = name
        display_name = name.replace('_config.yaml', '')
    elif name.endswith('.yaml'):
        # User provided config.yaml or something similar
        config_filename = name
        display_name = name.replace('.yaml', '')
    else:
        # User provided partial name - add suffix
        config_filename = f"{name}_config.yaml"
        display_name = name
    
    source_path = NAMED_CONFIGS_DIR / config_filename
    
    if not source_path.exists():
        console.print(f"[red]Error:[/red] Configuration '{display_name}' not found")
        console.print(f"[dim]Looking for: {source_path}[/dim]")
        console.print(f"\nAvailable configurations:")
        run_config_list()
        sys.exit(1)
    
    # Backup current active config if it exists
    active_config = Config.DEFAULT_CONFIG_FILE
    if active_config.exists():
        backup_path = active_config.parent / f"config.yaml.backup"
        console.print(f"[cyan]Backing up current config to:[/cyan] {backup_path}")
        import shutil
        shutil.copy2(active_config, backup_path)
    
    # Copy named config to active config
    console.print(f"[cyan]Activating configuration:[/cyan] {display_name}")
    import shutil
    shutil.copy2(source_path, active_config)
    
    console.print(f"[green]OK - Configuration '{display_name}' is now active[/green]")
    console.print(f"\nVerify with:")
    console.print(f"  aif-pipeline config show")


def run_config_set(config: Config, key: str, value: str):
    """Set configuration value
    
    Args:
        config: Config object
        key: Dot-notation key (e.g., 'kit.path')
        value: Value to set
    """
    # Try to parse value as appropriate type
    parsed_value = parse_value(value)
    
    config.set(key, parsed_value)
    config.save()
    
    console.print(f"[green][OK][/green] Set {key} = {parsed_value}")


def run_config_show(config: Config):
    """Show current configuration with priority information
    
    Args:
        config: Config object
    """
    console.print(f"\n[bold cyan]Current Configuration:[/bold cyan]\n")
    
    # Show which config is being used
    config_source = "Unknown"
    if config.config_file == Config.PROJECT_CONFIG_FILE:
        config_source = f"Project config: {config.config_file}"
    elif config.config_file == Config.DEFAULT_CONFIG_FILE:
        config_source = f"User config: {config.config_file}"
    else:
        config_source = f"Custom config: {config.config_file}"
    
    console.print(f"[cyan]Source:[/cyan] {config_source}\n")
    
    # Show priority information
    project_exists = Config.PROJECT_CONFIG_FILE.exists()
    user_exists = Config.DEFAULT_CONFIG_FILE.exists()
    
    console.print("[bold]Priority Order:[/bold]")
    if project_exists:
        marker = "[green]OK[/green]" if config.config_file == Config.PROJECT_CONFIG_FILE else "[  ]"
        console.print(f"  {marker} 1. Project config: {Config.PROJECT_CONFIG_FILE}")
    else:
        console.print(f"  [  ] 1. Project config: {Config.PROJECT_CONFIG_FILE} [dim](not found)[/dim]")
    
    if user_exists:
        marker = "[green]OK[/green]" if config.config_file == Config.DEFAULT_CONFIG_FILE else "[  ]"
        console.print(f"  {marker} 2. User config: {Config.DEFAULT_CONFIG_FILE}")
    else:
        console.print(f"  [  ] 2. User config: {Config.DEFAULT_CONFIG_FILE} [dim](not found)[/dim]")
    
    console.print(f"  [  ] 3. CLI flag: --config <name or path>\n")
    
    # Pretty print config as YAML
    console.print("[bold]Configuration Values:[/bold]\n")
    yaml_str = yaml.dump(config.data, default_flow_style=False, sort_keys=False)
    console.print(yaml_str)


def run_config_edit(config: Config):
    """Open configuration file in editor
    
    Args:
        config: Config object
    """
    config_path = config.config_file
    
    if not config_path.exists():
        console.print("[yellow]Configuration file does not exist. Creating...[/yellow]")
        config.save()
    
    # Determine editor
    editor = os.environ.get('EDITOR', 'notepad' if sys.platform == 'win32' else 'nano')
    
    console.print(f"Opening {config_path} in {editor}...")
    
    try:
        subprocess.run([editor, str(config_path)])
    except Exception as e:
        console.print(f"[red]Error opening editor: {e}[/red]")
        console.print(f"Manual edit: {config_path}")


def parse_value(value: str):
    """Parse string value to appropriate type"""
    # Try boolean
    if value.lower() in ('true', 'yes', '1'):
        return True
    if value.lower() in ('false', 'no', '0'):
        return False
    
    # Try int
    try:
        return int(value)
    except ValueError:
        pass
    
    # Try float
    try:
        return float(value)
    except ValueError:
        pass
    
    # Return as string
    return value


def click_confirm(message: str) -> bool:
    """Simple confirmation prompt"""
    response = input(f"{message} (y/n): ").strip().lower()
    return response in ('y', 'yes')

