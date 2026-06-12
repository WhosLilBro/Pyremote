#!/usr/bin/env bash
# build_linux.sh — сборка PyRemote для Linux через PyInstaller
# Запускать из папки pyremote/ (там где run_server.py и run_client.py)
#
# Требования (Debian/Ubuntu/Astra Linux):
#   sudo apt-get install python3 python3-pip python3-tk python3-xlib
#
# Если нужный Python не в PATH, передайте путь явно:
#   PYREMOTE_PYTHON=/usr/local/bin/python3.7 ./build_linux.sh

set -e

echo "=============================="
echo " PyRemote — сборка для Linux"
echo "=============================="

# --- Выбор интерпретатора (>= 3.7) ---
find_python() {
    for candidate in \
        "${PYREMOTE_PYTHON}" \
        python3.14 python3.13 python3.12 python3.11 python3.10 \
        python3.9 python3.8 python3.7 python3
    do
        [ -z "$candidate" ] && continue
        if command -v "$candidate" &>/dev/null; then
            ok=$("$candidate" -c \
                "import sys; print('ok' if sys.version_info >= (3,7) else 'no')" 2>/dev/null)
            if [ "$ok" = "ok" ]; then
                echo "$candidate"
                return 0
            fi
        fi
    done
    return 1
}

PYTHON=$(find_python) || {
    echo "[ERROR] Python 3.7+ не найден."
    echo "  Задайте путь вручную:"
    echo "    PYREMOTE_PYTHON=/usr/local/bin/python3.7 ./build_linux.sh"
    exit 1
}

echo "[INFO] Используем: $PYTHON ($($PYTHON --version))"

# --- Определяем версию Python для подбора версий пакетов ---
PY_MINOR=$($PYTHON -c "import sys; print(sys.version_info.minor)")

# --- Проверка tkinter ---
$PYTHON -c "import tkinter" 2>/dev/null || {
    echo "[ERROR] tkinter не найден для $PYTHON"
    echo "  Установите: sudo apt-get install python3-tk"
    exit 1
}

# --- Выбор версий пакетов совместимых с Python версией ---
# mss: 9.x требует Python>=3.9, 8.x требует Python>=3.8, 7.x работает на 3.7
# Pillow: 10.x требует Python>=3.8, 9.x работает на 3.7
if [ "$PY_MINOR" -ge 9 ]; then
    MSS_VER="mss>=9.0.0"
    PILLOW_VER="Pillow>=10.0.0"
elif [ "$PY_MINOR" -ge 8 ]; then
    MSS_VER="mss>=8.0.0,<9.0.0"
    PILLOW_VER="Pillow>=10.0.0"
else
    # Python 3.7 — ставим последние совместимые версии
    MSS_VER="mss>=7.0.0,<8.0.0"
    PILLOW_VER="Pillow>=9.0.0,<10.0.0"
fi

echo "[INFO] Версии пакетов для Python 3.$PY_MINOR:"
echo "       $MSS_VER  |  $PILLOW_VER"

# --- Установка зависимостей ---
echo ""
echo "[1/3] Установка зависимостей..."

install_pip() {
    $PYTHON -m pip install --break-system-packages "$@" 2>/dev/null \
        || $PYTHON -m pip install "$@"
}

install_pip --upgrade pip --quiet 2>/dev/null || true
install_pip \
    "pyinstaller" \
    "$MSS_VER" \
    "$PILLOW_VER" \
    "pyautogui>=0.9.54" \
    "cryptography>=3.0"

# --- Предупреждение о xlib ---
$PYTHON -c "import Xlib" 2>/dev/null || {
    echo ""
    echo "[WARN] python3-xlib не найден — серверная часть не сможет"
    echo "       управлять мышью и клавиатурой на Linux."
    echo "  Установите: sudo apt-get install python3-xlib"
    echo "         или: $PYTHON -m pip install python3-xlib"
    echo ""
}

# --- Сборка ---
echo ""
echo "[2/3] Сборка PyRemote_Server..."
$PYTHON -m PyInstaller build_server.spec --noconfirm

echo ""
echo "[3/3] Сборка PyRemote_Client..."
$PYTHON -m PyInstaller build_client.spec --noconfirm

chmod +x dist/PyRemote_Server/PyRemote_Server 2>/dev/null || true
chmod +x dist/PyRemote_Client/PyRemote_Client 2>/dev/null || true

echo ""
echo "=============================="
echo " Готово!"
echo " Запуск:"
echo "   ./dist/PyRemote_Server/PyRemote_Server"
echo "   ./dist/PyRemote_Client/PyRemote_Client"
echo ""
echo " Для переноса на другой ПК:"
echo "   tar -czf PyRemote_Server_linux.tar.gz -C dist PyRemote_Server"
echo "   tar -czf PyRemote_Client_linux.tar.gz -C dist PyRemote_Client"
echo "=============================="
