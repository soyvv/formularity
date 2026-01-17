#!/usr/bin/env python3
"""
Build script for creating Formularity macOS app bundle.

Usage:
    uv run --extra build python build_macos.py
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).parent
SRC_DIR = PROJECT_ROOT / "src"
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build"
PACKAGES_DIR = PROJECT_ROOT / "packages"

APP_NAME = "Formularity"
MAIN_SCRIPT = SRC_DIR / "app_v2.py"


def get_nicegui_path():
    """Get the path to the nicegui package."""
    import nicegui
    return Path(nicegui.__file__).parent


def get_pywebview_path():
    """Get the path to the pywebview package."""
    import webview
    return Path(webview.__file__).parent


def clean():
    """Clean previous build artifacts."""
    print("Cleaning previous builds...")
    for path in [DIST_DIR, BUILD_DIR]:
        if path.exists():
            shutil.rmtree(path)

    spec_file = PROJECT_ROOT / f"{APP_NAME}.spec"
    if spec_file.exists():
        spec_file.unlink()


def build():
    """Build the macOS app bundle."""
    print(f"Building {APP_NAME} for macOS...")

    nicegui_path = get_nicegui_path()
    pywebview_path = get_pywebview_path()

    # Collect all static files from src/static
    static_dir = SRC_DIR / "static"
    datas = []

    if static_dir.exists():
        datas.append(f"{static_dir}:static")

    # Include nicegui's static files
    datas.append(f"{nicegui_path}:nicegui")

    # PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", APP_NAME,
        "--windowed",  # Create .app bundle (no terminal window)
        "--onedir",    # Create a directory bundle
        "--noconfirm", # Overwrite without asking

        # Hidden imports required by nicegui and pywebview
        "--hidden-import", "nicegui",
        "--hidden-import", "nicegui.elements",
        "--hidden-import", "nicegui.native",
        "--hidden-import", "webview",
        "--hidden-import", "uvicorn",
        "--hidden-import", "starlette",
        "--hidden-import", "fastapi",
        "--hidden-import", "httptools",
        "--hidden-import", "websockets",
        "--hidden-import", "watchfiles",
        "--hidden-import", "dataclasses_json",
        "--hidden-import", "engineio.async_drivers.threading",
        "--hidden-import", "socketio",

        # Collect all submodules
        "--collect-all", "nicegui",
        "--collect-all", "pywebview",
        "--collect-all", "uvicorn",
        "--collect-all", "starlette",
        "--collect-all", "fastapi",
        "--collect-all", "formularity_dag",

        # Hidden import for formularity_dag
        "--hidden-import", "formularity_dag",
        "--hidden-import", "formularity_dag.graph",
        "--hidden-import", "formularity_dag.nodes",
        "--hidden-import", "formularity_dag.placeholders",
        "--hidden-import", "formularity_dag.decorators",
        "--hidden-import", "formularity_dag.utils",

        # Add data files
        "--add-data", f"{SRC_DIR / 'module_manager.py'}:.",
        "--add-data", f"{SRC_DIR / 'persistence.py'}:.",
        "--add-data", f"{SRC_DIR / 'layout_store.py'}:.",
        "--add-data", f"{SRC_DIR / 'export.py'}:.",
    ]

    # Add static directory if it exists
    if static_dir.exists():
        cmd.extend(["--add-data", f"{static_dir}:static"])

    # Add sample formulas
    for sample in SRC_DIR.glob("sample*.py"):
        cmd.extend(["--add-data", f"{sample}:."])

    # macOS specific options
    cmd.extend([
        "--osx-bundle-identifier", "com.formularity.app",
        # "--icon", str(PROJECT_ROOT / "icon.icns"),  # Uncomment if you have an icon
    ])

    # Working directory and main script
    cmd.extend([
        "--workpath", str(BUILD_DIR),
        "--distpath", str(DIST_DIR),
        "--specpath", str(PROJECT_ROOT),
        str(MAIN_SCRIPT),
    ])

    print("Running PyInstaller...")
    print(" ".join(cmd))

    # Set PYTHONPATH to include src directory
    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC_DIR) + os.pathsep + env.get("PYTHONPATH", "")

    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT), env=env)

    if result.returncode != 0:
        print("Build failed!")
        sys.exit(1)

    app_path = DIST_DIR / f"{APP_NAME}.app"
    if app_path.exists():
        print(f"\nBuild successful!")
        print(f"App bundle created at: {app_path}")
        print(f"\nTo run the app:")
        print(f"  open {app_path}")
        print(f"\nTo create a DMG installer, you can use:")
        print(f"  hdiutil create -volname {APP_NAME} -srcfolder {app_path} -ov -format UDZO {DIST_DIR}/{APP_NAME}.dmg")
    else:
        print(f"Warning: App bundle not found at expected location: {app_path}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description=f"Build {APP_NAME} macOS app")
    parser.add_argument("--clean", action="store_true", help="Clean build artifacts only")
    parser.add_argument("--no-clean", action="store_true", help="Skip cleaning before build")
    args = parser.parse_args()

    if args.clean:
        clean()
        return

    if not args.no_clean:
        clean()

    build()


if __name__ == "__main__":
    main()
