# Example app image.
# - Base image pinned by digest (python:3.13-slim, linux multi-arch index).
#   Dependabot proposes digest updates weekly.
# - Debian security updates applied at build time.
# - pip (and setuptools/wheel if present) removed, along with the ensurepip
#   bundled wheels: the app uses only the standard library, and removing
#   them drops their vendored libraries from the image.
# - Runs as a fixed non-root UID; application files are owned by root and
#   are read-only for the runtime user.
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8080

# set -eu makes any failing command fail the build.
RUN set -eu; \
    apt-get update; \
    apt-get upgrade -y --no-install-recommends; \
    rm -rf /var/lib/apt/lists/*; \
    python -m pip uninstall --yes --disable-pip-version-check pip setuptools wheel; \
    rm -rf /usr/local/lib/python3.13/ensurepip/_bundled; \
    groupadd --system --gid 10001 app; \
    useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --chown=root:root --chmod=0444 app.py /app/app.py

USER 10001:10001
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]

CMD ["python", "/app/app.py"]
