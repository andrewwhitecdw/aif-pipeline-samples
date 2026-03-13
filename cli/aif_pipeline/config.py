# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Configuration management for AIF Pipeline
Handles loading, saving, and accessing configuration settings
"""

import os
import yaml
from pathlib import Path
from typing import Optional, Dict, Any
from rich.console import Console

console = Console()


class Config:
    """Configuration manager for AIF Pipeline"""

    DEFAULT_CONFIG_DIR = Path.home() / ".aif-pipeline"
    DEFAULT_CONFIG_FILE = DEFAULT_CONFIG_DIR / "config.yaml"
    PROJECT_CONFIG_FILE = Path.cwd() / "aif-pipeline.yaml"

    # Default configuration with inline documentation
    # These comments will be included when generating YAML files
    DEFAULT_CONFIG_COMMENTS = {
        "kit": {
            "path": "Path to Kit executable (kit.exe on Windows, kit on Linux)",
            "release_dir": "Kit release directory (parent of kit/ and extscache/)",
            "app": "Kit application file (.kit)",
            "cad_version": "CAD converter version",
        },
        "conversion": {
            "spec": "Converter specification file (default: scripts/data/creo_spec.json)",
            "concurrent": "Number of concurrent conversion processes",
            "timeout": "Timeout per file in seconds",
            "skip_existing": "Skip files with existing outputs",
        },
        "optimization": {
            "preset": "Scene Optimizer preset file path (.json)",
            "concurrent": "Number of concurrent optimization processes",
            "timeout": "Timeout per file in seconds",
            "skip_existing": "Skip files with existing outputs",
            "dynamic_preset": "Inject native mesh paths into preset per file",
        },
        "validation": {
            "mode": "Validation mode: standard (category-based), feature (feature-based)",
            "concurrent": "Number of concurrent validation processes",
            "timeout": "Timeout per file in seconds (standard mode)",
            "skip_existing": "Skip files with existing validation reports",
            "fix": "Apply fixes for validation errors automatically",
            "csv_output": "Enable CSV output for validation results",
            "report_format": "Report format: text, csv",
            "validator_version": "Asset validator version (auto-detect if null)",
            "so_validator_version": "Scene Optimizer validators version (optional)",
            "fine_grained": "Run each validation rule as separate process (slower, detailed timing)",
            "timeout_per_rule": "Timeout per rule in seconds (fine-grained mode only)",
            "native_geometry_filter": "Only run Omni:Geometry if native geometry detected",
        },
        "metadata": {
            "types": "Default metadata types to apply",
            "default_prim": "Default prim name for metadata",
        },
    }

    DEFAULT_CONFIG = {
        "kit": {
            "path": None,
            "release_dir": None,
            "app": "my_company.my_usd_composer.kit",
            "cad_version": "507.1.3+109.0.0.u81f",
        },
        "conversion": {
            "spec": None,
            "concurrent": 64,
            "timeout": 7200,
            "skip_existing": False,
        },
        "optimization": {
            "preset": None,
            "concurrent": 4,
            "timeout": 3600,
            "skip_existing": False,
            "dynamic_preset": False,
        },
        "validation": {
            "mode": "standard",
            "concurrent": 10,
            "timeout": 7200,
            "skip_existing": False,
            "fix": False,
            "csv_output": True,
            "report_format": "text",
            "validator_version": None,
            "so_validator_version": None,
            "fine_grained": False,
            "timeout_per_rule": 600,
            "native_geometry_filter": True,
        },
        "metadata": {
            "types": ["core"],
            "default_prim": "Root",
        },
    }

    def __init__(self, config_file: Optional[Path] = None):
        """Initialize config manager
        
        Args:
            config_file: Path to config file (optional, uses default if not provided)
        """
        self.config_file = self._resolve_config_file(config_file)
        self.data = self._load_config()

    def _resolve_config_file(self, config_file: Optional[Path]) -> Path:
        """Resolve which config file to use
        
        Priority:
        1. Explicitly provided config_file
        2. Project config (./aif-pipeline.yaml)
        3. User config (~/.aif-pipeline/config.yaml)
        """
        if config_file:
            return Path(config_file)
        
        # Check for project config
        if self.PROJECT_CONFIG_FILE.exists():
            return self.PROJECT_CONFIG_FILE
        
        # Use user config
        return self.DEFAULT_CONFIG_FILE

    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or create default"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = yaml.safe_load(f) or {}
                # Merge with defaults to ensure all keys exist
                return self._merge_with_defaults(data)
            except Exception as e:
                console.print(f"[yellow]Warning: Could not load config: {e}[/yellow]")
                return self.DEFAULT_CONFIG.copy()
        else:
            return self.DEFAULT_CONFIG.copy()

    def _merge_with_defaults(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Merge loaded config with defaults"""
        merged = self.DEFAULT_CONFIG.copy()
        for key, value in data.items():
            if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
                merged[key].update(value)
            else:
                merged[key] = value
        return merged

    def save(self):
        """Save configuration to file with inline comments"""
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Build YAML with inline comments
        lines = ["# AIF Pipeline Configuration\n", "# Auto-generated configuration file\n", "\n"]
        
        def write_section(data, comments, indent=0, section_name=""):
            """Recursively write config sections with inline comments"""
            result = []
            indent_str = "  " * indent
            
            for key, value in data.items():
                if isinstance(value, dict):
                    # Category headers get no inline comment
                    result.append(f"{indent_str}{key}:\n")
                    result.extend(write_section(value, comments.get(key, {}), indent + 1, section_name=key))
                else:
                    # Get comment for this key (only use string comments, not dict comments)
                    comment = ""
                    if isinstance(comments, dict) and key in comments:
                        comment_value = comments[key]
                        if isinstance(comment_value, str):
                            comment = comment_value
                    
                    comment_str = f"  # {comment}" if comment else ""
                    
                    if isinstance(value, list):
                        result.append(f"{indent_str}{key}:{comment_str}\n")
                        for item in value:
                            result.append(f"{indent_str}  - {item}\n")
                    elif value is None:
                        result.append(f"{indent_str}{key}: null{comment_str}\n")
                    elif isinstance(value, bool):
                        result.append(f"{indent_str}{key}: {str(value).lower()}{comment_str}\n")
                    elif isinstance(value, str):
                        # Quote strings if they contain special characters
                        if any(c in value for c in [':', '#', '@', '&', '*', '!', '|', '>', '<', '%', '?']):
                            result.append(f'{indent_str}{key}: "{value}"{comment_str}\n')
                        else:
                            result.append(f"{indent_str}{key}: {value}{comment_str}\n")
                    else:
                        result.append(f"{indent_str}{key}: {value}{comment_str}\n")
                
                # Add feature mode example after native_geometry_filter in validation section
                if section_name == "validation" and key == "native_geometry_filter":
                    result.append(f"\n")
                    result.append(f"{indent_str}# ===== Feature Validation Mode =====\n")
                    result.append(f"{indent_str}# To enable feature validation: Change 'mode' above to \"feature\" and uncomment below\n")
                    result.append(f"{indent_str}# feature:\n")
                    result.append(f"{indent_str}#   name: \"minimal_placeable_visual\"  # Feature to validate against\n")
                    result.append(f"{indent_str}#   version: \"1.0.0\"  # Feature version (e.g., 1.0.0, 2.0.0)\n")
                    result.append(f"{indent_str}#   predicate: \"Any\"  # Severity filter: Any (all), IsError (errors only), IsWarning (warnings only), IsFailure (failures only)\n")
            
            return result
        
        lines.extend(write_section(self.data, self.DEFAULT_CONFIG_COMMENTS))
        
        with open(self.config_file, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        
        console.print(f"[green]OK[/green] Configuration saved to: {self.config_file}")

    def get(self, key: str, default: Any = None) -> Any:
        """Get config value using dot notation (e.g., 'kit.path')"""
        keys = key.split('.')
        value = self.data
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
        return value if value is not None else default

    def set(self, key: str, value: Any):
        """Set config value using dot notation (e.g., 'kit.path')"""
        keys = key.split('.')
        data = self.data
        
        # Navigate to parent
        for k in keys[:-1]:
            if k not in data:
                data[k] = {}
            data = data[k]
        
        # Set value
        data[keys[-1]] = value

    def get_kit_path(self) -> Optional[str]:
        """Get Kit executable path from config or environment"""
        # Try config
        kit_path = self.get("kit.path")
        if kit_path:
            return kit_path
        
        # Try environment variable
        kit_path = os.environ.get("AIF_KIT_PATH")
        if kit_path:
            return kit_path
        
        return None

    def get_kit_release_dir(self) -> Optional[str]:
        """Get Kit release directory from config or environment"""
        release_dir = self.get("kit.release_dir")
        if release_dir:
            return release_dir
        
        release_dir = os.environ.get("AIF_KIT_RELEASE_DIR")
        if release_dir:
            return release_dir
        
        return None

    def get_conversion_spec(self) -> Optional[str]:
        """Get conversion spec path from config or use repo default"""
        spec = self.get("conversion.spec")
        if spec:
            return spec
        
        # Fallback to repo default spec
        # Assume CLI is in aif-pipeline-samples/cli/
        cli_dir = Path(__file__).parent
        repo_root = cli_dir.parent
        default_spec = repo_root / "scripts" / "data" / "creo_spec.json"
        
        if default_spec.exists():
            return str(default_spec)
        
        return None

    def get_optimization_preset(self) -> Optional[str]:
        """Get optimization preset path from config or use repo default"""
        preset = self.get("optimization.preset")
        if preset:
            return preset

        cli_dir = Path(__file__).parent
        repo_root = cli_dir.parent.parent
        default_preset = repo_root / "so" / "generic" / "generic_preset.json"

        if default_preset.exists():
            return str(default_preset)

        return None


def load_config(config_file: Optional[Path] = None) -> Config:
    """Load configuration (convenience function)"""
    return Config(config_file)

