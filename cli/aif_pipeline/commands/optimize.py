# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Optimize Command - Wraps scripts/optimize.py
"""

import subprocess
import sys
import shutil
from pathlib import Path
from rich.console import Console

console = Console()


def get_script_path() -> Path:
    """Get path to optimize.py"""
    cli_dir = Path(__file__).parent.parent.parent
    script_path = cli_dir.parent / "scripts" / "optimize.py"
    
    if not script_path.exists():
        console.print(f"[red]Error: Could not find optimize.py at {script_path}[/red]")
        sys.exit(1)
    
    return script_path


def copy_usd_files(input_dir: str, output_dir: str):
    """Copy USD files from input to output directory
    
    Args:
        input_dir: Source directory
        output_dir: Destination directory
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    
    console.print(f"\n[cyan]Copying USD files...[/cyan]")
    console.print(f"From: {input_dir}")
    console.print(f"To:   {output_dir}")
    
    # Create output directory
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Find and copy all USD files
    usd_extensions = ['*.usd', '*.usda', '*.usdc']
    copied_count = 0
    
    for ext in usd_extensions:
        for usd_file in input_path.rglob(ext):
            # Get relative path
            rel_path = usd_file.relative_to(input_path)
            dest_file = output_path / rel_path
            
            # Create destination directory
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Copy file
            shutil.copy2(usd_file, dest_file)
            copied_count += 1
    
    console.print(f"[green][OK][/green] Copied {copied_count} USD files")


def run_optimize(input_dir, output_dir, preset_file, concurrent, kit_path, kit_app, config):
    """Run Scene Optimizer on USD files
    
    Args:
        input_dir: Input directory with USD files
        output_dir: Output directory (if None, modifies in place)
        preset_file: Scene Optimizer preset JSON
        concurrent: Number of concurrent processes (overrides config if provided)
        kit_path: Path to Kit executable (optional, uses script default if not provided)
        kit_app: Kit application file (unused with new script)
        config: Config object
    """
    # kit_path is now optional - script has a default
    
    console.print("\n[bold cyan]Scene Optimization[/bold cyan]")
    
    # Normalize paths for comparison
    input_path = Path(input_dir)
    input_path_resolved = input_path.resolve()
    
    # Handle output path - if no USD extension, treat as directory
    if output_dir:
        output_path = Path(output_dir)
        usd_extensions = ['.usd', '.usda', '.usdc', '.usdz']
        
        # If output has no USD extension, treat as directory and preserve input filename
        if output_path.suffix not in usd_extensions:
            # It's a directory - ensure it exists and append input filename if input is a file
            if input_path.is_file():
                output_path = output_path / input_path.name
                console.print(f"[dim]Output path has no USD extension, treating as directory[/dim]")
                console.print(f"[dim]Output file will be: {output_path}[/dim]\n")
        
        output_path_resolved = output_path.resolve()
    else:
        output_path_resolved = None
    
    # Determine mode
    if output_dir and output_path_resolved != input_path_resolved:
        console.print(f"\n[green]Mode: Non-destructive[/green] (originals preserved)")
        console.print(f"Input:  {input_dir}")
        console.print(f"Output: {output_path}")
    else:
        console.print(f"\n[yellow]Mode: In-place[/yellow] (files will be modified)")
        console.print(f"Target: {input_dir}")
        if output_dir:
            console.print(f"[dim](input and output paths are the same)[/dim]")
    
    console.print(f"Preset: {preset_file}")
    console.print(f"Kit:    {kit_path}")
    
    # Build command - new optimize.py runs standalone
    script = get_script_path()
    
    # Get config values (CLI flag overrides config)
    concurrent = concurrent or config.get('optimization', {}).get('concurrent', 4)
    timeout = config.get('optimization', {}).get('timeout', 3600)
    skip_existing = config.get('optimization', {}).get('skip_existing', False)
    dynamic_preset = config.get('optimization', {}).get('dynamic_preset', False)
    
    cmd = [
        sys.executable,
        str(script),
        str(input_dir)
    ]
    
    # Add output_dir if different from input_dir
    if output_dir and output_path_resolved != input_path_resolved:
        cmd.append(str(output_path))
    
    cmd.extend([
        "--preset", str(preset_file),
        "--num_concurrent", str(concurrent),
        "--timeout", str(timeout)
    ])
    
    # Add kit_path if provided
    if kit_path:
        cmd.extend(["--kit_path", str(kit_path)])
    
    if skip_existing:
        cmd.append("--skip_existing")
    
    if dynamic_preset:
        cmd.append("--dynamic_preset")
    
    console.print(f"[dim]Concurrent processes: {concurrent}[/dim]")
    console.print(f"\n[dim]Running: {' '.join(cmd)}[/dim]\n")
    
    # Execute
    try:
        result = subprocess.run(cmd, check=True)
        console.print("\n[green][OK] Optimization completed successfully[/green]")
        return result.returncode
    except subprocess.CalledProcessError as e:
        console.print(f"\n[red][FAIL] Optimization failed with exit code {e.returncode}[/red]")
        sys.exit(e.returncode)
    except KeyboardInterrupt:
        console.print("\n[yellow]Optimization interrupted by user[/yellow]")
        sys.exit(1)

