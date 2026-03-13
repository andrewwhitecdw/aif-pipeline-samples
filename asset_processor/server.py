# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""
AIF Asset Processor - Web Server

Serves the web UI and provides API endpoints for:
- Configuration management
- CAD to USD conversion
- USD optimization with Scene Optimizer presets
- Asset validation
- Metadata creation and application
- Processor library updates

Usage:
    python server.py [--port PORT] [--host HOST] [--debug]

The server provides a REST API that wraps the aif-pipeline CLI commands,
making them accessible through a web-based user interface.

Project Structure:
    server/
    ├── __init__.py          # Package initialization
    ├── app.py               # Flask app factory and main entry point
    ├── utils.py             # Shared utility functions
    └── routes/
        ├── __init__.py      # Blueprint registration
        ├── config.py        # Configuration management endpoints
        ├── convert.py       # CAD conversion endpoints
        ├── files.py         # File browsing/reading/writing endpoints
        ├── library.py       # Processor library update endpoints
        ├── metadata.py      # Metadata creation/application endpoints
        ├── optimize.py      # Optimization endpoints
        └── validate.py      # Validation endpoints
"""

from server import main

if __name__ == '__main__':
    main()
