FROM pytorch/pytorch:2.8.0-cuda12.6-cudnn9-devel
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    git curl unzip zstd ffmpeg openssh-server fontconfig \
    libx11-6 libgl1 libglib2.0-0 libegl1 libgles2 \
 && rm -rf /var/lib/apt/lists/*
# Microsoft core fonts (Arial, Arial Black, Impact, Georgia, Courier New) for Court Studio templates
RUN echo "ttf-mscorefonts-installer msttcorefonts/accepted-mscorefonts-eula select true" | debconf-set-selections \
 && apt-get update \
 && apt-get install -y --no-install-recommends ttf-mscorefonts-installer fonts-liberation \
 && fc-cache -f \
 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL https://downloads.rclone.org/rclone-current-linux-amd64.zip -o /tmp/rclone.zip \
 && unzip -o /tmp/rclone.zip -d /tmp >/dev/null \
 && rm -f /usr/bin/rclone \
 && cp /tmp/rclone-*/rclone /usr/local/bin/rclone \
 && chmod +x /usr/local/bin/rclone \
 && rm -rf /tmp/rclone.zip /tmp/rclone-* \
 && rclone version
# Deno (JS runtime for yt-dlp YouTube challenges)
RUN curl -fsSL https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip -o /tmp/deno.zip \
 && mkdir -p /opt/deno && unzip -o /tmp/deno.zip -d /opt/deno >/dev/null \
 && chmod +x /opt/deno/deno && ln -sf /opt/deno/deno /usr/local/bin/deno && rm /tmp/deno.zip \
 && /opt/deno/deno --version
RUN git clone --depth 1 https://github.com/comfyanonymous/ComfyUI /app/ComfyUI \
 && pip install --no-cache-dir -r /app/ComfyUI/requirements.txt \
 && pip install --no-cache-dir "huggingface_hub[cli]"
RUN python -c "import torch, comfy_kitchen; print('torch', torch.__version__, '| comfy_kitchen ok')"
# Studio environment (separate venv so it can never break ComfyUI's python packages)
RUN python -m venv /opt/studio/venv \
 && /opt/studio/venv/bin/pip install --no-cache-dir -U pip \
 && /opt/studio/venv/bin/pip install --no-cache-dir \
      yt-dlp faster-whisper edge-tts pillow numpy pyyaml \
      youtube-transcript-api trafilatura pypdf opencv-python-headless \
 && /opt/studio/venv/bin/python -c "import faster_whisper, edge_tts, yt_dlp, PIL, numpy, yaml, trafilatura, pypdf, cv2; print('studio deps ok')" \
 && ln -sf /opt/studio/venv/bin/python /usr/local/bin/studio-python
RUN git clone --depth 1 https://github.com/naveedpcworld-droid/court-studio.git /opt/studio/court-studio \
 && git clone --depth 1 https://github.com/jamopedia3-bit/interrogation-studio.git /opt/studio/interrogation-studio \
 && ln -sfn /opt/studio/court-studio /root/court-studio \
 && ln -sfn /opt/studio/interrogation-studio /root/interrogation-studio
COPY studio_patch.py /app/
RUN studio-python /app/studio_patch.py
COPY start.sh addmodel.sh getmodel.sh /app/
RUN chmod +x /app/start.sh /app/addmodel.sh /app/getmodel.sh
EXPOSE 8188 22
CMD ["/app/start.sh"]
