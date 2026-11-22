# Antigravity 2.0 (Hub) — Guia Canônico de Atualização no Ubuntu 24.04 ARM64 (Oracle OCI)

**Data:** 2026-11-22  
**Status:** CANÔNICO E HOMOLOGADO  
**Automação:** Landscape Control Plane (`omni::antigravity-hub-install`), CLI nativo (`agy update`), APT repository (`antigravity-auto-updater-dev`).  

---

## 1. Arquitetura do Ecossistema Antigravity

No Ubuntu 24.04 LTS (Noble Numbat) ARM64 na Oracle Cloud (OCI) e em toda a frota ATIUS, o ecossistema Antigravity é segregado em três camadas independentes:

| Camada | Binário no PATH | Local Real de Instalação | Origem / Pacote | Versão Atual / Homologada |
|---|---|---|---|---|
| **Antigravity 2.0 (Hub)** | `/usr/local/bin/antigravity` | `/opt/antigravity-hub/<version>/` | Tarball oficial Google GCS (`Antigravity.tar.gz`) | **2.34.0-5887025308631040** |
| **Antigravity IDE (VS Code Fork)** | `/usr/bin/antigravity-ide` | `/usr/share/antigravity/` | Repositório APT (`antigravity-auto-updater-dev`) | **1.23.2-1776332230** |
| **Antigravity CLI (agy)** | `/home/ubuntu/.local/bin/agy` | Standalone ELF Go (`~/.local/bin/agy`) | Google Cloud Run auto-updater CLI | **1.5.14** |

---

## 2. APIs Oficiais de Descoberta de Versões (Google Cloud Run)

Ambas as camadas Desktop Hub e Terminal CLI possuem backends oficiais dedicados para consulta de releases e rolling updates:

### 2.1 Antigravity Hub Auto-Updater API
- **Endpoint de Releases:**  
  `https://antigravity-hub-auto-updater-974169037036.us-central1.run.app/releases`
- **Comando de consulta da versão mais recente:**
  ```bash
  curl -sSL "https://antigravity-hub-auto-updater-974169037036.us-central1.run.app/releases" | jq -r '.[0] | "\(.version)-\(.execution_id)"'
  # Retorno: 2.34.0-5887025308631040
  ```

### 2.2 Antigravity CLI Auto-Updater API
- **Endpoint de Releases:**  
  `https://antigravity-cli-auto-updater-974169037036.us-central1.run.app/releases`
- **Status do Serviço:**
  ```bash
  curl -sSL "https://antigravity-cli-auto-updater-974169037036.us-central1.run.app/"
  # Retorno: Antigravity CLI auto updater is running! Stable Version: 1.5.14. Rolled out to 100%
  ```

---

## 3. Padrão de URLs dos Tarballs Oficiais no Google Cloud Storage

Os pacotes distribuídos seguem o padrão determinístico de versionamento `${version}-${execution_id}`:

- **ARM64 (aarch64 - OCI Ubuntu):**  
  `https://storage.googleapis.com/antigravity-public/antigravity-hub/${VERSION}/linux-arm/Antigravity.tar.gz`
- **x86_64 (amd64):**  
  `https://storage.googleapis.com/antigravity-public/antigravity-hub/${VERSION}/linux-x64/Antigravity.tar.gz`

Exemplo para a versão estável atual **2.34.0**:
```text
https://storage.googleapis.com/antigravity-public/antigravity-hub/2.34.0-5887025308631040/linux-arm/Antigravity.tar.gz
```

---

## 4. Procedimentos de Atualização

### 4.1 Método A: Atualização Simultânea em Toda a Frota via Landscape (Recomendado)

O script `antigravity-hub-install.sh` no repositório `omni-srv-admin` (versão 1.1.0) detecta automaticamente a versão mais recente via API e aplica a atualização de forma idempotente em todos os hosts (`atius-srv-1`, `atius-srv-2`, `atius-srv-3`, `atius-srv-4`, `horistic-srv`).

1. **Sincronizar o script no Landscape:**
   ```bash
   cd /home/ubuntu/GitHub/omni-srv-admin
   omni landscape scripts push antigravity-hub-install --yes
   ```

2. **Executar a atualização fleet-wide:**
   ```bash
   omni landscape run antigravity-hub-install --hosts all --wait --yes
   ```

3. **(Opcional) Forçar uma versão específica:**
   Basta definir `TARGET_VERSION="2.34.0-5887025308631040"` no ambiente de execução.

---

### 4.2 Método B: Atualização Manual Passo a Passo no Host Local (Ubuntu 24.04 ARM64)

Caso deseje atualizar manualmente um nó isolado sem utilizar o Landscape:

