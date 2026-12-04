#!/usr/bin/env bash
# install-cgroups-oomd-zram.sh — Proportional Cgroups v2 Load Balancer + systemd-oomd + Native zram (ATIUS Fleet)
set -euo pipefail

echo "=== [1/4] Configuring and enabling Native zram Swap (zstd, 25% RAM, prio 100) ==="
sudo tee /usr/local/sbin/omni-zram-init.sh >/dev/null <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
if swapon --show=NAME --noheadings | grep -q '/dev/zram0'; then
    echo "zram0 already active"
    exit 0
fi
modprobe zram
MEM_KB=$(awk '/MemTotal/ {print $2}' /proc/meminfo)
ZRAM_KB=$((MEM_KB / 4))
zramctl /dev/zram0 --size "${ZRAM_KB}K" --algorithm zstd 2>/dev/null || zramctl /dev/zram0 --size "${ZRAM_KB}K"
mkswap /dev/zram0 >/dev/null
swapon -p 100 /dev/zram0
EOF
sudo chmod +x /usr/local/sbin/omni-zram-init.sh

sudo tee /etc/systemd/system/omni-zram.service >/dev/null <<'EOF'
[Unit]
Description=Omni Native ZRAM Compressed Swap Setup (25% RAM, zstd, priority 100)
After=local-fs.target

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/omni-zram-init.sh
RemainAfterExit=yes

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now omni-zram.service

echo "=== [2/4] Installing and enabling systemd-oomd ==="
export DEBIAN_FRONTEND=noninteractive
if ! dpkg -s systemd-oomd >/dev/null 2>&1; then
    # Wait or clear stuck background unattended apt-get -d dist-upgrade if holding lock due to dead apt proxy
    if pgrep -f 'apt-get.*-d dist-upgrade' >/dev/null 2>&1; then
        sudo pkill -f 'apt-get.*-d dist-upgrade' || true
        sleep 1
    fi
    sudo apt-get install -y --no-install-recommends \
        -o DPkg::Lock::Timeout=30 \
        -o Acquire::http::Proxy=DIRECT \
        -o Acquire::https::Proxy=DIRECT \
        systemd-oomd || true
fi

sudo mkdir -p /etc/systemd/oomd.conf.d
sudo tee /etc/systemd/oomd.conf.d/omni-oomd.conf >/dev/null <<'EOF'
[OOM]
SwapUsedLimit=90%
DefaultMemoryPressureLimit=80%
DefaultMemoryPressureDurationSec=20s
EOF

sudo systemctl enable --now systemd-oomd.service || true

echo "=== [3/4] Installing Proportional Cgroups v2 Slices (system & user) ==="
sudo tee /etc/systemd/system/system-critical.slice >/dev/null <<'EOF'
[Unit]
Description=Omni System Critical Services Slice (High Priority)
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=1000
IOWeight=1000
ManagedOOMMemoryPressure=auto
EOF

sudo tee /etc/systemd/system/agents-runtime.slice >/dev/null <<'EOF'
[Unit]
Description=Omni AI Agents & Interactive Runtime Slice (Medium-High Priority)
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=300
IOWeight=300
ManagedOOMMemoryPressure=auto
EOF

sudo tee /etc/systemd/system/heavy-builds.slice >/dev/null <<'EOF'
[Unit]
Description=Omni Heavy Builds & Batch Workloads Slice (Low Priority + OOM Managed)
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=20
IOWeight=20
ManagedOOMMemoryPressure=kill
ManagedOOMMemoryPressureLimit=80%
EOF

sudo systemctl daemon-reload
sudo systemctl start system-critical.slice agents-runtime.slice heavy-builds.slice

USER_SYSTEMD_DIR="${HOME}/.config/systemd/user"
mkdir -p "${USER_SYSTEMD_DIR}"

cat > "${USER_SYSTEMD_DIR}/system-critical.slice" <<'EOF'
[Unit]
Description=User System Critical Slice
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=1000
IOWeight=1000
EOF

cat > "${USER_SYSTEMD_DIR}/agents-runtime.slice" <<'EOF'
[Unit]
Description=User AI Agents Runtime Slice
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=300
IOWeight=300
EOF

cat > "${USER_SYSTEMD_DIR}/omni-interactive.slice" <<'EOF'
[Unit]
Description=Omni Interactive & MCP Runtime Slice
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=300
IOWeight=300
MemoryHigh=4G
MemoryMax=6G
TasksMax=4096
EOF

cat > "${USER_SYSTEMD_DIR}/omni-transfers.slice" <<'EOF'
[Unit]
Description=Omni Transfers & Sync Slice
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=100
IOWeight=100
MemoryHigh=1G
MemoryMax=2G
TasksMax=2048
EOF

cat > "${USER_SYSTEMD_DIR}/heavy-builds.slice" <<'EOF'
[Unit]
Description=User Heavy Builds Slice (Proportional Low Weight)
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=20
IOWeight=20
ManagedOOMMemoryPressure=kill
ManagedOOMMemoryPressureLimit=80%
EOF

cat > "${USER_SYSTEMD_DIR}/omni-builds.slice" <<'EOF'
[Unit]
Description=Omni Controlled Builds Slice (Proportional Weight=20, Quota=80%, OOM-Managed)
Before=slices.target

[Slice]
CPUAccounting=yes
MemoryAccounting=yes
IOAccounting=yes
CPUWeight=20
IOWeight=20
CPUQuota=80%
MemoryHigh=6G
MemoryMax=8G
TasksMax=8192
ManagedOOMMemoryPressure=kill
ManagedOOMMemoryPressureLimit=80%
EOF

export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=${XDG_RUNTIME_DIR}/bus"
systemctl --user daemon-reload
systemctl --user start system-critical.slice agents-runtime.slice omni-interactive.slice omni-transfers.slice heavy-builds.slice omni-builds.slice

echo "=== [4/4] VERIFICATION ==="
echo "systemd-oomd: $(systemctl is-active systemd-oomd.service)"
echo "omni-zram:    $(systemctl is-active omni-zram.service)"
swapon --show
systemctl list-units 'system-critical.slice' 'agents-runtime.slice' 'heavy-builds.slice' --no-pager
systemctl --user list-units 'system-critical.slice' 'agents-runtime.slice' 'heavy-builds.slice' 'omni-*.slice' --no-pager
