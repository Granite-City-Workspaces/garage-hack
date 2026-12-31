# The maker's own Reachy Mini software in its built-in simulation mode, with every recorded emotion and dance.
FROM mcr.microsoft.com/devcontainers/python:3.13@sha256:5bbf05ac5b550e812a3f7fb3c35c5e99131567f24fdb3e2d29525e5e1c6972a2
RUN apt-get update && apt-get install -y --no-install-recommends \
      libgirepository1.0-dev gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 gir1.2-gst-plugins-bad-1.0 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir reachy-mini==1.16.0
USER vscode
# Nothing is reported to the maker, and the moves are saved in the image so it starts without downloading.
ENV HF_HOME=/home/vscode/hf REACHY_MINI_TELEMETRY=0 HF_HUB_DISABLE_TELEMETRY=1
RUN python - <<'GET'
from pathlib import Path
from huggingface_hub import snapshot_download
for name, version in (("emotions", "1e0cb80386adcd85b79bebe2e1c4fa7959a1a3f6"), ("dances", "3564295e72d41c1271f46bf5540a3fcad9d5f669")):
    saved = Path(snapshot_download(f"pollen-robotics/reachy-mini-{name}-library", repo_type="dataset", revision=version))
    refs = saved.parent.parent / "refs"   # marks this version as the current one, so it is found offline
    refs.mkdir(exist_ok=True)
    (refs / "main").write_text(version)
GET
ENV HF_HUB_OFFLINE=1
CMD ["reachy-mini-daemon", "--mockup-sim", "--headless", "--no-media", "--no-wake-up-on-start", \
     "--dataset-update-interval", "0", "--fastapi-host", "127.0.0.1", "--log-level", "WARNING"]
