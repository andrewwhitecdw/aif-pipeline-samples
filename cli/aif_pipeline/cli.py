# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
AIF Pipeline CLI - Main Entry Point

Unified command-line interface for CAD-to-USD asset processing workflows.
"""

import click
from pathlib import Path
from rich.console import Console
from . import __version__
from .config import load_config

console = Console()


class OrderedGroup(click.Group):
    """Click Group that preserves command order instead of alphabetical sorting"""
    
    def list_commands(self, ctx):
        return list(self.commands)


@click.group(cls=OrderedGroup)
@click.version_option(version=__version__, prog_name="aif-pipeline")
@click.option('--config', '-c', type=click.Path(exists=True), help='Path to config file')
@click.pass_context
def cli(ctx, config):
    """AIF Pipeline - Unified CLI for CAD-to-USD Asset Processing

    Convert CAD files to USD, optimize with Scene Optimizer presets,
    validate against SimReady rules, and manage asset metadata.
    Run individual steps or the full end-to-end pipeline.
    """
    # Store config in context for commands to use
    ctx.ensure_object(dict)
    ctx.obj['config'] = load_config(Path(config) if config else None)


@cli.group(cls=OrderedGroup)
def config():
    """Manage AIF Pipeline configuration"""
    pass


@config.command('set')
@click.argument('key')
@click.argument('value')
@click.pass_context
def config_set(ctx, key, value):
    """Set configuration value
    
    Examples:
        aif-pipeline config set kit.path "D:/kit/kit.exe"  (Windows)
        aif-pipeline config set kit.path ~/kit/kit/kit  (Linux)
        aif-pipeline config set conversion.concurrent 128
    """
    from .commands.config_cmd import run_config_set
    config_obj = ctx.obj['config']
    run_config_set(config_obj, key, value)


@config.command('show')
@click.pass_context
def config_show(ctx):
    """Show current configuration"""
    from .commands.config_cmd import run_config_show
    config_obj = ctx.obj['config']
    run_config_show(config_obj)


@config.command('edit')
@click.pass_context
def config_edit(ctx):
    """Open configuration file in default editor"""
    from .commands.config_cmd import run_config_edit
    config_obj = ctx.obj['config']
    run_config_edit(config_obj)


@config.command('add')
@click.argument('name', required=False, default=None)
@click.option('--from', 'install_dir', required=True, type=str, help='Kit project root (directory with repo.bat/repo.sh or NGC extract)')
@click.option('--project', is_flag=True, help='Create project config (aif-pipeline.yaml) in the current directory instead of a named user config')
def config_add(name, install_dir, project):
    """Add a named configuration (or a project-local override with --project).
    
    Examples:
        aif-pipeline config add ngc_109 --from "D:/build/ngc/USD_Composer_109.0.3"  (Windows NGC)
        aif-pipeline config add kat_109 --from ~/kit-app-template  (Linux Kit App Template)
        aif-pipeline config add --project --from "D:/build/ngc/USD_Composer_109.0.3"  (project override)
    """
    from .commands.config_cmd import run_config_add
    if not project and not name:
        raise click.UsageError('NAME is required (or use --project for a project-local config)')
    run_config_add(name=name, install_dir=install_dir, project=project)


@config.command('list')
def config_list():
    """List all available configurations"""
    from .commands.config_cmd import run_config_list
    run_config_list()


@config.command('use')
@click.argument('name')
def config_use(name):
    """Switch to a different configuration
    
    Examples:
        aif-pipeline config use ngc_109
        aif-pipeline config use fat_110
    """
    from .commands.config_cmd import run_config_use
    run_config_use(name)


@cli.command()
@click.argument('input_dir', type=click.Path(exists=True))
@click.argument('output_dir', type=click.Path())
@click.option('--spec', type=click.Path(exists=True), help='Converter spec JSON file (uses config/repo default if not provided)')
@click.option('--concurrent', type=int, help='Number of concurrent processes')
@click.option('--timeout', type=int, help='Timeout per file in seconds')
@click.option('--skip-existing', is_flag=True, help='Skip already converted files')
@click.pass_context
def convert(ctx, input_dir, output_dir, spec, concurrent, timeout, skip_existing):
    """Convert CAD files to USD format
    
    Wraps: scripts/cad_convert.py
    """
    from .commands.convert import run_convert
    
    config = ctx.obj['config']
    
    # Use config/repo default spec if not provided
    spec_path = spec or config.get_conversion_spec()
    if not spec_path:
        console.print("[red]Error: --spec required (not set in config and repo default not found)[/red]")
        console.print("Set it with: aif-pipeline config set conversion.spec \"/path/to/spec.json\"")
        console.print("Or use: --spec /path/to/spec.json")
        raise click.Abort()
    
    run_convert(
        input_dir=input_dir,
        output_dir=output_dir,
        spec_path=spec_path,
        concurrent=concurrent or config.get('conversion.concurrent'),
        timeout=timeout or config.get('conversion.timeout'),
        skip_existing=skip_existing or config.get('conversion.skip_existing'),
        config=config
    )


@cli.command()
@click.argument('input_dir', type=click.Path(exists=True))
@click.argument('output_dir', type=click.Path(), required=False)
@click.option('--preset', type=click.Path(exists=True), help='Scene Optimizer preset JSON (uses config if not provided)')
@click.option('--concurrent', type=int, help='Number of concurrent processes (overrides config)')
@click.option('--kit-path', type=click.Path(), help='Path to Kit executable')
@click.option('--app', type=str, help='Kit application file')
@click.pass_context
def optimize(ctx, input_dir, output_dir, preset, concurrent, kit_path, app):
    """Apply Scene Optimizer preset to USD files
    
    Wraps: scripts/optimize.py
    
    If OUTPUT_DIR is provided, copies files there first (preserves originals).
    If OUTPUT_DIR is omitted, modifies INPUT_DIR files in place.
    """
    from .commands.optimize import run_optimize
    
    config = ctx.obj['config']
    
    # Use config preset if not provided
    preset_file = preset or config.get_optimization_preset()
    if not preset_file:
        console.print("[red]Error: --preset required (not set in config and repo default not found)[/red]")
        raise click.Abort()
    
    run_optimize(
        input_dir=input_dir,
        output_dir=output_dir,
        preset_file=preset_file,
        concurrent=concurrent,
        kit_path=kit_path or config.get_kit_path(),
        kit_app=app or config.get('kit.app'),
        config=config
    )


@cli.command()
@click.argument('input_dir', type=click.Path(exists=True))
@click.argument('output_dir', type=click.Path())
@click.option('--stage', type=click.Choice(['pre', 'post']), default='pre', help='Validation stage')
@click.option('--concurrent', type=int, help='Number of concurrent processes (overrides config)')
@click.option('--skip-existing', is_flag=True, help='Skip already validated files')
@click.option('--fix', is_flag=True, help='Apply fixes for validation errors')
@click.option('--output-assets', type=click.Path(), help='Output directory for fixed assets (only used with --fix)')
@click.option('--kit-path', type=click.Path(), help='Path to Kit executable')
@click.option('--fine-grained', is_flag=True, help='Run each validation rule as separate process (per-rule timing)')
@click.option('--no-native-geometry-filter', is_flag=True, help='Always run geometry checks regardless of native geometry')
@click.option('--feature', type=str, help='Feature name to validate against (e.g., minimal_placeable_visual). Mutually exclusive with --fine-grained')
@click.option('--feature-version', type=str, default='1.0.0', help='Feature version (default: 1.0.0)')
@click.option('--predicate', type=click.Choice(['Any', 'IsError', 'IsWarning', 'IsFailure']), default='Any', help='Severity filter for feature validation (default: Any)')
@click.pass_context
def validate(ctx, input_dir, output_dir, stage, concurrent, skip_existing, fix, output_assets, kit_path, fine_grained, no_native_geometry_filter, feature, feature_version, predicate):
    """Validate USD assets
    
    Wraps: scripts/validate.py
    
    Validation Modes:
      - Standard (default):  Category-based validation (fast, comprehensive)
      - Feature (--feature): Validate against a specific feature like minimal_placeable_visual
      - Fine-grained (--fine-grained): Per-rule timing (slow, diagnostic)
    
    Examples:
      Standard: aif-pipeline validate input/ output/
      Feature:  aif-pipeline validate input/ output/ --feature minimal_placeable_visual
      Feature:  aif-pipeline validate input/ output/ --feature minimal_placeable_visual --feature-version 1.0.0 --predicate IsError
    """
    from .commands.validate import run_validate
    
    config = ctx.obj['config']
    run_validate(
        input_dir=input_dir,
        output_dir=output_dir,
        stage=stage,
        concurrent=concurrent,
        skip_existing=skip_existing or config.get('validation.skip_existing'),
        fix=fix or config.get('validation', {}).get('fix', False),
        output_assets_dir=output_assets,
        kit_path=kit_path or config.get_kit_path(),
        fine_grained=fine_grained,
        no_native_geometry_filter=no_native_geometry_filter,
        feature=feature,
        feature_version=feature_version,
        predicate=predicate,
        config=config
    )


@cli.group(cls=OrderedGroup)
def metadata():
    """Create, update, and apply metadata to USD assets"""
    pass


@metadata.command('create')
@click.option('--type', '-t', 'template_type', 
              type=click.Choice(['cdu', 'crah', 'ups', 'gb300_rack']),
              required=True,
              help='Equipment type (cdu=Coolant Distribution Unit, crah=Computer Room Air Handler, ups=Uninterruptible Power Supply, gb300_rack=GB300 Rack)')
@click.option('--output', '-o', required=True, type=click.Path(), help='Output JSON file')
def metadata_create(template_type, output):
    """Create metadata template for AI Factory equipment
    
    Wraps: metadata/create_metadata_template.py
    
    Example:
        aif-pipeline metadata create --type cdu --output cdu_metadata.json
        aif-pipeline metadata create --type gb300_rack --output gb300_rack_metadata.json
    """
    from .commands.metadata import run_create_metadata
    
    run_create_metadata(template_type=template_type, output=output)


@metadata.command('update')
@click.argument('usda_file', type=click.Path(exists=True))
@click.option('--type', '-t', 'equipment_type',
              type=click.Choice(['cdu', 'crah', 'ups', 'gb300_rack']),
              default=None,
              help='Equipment type (auto-detected from aif:core:assetClass if omitted)')
@click.option('--dry-run', is_flag=True, default=False,
              help='Show what would change without writing to disk')
def metadata_update(usda_file, equipment_type, dry_run):
    """Update existing USDA properties from current template

    Compares an existing .usda properties layer against the current template.
    If --type is omitted, the equipment type is auto-detected from the
    aif:core:assetClass attribute in the USDA file.

    Adds any missing properties and updates aif:core:assetVersion if the
    template defines a different value. Never removes existing properties.

    Example:
        aif-pipeline metadata update props.usda
        aif-pipeline metadata update props.usda --type cdu
        aif-pipeline metadata update props.usda --type gb300_rack --dry-run
    """
    from .commands.metadata import run_update_metadata

    run_update_metadata(
        usda_file=usda_file,
        equipment_type=equipment_type,
        dry_run=dry_run,
    )


@metadata.command('apply')
@click.argument('input_json', type=click.Path(exists=True))
@click.option('--output', '-o', required=True, type=click.Path(), help='Output USD file')
@click.option('--prim', required=True, help='Default prim name')
@click.option('--namespace', help='Namespace override')
def metadata_apply(input_json, output, prim, namespace):
    """Apply metadata from JSON to USD
    
    Wraps: metadata/apply_metadata.py
    """
    from .commands.metadata import run_apply_metadata
    
    run_apply_metadata(
        input_json=input_json,
        output=output,
        default_prim=prim,
        namespace=namespace
    )


@metadata.command('electrical')
@click.argument('input_csv', type=click.Path(exists=True))
@click.argument('output_usdc', type=click.Path())
@click.option('--prim', required=True, help='Default prim name')
@click.option('--property', help='Custom property name (default: derived from CSV Label)')
def metadata_electrical(input_csv, output_usdc, prim, property):
    """Convert electrical CSV time-series data to USDC
    
    Wraps: metadata/electrical/electrical_metadata.py
    
    Parses large CSV files with electrical time-series data (TIME, VALUE pairs)
    and creates efficient binary USDC files with Float2Array properties.
    Optimized for millions of data points.
    
    Examples:
        aif-pipeline metadata electrical data.csv phase1.usdc --prim Root
        aif-pipeline metadata electrical phase1.csv phase1.usdc --prim Root --property Phase1_Current
    """
    from .commands.metadata import run_electrical_metadata
    
    run_electrical_metadata(
        input_csv=input_csv,
        output=output_usdc,
        default_prim=prim,
        property_name=property
    )


@cli.command()
@click.argument('input_dir', type=click.Path(exists=True))
@click.argument('output_dir', type=click.Path())
@click.option('--spec', type=click.Path(exists=True), help='Converter spec JSON (uses config if not provided)')
@click.option('--preset', type=click.Path(exists=True), help='Scene Optimizer preset JSON (uses config if not provided)')
@click.option('--metadata-types', help='Comma-separated metadata types (e.g., core,electrical)')
@click.option('--steps', help='Comma-separated steps to run (e.g., convert,optimize,validate)')
@click.option('--no-validate', is_flag=True, help='Skip validation step (run only convert and optimize)')
@click.option('--skip-existing', is_flag=True, help='Skip existing outputs in all steps')
@click.pass_context
def run(ctx, input_dir, output_dir, spec, preset, metadata_types, steps, no_validate, skip_existing):
    """Run complete pipeline or custom sequence of steps
    
    Steps: convert, optimize, validate
    
    Workflow:
      1. convert  - CAD to USD conversion -> Converted/
      2. optimize - Scene optimization -> Optimized/
      3. validate - Validate optimized assets using OAV (AIF rules)
    
    Default: all steps (use --no-validate to skip validation)
    
    Note: Metadata creation/application is manual - use 'aif-pipeline metadata' commands separately
    """
    from .commands.run import run_pipeline
    
    config = ctx.obj['config']
    
    # Use config values as fallback
    spec_path = spec or config.get('conversion.spec')
    preset_file = preset or config.get_optimization_preset()
    
    # Parse steps and metadata types
    if no_validate:
        step_list = ['convert', 'optimize']
    else:
        step_list = steps.split(',') if steps else None
    metadata_list = metadata_types.split(',') if metadata_types else config.get('metadata.types', ['core'])
    
    run_pipeline(
        input_dir=input_dir,
        output_dir=output_dir,
        spec_path=spec_path,
        preset_file=preset_file,
        metadata_types=metadata_list,
        steps=step_list,
        skip_existing=skip_existing,
        config=config
    )


def main():
    """Main entry point"""
    cli(obj={})


if __name__ == '__main__':
    main()