```bash
#!/bin/bash
set -euo pipefail

# 1. Obter a versão mais recente
LATEST_API_URL="https://antigravity-hub-auto-updater-974169037036.us-central1.run.app/releases"
VERSION=$(curl -fsSL --max-time 5 "${LATEST_API_URL}" | jq -r '.[0] | "\(.version)-\(.execution_id)"')
echo "Versão alvo: ${VERSION}"

ARCH="$(uname -m)"
case "${ARCH}" in
  aarch64|arm64) TARBALL_URL="https://storage.googleapis.com/antigravity-public/antigravity-hub/${VERSION}/linux-arm/Antigravity.tar.gz"; EXTRACT_DIR="Antigravity-arm64" ;;
  x86_64)        TARBALL_URL="https://storage.googleapis.com/antigravity-public/antigravity-hub/${VERSION}/linux-x64/Antigravity.tar.gz"; EXTRACT_DIR="Antigravity" ;;
  *) echo "Arquitetura não suportada: ${ARCH}"; exit 1 ;;
esac

INSTALL_BASE="/opt/antigravity-hub"
INSTALL_DIR="${INSTALL_BASE}/${VERSION}"
SYMLINK="/usr/local/bin/antigravity"
TMP_DIR=$(mktemp -d /tmp/antigravity-update.XXXXXX)

# 2. Download do tarball oficial
echo "Baixando ${TARBALL_URL}..."
curl -fsSL --retry 3 -o "${TMP_DIR}/Antigravity.tar.gz" "${TARBALL_URL}"

# 3. Extração e instalação
echo "Extraindo..."
tar -xzf "${TMP_DIR}/Antigravity.tar.gz" -C "${TMP_DIR}/"
sudo mkdir -p "${INSTALL_DIR}"
sudo cp -r "${TMP_DIR}/${EXTRACT_DIR}/." "${INSTALL_DIR}/"

# 4. Ajuste de permissões e SUID Sandbox
sudo chown -R root:root "${INSTALL_DIR}"
sudo chmod -R a+rX "${INSTALL_DIR}"
sudo chmod +x "${INSTALL_DIR}/antigravity"
[ -f "${INSTALL_DIR}/chrome_crashpad_handler" ] && sudo chmod +x "${INSTALL_DIR}/chrome_crashpad_handler"
if [ -f "${INSTALL_DIR}/chrome-sandbox" ]; then
  sudo chown root:root "${INSTALL_DIR}/chrome-sandbox"
  sudo chmod 4755 "${INSTALL_DIR}/chrome-sandbox"
fi

# 5. Flip atômico do symlink no PATH
sudo ln -sfn "${INSTALL_DIR}/antigravity" "${SYMLINK}"
echo "Symlink atualizado: ${SYMLINK} -> $(readlink ${SYMLINK})"

# 6. Gravar metadados de versão
echo "${VERSION}" | sudo tee "${INSTALL_DIR}/.version" >/dev/null
date -u '+%Y-%m-%dT%H:%M:%SZ' | sudo tee "${INSTALL_DIR}/.installed-at" >/dev/null

# 7. Limpeza do temporário
rm -rf "${TMP_DIR}"

# 8. Remover versões antigas (opcional, mantendo apenas a atual)
for old_dir in "${INSTALL_BASE}"/*/; do
  old_ver="$(basename "${old_dir}")"
  if [ "${old_ver}" != "${VERSION}" ] && [ -d "${old_dir}" ]; then
    echo "Removendo versão anterior: ${old_ver}"
    sudo rm -rf "${old_dir}"
  fi
done

echo "=== Atualização concluída com sucesso para Antigravity Hub ${VERSION} ==="
```

---

### 4.3 Atualização das Demais Camadas do Ecossistema

#### Atualização do Antigravity CLI (`agy`):
O CLI possui rotina de auto-atualização embutida que consulta diretamente o backend:
```bash
agy update
```
Validação:
```bash
agy --version
# Output esperado: 1.5.14
```

#### Atualização da IDE Clássica (`antigravity-ide`):
A IDE é distribuída via repositório APT oficial da Google Cloud:
```bash
sudo apt update
sudo apt install --only-upgrade antigravity
```
Validação:
```bash
dpkg -l | grep antigravity
antigravity-ide --version
```

---

## 5. Validação Pós-Atualização

1. **Checar versão do binário no PATH:**
   ```bash
   readlink -f /usr/local/bin/antigravity
   # Deve apontar para: /opt/antigravity-hub/2.34.0-5887025308631040/antigravity
   ```

2. **Checar inicialização headless (sem quebrar display XRDP):**
   ```bash
   xvfb-run -a /usr/local/bin/antigravity --no-sandbox
   ```
   Evidência esperada no log:
   ```text
   Starting app (v2.34.0) with dynamic port…
   Host bridge server listening on http://127.0.0.1:...
   ```

3. **Verificar atalhos e permissões de desktop:**
   ```bash
   ls -la /usr/share/applications/antigravity-hub.desktop
   cat /usr/share/applications/antigravity-hub.desktop | grep Exec
   # Exec=/usr/local/bin/antigravity --no-sandbox %U
   ```
