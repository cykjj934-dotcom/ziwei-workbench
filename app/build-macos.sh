#!/bin/zsh
set -eu
export PATH="$HOME/.cargo/bin:/opt/homebrew/bin:/opt/homebrew/sbin:$PATH"
cd -- "${0:A:h:h}"
python_bin=${ZIWEI_BUILD_PYTHON:-"$PWD/.venv/bin/python"}
output=${1:-"$PWD/macos-build"}
mkdir -p "$output"

# 0. 编译 Apple Silicon 多核原生 Rust 一生全量因果引擎 (crates/ziwei-core)
cargo build --release --manifest-path "$PWD/crates/ziwei-core/Cargo.toml"
mkdir -p "$PWD/ziwei_e/bin"
cp -f "$PWD/crates/ziwei-core/target/release/libziwei_rust_core.dylib" "$PWD/ziwei_e/bin/libziwei_rust_core.dylib"

# 1. 编译 Apple Silicon 原生 WebKit 桌面窗口壳程序 ZiweiDesktopUI
/usr/bin/swiftc -O -target arm64-apple-macos13.0 \
  -framework Cocoa -framework WebKit \
  "$PWD/app/ZiweiWindow.swift" -o "$PWD/app/ZiweiDesktopUI"

# 2. 使用 PyInstaller 构建独立离线 .app 包（内嵌 libziwei_rust_core.dylib）
"$python_bin" -m PyInstaller --clean --noconfirm --windowed --onedir \
  --osx-bundle-identifier local.ziwei.workbench \
  --name '紫微飞星工作台' --paths . \
  --hidden-import ziwei_e.liang.service \
  --hidden-import ziwei_e.rust_bridge \
  --hidden-import ziwei_e.mcp_server \
  --add-binary "$PWD/ziwei_e/bin/libziwei_rust_core.dylib:ziwei_e/bin" \
  --add-data "$PWD/ziwei_e/web:ziwei_e/web" \
  --add-data "$PWD/ziwei_e/data:ziwei_e/data" \
  --distpath "$output" --workpath "$output/work" --specpath "$output" app/launcher.py

bundle="$output/紫微飞星工作台.app"
cp -f "$PWD/app/ZiweiDesktopUI" "$bundle/Contents/MacOS/ZiweiDesktopUI"
chmod 755 "$bundle/Contents/MacOS/ZiweiDesktopUI"

version=$("$python_bin" -c 'from ziwei_e.constants import ENGINE_VERSION; print(ENGINE_VERSION)')
/usr/bin/plutil -replace CFBundleShortVersionString -string "$version" "$bundle/Contents/Info.plist"
/usr/bin/plutil -replace CFBundleVersion -string "$version" "$bundle/Contents/Info.plist"
/usr/bin/plutil -replace NSHighResolutionCapable -bool true "$bundle/Contents/Info.plist"

# 3. 逐个对内嵌动态库、原生窗口程序及整包执行 Apple Silicon 代码签名与严格校验
find "$bundle" -name "libziwei_rust_core.dylib" -exec /usr/bin/codesign --force --sign - {} \;
/usr/bin/codesign --force --sign - "$bundle/Contents/MacOS/ZiweiDesktopUI"
/usr/bin/codesign --force --deep --sign - "$bundle"
/usr/bin/codesign --verify --deep --strict "$bundle"
echo "BUILD_OK: $bundle (v$version)"
