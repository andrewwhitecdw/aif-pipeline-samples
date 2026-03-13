# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Route blueprints for the AIF Asset Processor server.
"""

from .config import config_bp
from .convert import convert_bp
from .files import files_bp
from .library import library_bp
from .metadata import metadata_bp
from .optimize import optimize_bp
from .run import run_bp
from .validate import validate_bp

__all__ = [
    'config_bp',
    'convert_bp',
    'files_bp',
    'library_bp',
    'metadata_bp',
    'optimize_bp',
    'run_bp',
    'validate_bp',
]
