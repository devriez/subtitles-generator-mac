#!/bin/zsh
set -euo pipefail

BUILD_DIR="build-swift"
APP_DIR="dist/Subtitle Generator.app"

MIN_MACOS=$(/usr/libexec/PlistBuddy -c 'Print :LSMinimumSystemVersion' macos/Info.plist)
mkdir -p "$BUILD_DIR" "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"
swiftc -target "$(uname -m)-apple-macosx${MIN_MACOS}" \
    -module-cache-path "$BUILD_DIR/cache" \
    -parse-as-library -framework SwiftUI -framework AppKit \
    macos/CapCutSubtitleFormatter.swift -o "$BUILD_DIR/Subtitle Generator"
mv "$BUILD_DIR/Subtitle Generator" "$APP_DIR/Contents/MacOS/Subtitle Generator"
cp macos/Info.plist "$APP_DIR/Contents/Info.plist"
cp assets/subtitle-generator-icon.png "$APP_DIR/Contents/Resources/subtitle-generator-icon.png"
codesign --force --deep --sign - "$APP_DIR"
codesign --verify --strict "$APP_DIR"
