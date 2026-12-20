#!/usr/bin/env bash
set -u
echo ">>> [1/5] SSH"
mkdir -p /root/.ssh /run/sshd
if [ -n "${PUBLIC_KEY:-}" ]; then
  echo "$PUBLIC_KEY" >> /root/.ssh/authorized_keys
  chmod 700 /root/.ssh; chmod 600 /root/.ssh/authorized_keys
fi
/usr/sbin/sshd || true
echo ">>> [2/5] Configuring rclone for R2"
mkdir -p /root/.config/rclone
cat > /root/.config/rclone/rclone.conf <<EOF
[r2]
type = s3
provider = Cloudflare
access_key_id = ${R2_ACCESS_KEY:-}
secret_access_key = ${R2_SECRET_KEY:-}
endpoint = https://${R2_ACCOUNT_ID:-}.r2.cloudflarestorage.com
acl = private
no_check_bucket = true
EOF
cat > /etc/profile.d/r2env.sh <<ENV
export R2_ACCESS_KEY="${R2_ACCESS_KEY:-}"
export R2_SECRET_KEY="${R2_SECRET_KEY:-}"
export R2_ACCOUNT_ID="${R2_ACCOUNT_ID:-}"
export R2_BUCKET="${R2_BUCKET:-}"
ENV
chmod 600 /etc/profile.d/r2env.sh
install -m 0755 /app/getmodel.sh /usr/local/bin/getmodel 2>/dev/null || true
install -m 0755 /app/addmodel.sh /usr/local/bin/addmodel 2>/dev/null || true
echo ">>> [3/5] Studio"
mkdir -p /root/.court-studio /root/.iq-studio
if [ -x /opt/studio/venv/bin/python ]; then
  if [ -n "${R2_BUCKET:-}" ]; then
    rclone copyto "r2:${R2_BUCKET}/secrets/yt_cookies.txt" /root/yt_cookies.txt >/dev/null 2>&1 \
      && echo "    cookies: ok" || echo "    cookies: none"
  fi
  [ -f /root/yt_cookies.txt ] || touch /root/yt_cookies.txt
  (
    if [ -n "${COURT_LICENSE_KEY:-}" ]; then
      cd /root/court-studio && /opt/studio/venv/bin/python tools/license.py activate "$COURT_LICENSE_KEY" > /tmp/studio_boot.log 2>&1
    fi
    if [ -n "${INTERRO_LICENSE_KEY:-}" ]; then
      cd /root/interrogation-studio && /opt/studio/venv/bin/python tools/license.py activate "$INTERRO_LICENSE_KEY" >> /tmp/studio_boot.log 2>&1
    fi
    touch /root/.studio_ready
  ) &
fi
echo ">>> [4/5] Models"
if [ -n "${MODELS:-}" ]; then
  echo "    auto-loading: ${MODELS}"
  /app/getmodel.sh ${MODELS} || echo "    (some bundles failed)"
else
  echo "    booting empty (fast). Load one with:  getmodel <name>"
fi
echo ">>> [5/5] Starting ComfyUI on :8188"
cd /app/ComfyUI
exec python main.py --listen 0.0.0.0 --port 8188
