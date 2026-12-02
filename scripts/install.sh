#!/bin/zsh
# 紫微飞星工作台 v1.0.0 一键本地离线安装脚本（Apple Silicon macOS · Python 3.13 离线轮子库）
set -eu
cd -- "${0:A:h:h}"

if [[ -z "${PYTHON_BIN:-}" ]]; then
  if command -v python3.13 >/dev/null 2>&1; then
    PYTHON_BIN=$(command -v python3.13)
  else
    PYTHON_BIN=$(command -v python3)
  fi
fi

VENV_DIR=${VENV_DIR:-"$PWD/.venv"}

if [[ ! -d "$VENV_DIR" ]]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

"$VENV_DIR/bin/pip" install --no-index --find-links "$PWD/vendor" --upgrade setuptools
"$VENV_DIR/bin/pip" install --no-index --find-links "$PWD/vendor" --no-build-isolation ".[test,build]"
echo "INSTALL_OK: $VENV_DIR/bin/ziwei ($("$VENV_DIR/bin/python" --version))"
