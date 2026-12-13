#!/usr/bin/env bash
# IndieTrust — Script de instalación en EC2 (Amazon Linux 2023)
# Ejecutar como: sudo bash install.sh
# El repositorio debe estar clonado en /home/ec2-user/indietrust

set -euo pipefail

APP_DIR=/home/ec2-user/indietrust
SERVICE_FILE=$APP_DIR/indietrust.service
SYSTEMD_DIR=/etc/systemd/system

echo "==> [1/5] Instalando dependencias del sistema..."
dnf install -y python3 python3-pip git 2>&1 | tail -3

echo "==> [2/5] Creando entorno virtual e instalando dependencias Python..."
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install -q --upgrade pip
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"

echo "==> [3/5] Configurando servicio systemd..."
cp "$SERVICE_FILE" "$SYSTEMD_DIR/indietrust.service"
systemctl daemon-reload
systemctl enable indietrust
systemctl start indietrust

echo "==> [4/5] Verificando estado del servicio..."
sleep 3
systemctl status indietrust --no-pager

echo "==> [5/5] Abriendo puerto 8501 en firewall local (si aplica)..."
if command -v firewall-cmd &>/dev/null; then
    firewall-cmd --permanent --add-port=8501/tcp
    firewall-cmd --reload
fi

echo ""
echo "✅ IndieTrust instalado. Accede en: http://$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4):8501"
echo "   Logs: journalctl -u indietrust -f"
