#!/bin/zsh
set -euo pipefail

BUILD_DIR="build-swift"
APP_DIR="dist/Subtitle Generator.app"

rm -rf "$BUILD_DIR" "$APP_DIR" "dist/CapCut Subtitle Formatter.app"
mkdir -p "$BUILD_DIR" "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"
swiftc -parse-as-library -framework SwiftUI -framework AppKit macos/CapCutSubtitleFormatter.swift -o "$APP_DIR/Contents/MacOS/Subtitle Generator"
cp macos/Info.plist "$APP_DIR/Contents/Info.plist"
cp assets/subtitle-generator-icon.png "$APP_DIR/Contents/Resources/subtitle-generator-icon.png"
codesign --force --deep --sign - "$APP_DIR"
