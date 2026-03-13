# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
AIF Asset Processor - Server Package

Modular Flask server for the AIF Asset Processor web UI.
"""

from .app import create_app, main

__all__ = ['create_app', 'main']
