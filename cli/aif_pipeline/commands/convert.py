# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Convert Command - Wraps scripts/cad_convert.py
"""

import subprocess
import sys
from pathlib import Path
from rich.console import Console

console = Console()


def get_script_path() -> Path:
    """Get path to cad_convert.py"""
    # Assume CLI is in aif-pipeline-samples/cli/
    cli_dir = Path(__file__).parent.parent.parent
    script_path = cli_dir.parent / "scripts" / "cad_convert.py"
    
    if not script_path.exists():
        console.print(f"[red]Error: Could not find cad_convert.py at {script_path}[/red]")
        sys.exit(1)
    
    return script_path


def run_convert(input_dir, output_dir, spec_path, concurrent, timeout, skip_existing, config):
    """Run CAD to USD conversion
    
    Args:
        input_dir: Input directory with CAD files
        output_dir: Output directory for USD files
        spec_path: Path to converter spec JSON
        concurrent: Number of concurrent processes
        timeout: Timeout per file
        skip_existing: Skip existing files
        config: Config object
    """
    console.print("\n[bold cyan]CAD to USD Conversion[/bold cyan]")
    console.print(f"Input:  {input_dir}")
    console.print(f"Output: {output_dir}")
    console.print(f"Spec:   {spec_path}")
    console.print(f"Concurrent processes: {concurrent}")
    console.print(f"Timeout per file: {timeout}s")
    
    # Build command
    script = get_script_path()
    cmd = [
        sys.executable,
        str(script),
        str(input_dir),
        str(output_dir),
        str(spec_path),
        "--num_concurrent", str(concurrent),
        "--timeout", str(timeout)
    ]
    
    # Add optional Kit paths from config if available
    if config and config.get('kit.path'):
        cmd.extend(["--kit_path", config.get('kit.path')])
    if config and config.get('kit.release_dir'):
        cmd.extend(["--release_dir", config.get('kit.release_dir')])
    if config and config.get('kit.cad_version'):
        cmd.extend(["--cad_version", config.get('kit.cad_version')])
    
    if skip_existing:
        cmd.append("--skip_existing")
    
    console.print(f"\n[dim]Running: {' '.join(cmd)}[/dim]\n")
    
    # Execute
    try:
        result = subprocess.run(cmd, check=True)
        console.print("\n[green][OK] Conversion completed successfully[/green]")
        return result.returncode
    except subprocess.CalledProcessError as e:
        console.print(f"\n[red][FAIL] Conversion failed with exit code {e.returncode}[/red]")
        sys.exit(e.returncode)
    except KeyboardInterrupt:
        console.print("\n[yellow]Conversion interrupted by user[/yellow]")
        sys.exit(1)

