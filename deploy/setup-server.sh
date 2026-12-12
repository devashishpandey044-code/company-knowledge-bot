#!/usr/bin/env bash
# One-time setup of a fresh Ubuntu 24.04 server for Cairn.
# Copy it to the server, then run:  sudo bash setup-server.sh
# Safe to run again: every step checks whether it's already done.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "Run this with sudo:  sudo bash setup-server.sh" >&2
  exit 1
fi
DEPLOY_USER="${SUDO_USER:-azureuser}"

echo "==> 1/5 Swap space (2 GB)"
# The server has 1 GB of memory; the AI libraries need ~700 MB. Swap is disk space used as
# overflow, so a busy moment slows down instead of crashing.
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi
echo "vm.swappiness=20" > /etc/sysctl.d/99-cairn.conf # prefer RAM, use swap for idle memory
sysctl --quiet --system

echo "==> 2/5 Docker (from Docker's official repository)"
if ! command -v docker > /dev/null; then
  apt-get update
  apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  # shellcheck disable=SC1091  # a system file, read at run time
  codename="$(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")"
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${codename} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi

echo "==> 3/5 Docker log limits (so logs can't fill the disk)"
cat > /etc/docker/daemon.json << 'JSON'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
JSON
systemctl enable docker > /dev/null
systemctl restart docker
usermod -aG docker "$DEPLOY_USER" # lets the deploy user run docker without sudo

echo "==> 4/5 Automatic security updates"
apt-get install -y unattended-upgrades > /dev/null
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "==> 5/5 App folder /opt/cairn"
install -d -m 750 -o "$DEPLOY_USER" -g "$DEPLOY_USER" /opt/cairn

echo
echo "Done. Log out and back in (so the docker group applies), then create /opt/cairn/.env"
echo "as described in docs/deployment.md."
