#!/bin/bash
set -euo pipefail
dnf update -y
dnf install -y git python3.12 python3.12-pip
mkdir -p /opt/meridian
cd /opt/meridian
# Replace with your clone URL after the repository is public.
if [ ! -f requirements.txt ]; then
  echo "Clone the meridian repo into /opt/meridian, then enable the systemd unit."
fi
python3.12 -m venv /opt/meridian/.venv || true
if [ -f /opt/meridian/requirements.txt ]; then
  /opt/meridian/.venv/bin/pip install -r /opt/meridian/requirements.txt
  cp /opt/meridian/deploy/meridian.service /etc/systemd/system/meridian.service
  systemctl daemon-reload
  systemctl enable --now meridian
fi
