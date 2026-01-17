#!/bin/bash
# Build script for Formularity macOS app
#
# Usage:
#   ./build.sh          - Build the macOS app
#   ./build.sh clean    - Clean build artifacts
#   ./build.sh dmg      - Build and create DMG installer

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="Formularity"

case "${1:-build}" in
    clean)
        echo "Cleaning build artifacts..."
        rm -rf dist build "${APP_NAME}.spec"
        echo "Done."
        ;;

    build)
        echo "Installing build dependencies..."
        uv sync --extra build

        echo "Building macOS app..."
        uv run python build_macos.py
        ;;

    dmg)
        # First build the app
        $0 build

        if [ -d "dist/${APP_NAME}.app" ]; then
            echo "Creating DMG installer..."
            rm -f "dist/${APP_NAME}.dmg"
            hdiutil create \
                -volname "${APP_NAME}" \
                -srcfolder "dist/${APP_NAME}.app" \
                -ov \
                -format UDZO \
                "dist/${APP_NAME}.dmg"
            echo "DMG created at: dist/${APP_NAME}.dmg"
        else
            echo "Error: App bundle not found at dist/${APP_NAME}.app"
            exit 1
        fi
        ;;

    *)
        echo "Usage: $0 [build|clean|dmg]"
        echo "  build - Build the macOS app (default)"
        echo "  clean - Clean build artifacts"
        echo "  dmg   - Build and create DMG installer"
        exit 1
        ;;
esac
