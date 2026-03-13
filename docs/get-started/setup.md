---
description: "Install USD Composer, the aif-pipeline CLI, and Asset Processor dependencies"
---

# Setup

This guide installs everything you need to run the AIF Pipeline tools:

1. **Kit Installation** - NVIDIA Omniverse Kit application (USD Composer)
2. **AIF Pipeline CLI** - command-line tool for converting, optimizing, and validating USD assets
3. **Asset Processor** - browser-based front-end for building Scene Optimizer presets

After completing this page, continue to {doc}`quickstart` to configure Kit paths and run your first pipeline.

## Prerequisites

- Windows 10/11 or Linux (Ubuntu 20.04+)
- 16 GB+ RAM recommended
- NVIDIA RTX GPU
- **Git** - Required to clone the repository ([git-scm.com](https://git-scm.com/))
- **Python 3.10 - 3.12** - `uv` can download this automatically during setup, so manual installation is optional
- **PowerShell execution policy** (Windows only) - The setup script requires permission to run `.ps1` scripts. If you see an `UnauthorizedAccess` error, open PowerShell and run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

## Kit Installation

Choose one of the following methods to install USD Composer.

### Option 1: Kit App Template (Quickstart)

**Recommended for most users** - Uses the official NVIDIA kit-app-template with automated setup.

Follow the [Kit App Template Quickstart](https://github.com/NVIDIA-Omniverse/kit-app-template?tab=readme-ov-file#quick-start).

:::{note}
If you encounter permission errors, run your terminal with elevated privileges (Administrator on Windows, sudo on Linux).
:::

:::{warning}
Some corporate/enterprise environments have network restrictions that can prevent this method from working. If you encounter issues, use Option 2 below.
:::

:::{tip}
If you used Option 1, skip ahead to [AIF Pipeline CLI Installation](#aif-pipeline-cli-installation). The remaining steps in this section apply only to Option 2.
:::

---

### Option 2: Manual Setup Through NGC (Air-Gapped/Offline)

Use this method for air-gapped or offline environments.

**Step 1: Download Kit Components**

1. Navigate to the NGC Kit SDK Air Gap page for your platform:
   - **Windows:** [Kit SDK Air Gap - Windows (PB 25h2)](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/kit-sdk-airgap-windows-pb25h2?version=109.0.3)
   - **Linux:** [Kit SDK Air Gap - Linux (PB 25h2)](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/kit-sdk-airgap-linux-pb25h2?version=109.0.3)
2. **Download Kit SDK Air Gap:** Click **File Browser** > **Actions** (triple dot) > **Download File**
3. **Download Kit Extensions Registry:** Navigate to [Kit Extensions Registry (PB 25h2)](https://catalog.ngc.nvidia.com/orgs/nvidia/teams/omniverse/resources/kit-extensions-registry-pb25h2/version), then **File Browser** > **Actions** > **Download File**

   :::{note}
   This is a large download (several GB) and will take time.
   :::

**Step 2: Extract Components**

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
tar -xf D:/downloads/kit-sdk-airgap.zip -C D:/build/ngc/109.0.3
```

```powershell
tar -xf D:/downloads/kit-extensions-registry.zip -C D:/build/ngc/109.0.3_extsregistry
```

:::{tip}
`tar` is built into Windows 10+ and is significantly faster than `Expand-Archive` for large archives. If `tar` is not available, you can use `Expand-Archive` instead:

```powershell
Expand-Archive D:/downloads/kit-sdk-airgap.zip -DestinationPath D:/build/ngc/109.0.3
```
:::
::::

::::{tab-item} Linux
:sync: linux
```bash
unzip kit-sdk-airgap.zip -d ~/build/ngc/109.0.3
```

```bash
unzip kit-extensions-registry.zip -d ~/build/ngc/109.0.3_extsregistry
```
::::

:::::

**Step 3: Create USD Composer Project**

Navigate to the extracted Kit SDK and run the new project script:

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
cd D:/build/ngc/109.0.3
```

```powershell
.\new_project.bat
```
::::

::::{tab-item} Linux
:sync: linux
```bash
cd ~/build/ngc/109.0.3
```

```bash
./new_project.sh
```
::::

:::::

Follow the prompts:
1. **Accept governing terms**
2. **Path to new repository**: Enter path for USD Composer application (example: `D:/build/ngc/USD_Composer_109.0.3`)

**Step 4: Configure USD Composer Template**

Navigate to the new USD Composer repository and create the application template:

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
cd D:/build/ngc/USD_Composer_109.0.3
```

```powershell
.\repo.bat template new
```
::::

::::{tab-item} Linux
:sync: linux
```bash
cd ~/build/ngc/USD_Composer_109.0.3
```

```bash
./repo.sh template new
```
::::

:::::

Follow the prompts:
1. **Accept governing terms**
2. **Choose Application**
3. **Choose USD Composer**
4. **Press Enter six times** (accept all defaults)
5. **Add application layers?** > Choose **No**

:::{note}
Keeping defaults simplifies usage with the AIF Pipeline Samples code.
:::

**Step 5: Configure Extensions Registry**

Before building, add the local extensions registry to the project configuration. Open `repo.toml` in your USD Composer project directory, find the `[repo_precache_exts]` section, and add the `registries` array (adjust paths to match where you extracted the registry):

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```toml
[repo_precache_exts]
registries = [
     { name = "ngc_registry", url = "D:/build/ngc/109.0.3_extsregistry" },
]
# Apps to run and precache
apps = ["${root}/source/apps/my_company.my_usd_composer.kit"]
# Generate a simple Kit file to pull some build-time extensions
generated_app_path = "${root}/_build/exts.deps.generated.kit"
```
::::

::::{tab-item} Linux
:sync: linux
```toml
[repo_precache_exts]
registries = [
     { name = "ngc_registry", url = "/home/<your-username>/build/ngc/109.0.3_extsregistry" },
]
# Apps to run and precache
apps = ["${root}/source/apps/my_company.my_usd_composer.kit"]
# Generate a simple Kit file to pull some build-time extensions
generated_app_path = "${root}/_build/exts.deps.generated.kit"
```

:::{note}
Replace `/home/<your-username>/` with your actual home directory path.
:::
::::

:::::

Save and close the file.

**Step 6: Build USD Composer**

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
.\repo.bat build
```
::::

::::{tab-item} Linux
:sync: linux
```bash
./repo.sh build
```
::::

:::::

Wait for the build to complete (can take several minutes on the first build).

**Step 7: Launch USD Composer**

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
.\repo.bat launch
```
::::

::::{tab-item} Linux
:sync: linux
```bash
./repo.sh launch
```
::::

:::::

On first launch:
- **Accept firewall notification** (if prompted)
- **RTX Loading** can take longer on the first run
- USD Composer interface should appear

---

## AIF Pipeline CLI Installation

:::{admonition} Naming note
:class: note

**AIF Pipeline Samples** (`aif-pipeline-samples`) is the **repository** containing scripts, presets, and the CLI source code. **AIF Pipeline CLI** (`aif-pipeline`) is the **command-line tool** installed from the `cli/` directory inside that repo. The CLI wraps Omniverse Kit extensions (Scene Optimizer, Asset Validator, CAD Converter) into a single `aif-pipeline` command.
:::

:::{admonition} Windows users
:class: warning

All commands below are for **PowerShell** (not Command Prompt / CMD). If you are using CMD, switch to PowerShell first: type `powershell` and press Enter.

**Shell differences (Windows compared to Linux)**
- Running commands: use `uv run <command>` on both platforms (no manual activation needed)
- Manual activation: PowerShell uses `.\.venv\Scripts\Activate.ps1`. Linux uses `source .venv/bin/activate`.
- Environment variables: PowerShell uses `$env:VAR`. Linux uses `$VAR`.
:::

### Python Version Requirements

**Supported versions** - Python 3.10, 3.11, and 3.12.

`uv` handles Python version selection automatically - `uv sync` reads the version constraint from `pyproject.toml` and downloads a compatible Python if needed. You do **not** need to install Python manually, and adding Python to your system PATH is **not required**. `uv` discovers and manages Python installations independently.

:::{note}
Python 3.13+ is not yet supported by all dependencies (notably `usd-core`). If your system default is 3.13+, this is not a problem - `uv sync` automatically selects a compatible version within the `>=3.10,<3.13` range.
:::

(step-1-get-the-repository)=
### Step 1: Get the Repository

Clone the repository into a directory of your choice. This can be any location on your system - it is recommended to keep it **outside** of your Kit/Composer installation directory to avoid confusion.

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
cd D:\projects
```

Clone through SSH:

```powershell
git clone git@github.com:NVIDIA-Omniverse/aif-pipeline-samples.git
```

Or through HTTPS:

```powershell
git clone https://github.com/NVIDIA-Omniverse/aif-pipeline-samples.git
```

Enter the repo root:

```powershell
cd aif-pipeline-samples
```
::::

::::{tab-item} Linux
:sync: linux
```bash
cd ~/projects
```

Clone through SSH:

```bash
git clone git@github.com:NVIDIA-Omniverse/aif-pipeline-samples.git
```

Or through HTTPS:

```bash
git clone https://github.com/NVIDIA-Omniverse/aif-pipeline-samples.git
```

Enter the repo root:

```bash
cd aif-pipeline-samples
```
::::

:::::

:::{important}
You are now in the **repo root** (`aif-pipeline-samples/`). All remaining commands on this page and in the {doc}`quickstart` assume you are in this directory. Do **not** run these commands from a Kit app template directory.
:::

After cloning, the repository layout is:

```
aif-pipeline-samples/            <-- repo root ($AIF_PIPELINE_SAMPLES_ROOT)
├── pyproject.toml               <-- workspace definition (uv sync reads this)
├── cli/                         <-- CLI source (installed as editable workspace member)
├── asset_processor/             <-- Asset Processor web app
│   └── server.py
├── oav/                         <-- Asset validators (workspace member)
├── so/                          <-- Scene Optimizer presets
├── docs/
├── setup.ps1                    <-- Automated setup (Windows)
├── setup.sh                     <-- Automated setup (Linux)
└── .venv/                       <-- created by setup script or uv sync
```

### Step 2: Install Everything

Choose **one** of the two options below. Option A is recommended for most users.

#### Option A: Automated Setup (Recommended)

Run the setup script from the repo root. The script handles everything:

- Installs `uv` (fast Python package manager) if not already present
- Downloads a compatible Python (3.10-3.12) if none is found on your system
- Sets the `AIF_PIPELINE_SAMPLES_ROOT` environment variable
- Runs `uv sync` to create the virtual environment and install all dependencies

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
.\setup.ps1
```
::::

::::{tab-item} Linux
:sync: linux
```bash
./setup.sh
```
If you see ``Permission denied``, run ``bash setup.sh`` instead (or ``chmod +x setup.sh`` then ``./setup.sh``).
::::

:::::

You should see three steps complete:

```
=== AIF Pipeline Samples Setup ===

[1/3] Checking uv...
  uv 0.6.x
[2/3] Setting AIF_PIPELINE_SAMPLES_ROOT...
  D:\projects\aif-pipeline-samples
[3/3] Running uv sync (venv + all dependencies)...
  ...
  Installed N packages in Xs
  Verifying CLI...
  aif-pipeline, version X.Y.Z

=== Setup Complete ===
```

If the script completes successfully, skip ahead to [Verify](#verify-the-installation).

:::{tip}
If you encounter `UnauthorizedAccess` on Windows, you need to allow PowerShell scripts first - see the [Prerequisites](#prerequisites) section at the top of this page.
:::

#### Option B: Manual Steps

Use this if the automated script does not work in your environment (for example, restricted network access that blocks the `uv` installer).

**Step 2a: Install uv**

[uv](https://docs.astral.sh/uv/) is a fast Python package manager that handles virtual environment creation and dependency installation.

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```
::::

::::{tab-item} Linux
:sync: linux
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```
::::

:::::

Verify:

```bash
uv --version
```

:::{note}
These commands pipe the uv installer script directly into the shell. If you prefer
to inspect the script before running it, download it first:

- **Windows:** `irm https://astral.sh/uv/install.ps1 -OutFile uv-install.ps1`, review it, then run `.\uv-install.ps1`
- **Linux:** `curl -LsSf https://astral.sh/uv/install.sh -o uv-install.sh`, review it, then run `sh uv-install.sh`

uv is open source: [github.com/astral-sh/uv](https://github.com/astral-sh/uv)
:::

**Step 2b: Set Environment Variable**

The `AIF_PIPELINE_SAMPLES_ROOT` environment variable points to the repository root. It enables:

1. **Dynamic preset discovery** - [Scene Optimizer](https://docs.omniverse.nvidia.com/extensions/latest/ext_scene-optimizer.html) Python processors can find and run {doc}`presets </reference/scene-optimizer-presets>` without hardcoded paths.
2. **External Python modules** - Scene Optimizer Python processors can load shared code from a library folder (for example, `so/generic/lib/`).

:::::{tab-set}

::::{tab-item} Windows
:sync: win
```powershell
[System.Environment]::SetEnvironmentVariable('AIF_PIPELINE_SAMPLES_ROOT', $PWD.Path, 'User')
```

Set it for the current session as well:

```powershell
$env:AIF_PIPELINE_SAMPLES_ROOT = $PWD.Path
```

Verify:

```powershell
echo $env:AIF_PIPELINE_SAMPLES_ROOT
```

The output should show your repo root (for example, `D:\projects\aif-pipeline-samples`). If it is blank, close and reopen your terminal.
::::

::::{tab-item} Linux
:sync: linux
Add to `~/.bashrc` or `~/.zshrc`:

```bash
export AIF_PIPELINE_SAMPLES_ROOT="$(pwd)"
```

Reload:

```bash
source ~/.bashrc
```

Verify:

```bash
echo $AIF_PIPELINE_SAMPLES_ROOT
```

The output should show your repo root (for example, `/home/user/projects/aif-pipeline-samples`).
::::

:::::

:::{tip}
The repository can live anywhere on your system. As long as `AIF_PIPELINE_SAMPLES_ROOT` points to the correct root, commands will work regardless of the install location.
:::

**Step 2c: Install Dependencies**

Run `uv sync` from the repo root. This single command:

- Creates a `.venv/` virtual environment with a compatible Python version
- Installs the CLI in editable mode (from `cli/`)
- Installs Asset Processor dependencies (Flask and others)
- Installs the asset validators (from `oav/`)
- Generates a `uv.lock` lockfile for reproducible builds

```bash
uv sync
```

You should see `uv` creating the virtual environment and installing packages. When it finishes, the last line reads something like `Installed N packages in Xs`. A `.venv/` directory now exists in the repo root.

### Verify the Installation

Whether you used Option A or Option B, verify that the CLI works:

:::::{tab-set}

::::{tab-item} Windows
:sync: win
Activate the virtual environment (not needed if you use `uv run` instead):

```powershell
.\.venv\Scripts\Activate.ps1
```
::::

::::{tab-item} Linux
:sync: linux
Activate the virtual environment (not needed if you use `uv run` instead):

```bash
source .venv/bin/activate
```
::::

:::::

```bash
aif-pipeline --version
```

```bash
aif-pipeline --help
```

You should see the CLI version number and a list of available commands.

:::{note}
Activate the virtual environment each time you open a new terminal. Alternatively, you can prefix any command with `uv run` to skip activation entirely - for example, `uv run aif-pipeline --help` or `uv run python asset_processor/server.py`. `uv run` automatically discovers and uses the workspace `.venv/` so you do not need to activate it first.
:::

:::{dropdown} External Script Library Pattern
:icon: code

Place reusable Python scripts in a library folder (such as `so/generic/lib/`). In your Scene Optimizer Python Script processor, use this pattern to load and execute them:

```python
import os

lib_path = os.path.join(os.environ["AIF_PIPELINE_SAMPLES_ROOT"], "so", "generic", "lib")
script_file = os.path.join(lib_path, "my_script.py")

exec(compile(open(script_file).read(), script_file, 'exec'))

process(stage)
```

**Why use `exec(compile(...))` instead of `import`?**

Python's import system caches modules in `sys.modules`. During development, if you edit your script and re-run the processor, the cached version runs instead of your updated code. The `exec(compile(...))` pattern:

- Reads the file fresh from disk every time
- Avoids all import caching issues
- Provides proper error tracebacks (using `compile()` with filename)
- Works reliably in Scene Optimizer's embedded Python environment

After your scripts are stable, you can switch to standard imports if preferred, but you need to restart Kit/USD Composer to pick up changes.
:::

:::{dropdown} Updating dependencies
:icon: sync

`uv sync` installs the versions pinned in `uv.lock` for reproducibility. To update a specific dependency to its latest release (for example, the Omni Asset Validator):

```bash
uv lock --upgrade-package omniverse-asset-validator
uv sync
```

To update all dependencies at once:

```bash
uv lock --upgrade
uv sync
```
:::

## What You Have Now

After completing this page you have:

- USD Composer (Kit) installed and built
- The `aif-pipeline-samples` repository cloned
- `AIF_PIPELINE_SAMPLES_ROOT` environment variable set
- A `.venv/` virtual environment with the CLI, Asset Processor dependencies, and validators installed
- `aif-pipeline --version` prints a version number

The CLI does not yet know where your Kit installation lives. The {doc}`quickstart` walks you through launching the Asset Processor, adding your Kit configuration, and running your first optimization.

## Next Steps

- {doc}`quickstart` - **Start here.** Launch the Asset Processor, configure Kit paths, build a preset, and optimize an asset.
- {doc}`/reference/cli` - Full CLI reference
- {doc}`/reference/scene-optimizer-presets` - Optimization presets
- {doc}`/workflows/metadata` - Metadata tools
