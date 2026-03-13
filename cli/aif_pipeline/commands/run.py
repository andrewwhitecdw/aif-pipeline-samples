# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Run Command - Pipeline orchestration
Executes complete workflow or custom sequence
"""

import subprocess
import sys
import time
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from .convert import run_convert
from .optimize import run_optimize
from .metadata import run_create_metadata, run_apply_metadata

console = Console()


def _get_oav_dir() -> Path:
    """Get path to the oav/ directory (contains pyproject.toml for uv run)."""
    cli_dir = Path(__file__).parent.parent.parent
    oav_dir = cli_dir.parent / "oav"
    if not oav_dir.exists():
        console.print(f"[red]Error: Could not find oav directory at {oav_dir}[/red]")
        sys.exit(1)
    return oav_dir


def _run_oav_validate(asset_path: str) -> int:
    """Run OAV validation on a single USD asset.

    Executes:  uv run validate --category AIF <asset_path>
    from the oav/ project directory.

    Returns the process exit code (0 = pass).
    """
    oav_dir = _get_oav_dir()
    cmd = ["uv", "run", "validate", "--category", "AIF", str(asset_path)]
    console.print(f"[dim]Running: {' '.join(cmd)}[/dim]")
    result = subprocess.run(cmd, cwd=str(oav_dir))
    return result.returncode


def _find_usd_files(directory: Path) -> list[Path]:
    """Recursively find all .usd / .usda / .usdc files in a directory."""
    files = []
    for ext in ("*.usd", "*.usda", "*.usdc"):
        files.extend(directory.rglob(ext))
    return sorted(files)


def run_pipeline(input_dir, output_dir, spec_path, preset_file, metadata_types, steps, skip_existing, config):
    """Run complete asset processing pipeline
    
    Args:
        input_dir: Input directory (CAD files)
        output_dir: Base output directory (creates subdirectories: Converted, Optimized)
        spec_path: Converter spec JSON
        preset_file: Scene Optimizer preset JSON
        metadata_types: List of metadata types to apply
        steps: List of steps to run (None = all)
        skip_existing: Skip existing outputs
        config: Config object
    
    Workflow:
        1. Convert CAD files -> Converted/
        2. Optimize USD files -> Optimized/
        3. Validate optimized assets (OAV / AIF rules)
    """
    console.print("\n[bold cyan]=== AIF Pipeline Execution ===[/bold cyan]\n")
    
    # Start timing
    start_time = time.time()
    
    # Default steps
    all_steps = ['convert', 'optimize', 'validate']
    steps_to_run = steps if steps else all_steps
    
    # Define output structure
    base_output = Path(output_dir)
    converted_dir = base_output / "Converted"
    optimized_dir = base_output / "Optimized"
    
    console.print(f"Steps to execute: {', '.join(steps_to_run)}")
    console.print(f"Input:       {input_dir}")
    console.print(f"Output base: {output_dir}")
    console.print(f"  -> Converted: {converted_dir}")
    console.print(f"  -> Optimized: {optimized_dir}\n")
    
    # Create base output directory
    base_output.mkdir(parents=True, exist_ok=True)
    
    try:
        # Step 1: Convert
        if 'convert' in steps_to_run:
            if not spec_path:
                spec_path = config.get('conversion.spec')
            if not spec_path:
                console.print("[red]Error: --spec required for conversion step[/red]")
                return 1
            
            console.print("\n[bold]Step 1/3: CAD Conversion[/bold]")
            run_convert(
                input_dir=input_dir,
                output_dir=str(converted_dir),
                spec_path=spec_path,
                concurrent=config.get('conversion.concurrent'),
                timeout=config.get('conversion.timeout'),
                skip_existing=skip_existing,
                config=config
            )
        
        # Step 2: Optimize
        if 'optimize' in steps_to_run:
            if not preset_file:
                preset_file = config.get_optimization_preset()
            if not preset_file:
                console.print("[red]Error: --preset required for optimization step (not set in config and repo default not found)[/red]")
                return 1
            
            console.print("\n[bold]Step 2/3: Scene Optimization[/bold]")
            # Input is converted_dir, output is optimized_dir (non-destructive)
            run_optimize(
                input_dir=str(converted_dir),
                output_dir=str(optimized_dir),
                preset_file=preset_file,
                concurrent=config.get('optimization.concurrent'),
                kit_path=config.get_kit_path(),
                kit_app=config.get('kit.app'),
                config=config
            )
        
        # Step 3: Validate optimized assets using OAV (AIF rules)
        if 'validate' in steps_to_run:
            if not optimized_dir.exists():
                console.print("[yellow]Skipping validate: Optimized directory does not exist[/yellow]")
            else:
                console.print("\n[bold]Step 3/3: Validate Optimized Assets (OAV)[/bold]")
                usd_files = _find_usd_files(optimized_dir)
                if not usd_files:
                    console.print("[yellow]No USD files found in optimized directory[/yellow]")
                else:
                    console.print(f"Found {len(usd_files)} USD file(s) to validate\n")
                    passed = 0
                    failed = 0
                    for i, usd_file in enumerate(usd_files, 1):
                        console.print(f"\n[bold cyan][{i}/{len(usd_files)}][/bold cyan] Validating: {usd_file.name}")
                        rc = _run_oav_validate(str(usd_file))
                        if rc == 0:
                            console.print(f"  [green]✓ PASSED[/green]")
                            passed += 1
                        else:
                            console.print(f"  [red]✗ FAILED (exit code {rc})[/red]")
                            failed += 1
                    
                    console.print(f"\n[bold]Validation summary:[/bold] {passed} passed, {failed} failed out of {len(usd_files)} file(s)")
        
        # Success
        elapsed_time = time.time() - start_time
        console.print("\n[bold green]=== Pipeline Completed Successfully ===[/bold green]")
        console.print(f"[cyan]Total time: {_format_duration(elapsed_time)}[/cyan]\n")
        return 0
        
    except KeyboardInterrupt:
        elapsed_time = time.time() - start_time
        console.print("\n[yellow]Pipeline interrupted by user[/yellow]")
        console.print(f"[cyan]Elapsed time: {_format_duration(elapsed_time)}[/cyan]")
        return 1
    except Exception as e:
        elapsed_time = time.time() - start_time
        console.print(f"\n[red]Pipeline failed: {e}[/red]")
        console.print(f"[cyan]Elapsed time: {_format_duration(elapsed_time)}[/cyan]")
        return 1


def _format_duration(seconds):
    """Format duration in a human-readable format"""
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = seconds % 60
        return f"{minutes}m {secs:.1f}s"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = seconds % 60
        return f"{hours}h {minutes}m {secs:.1f}s"

