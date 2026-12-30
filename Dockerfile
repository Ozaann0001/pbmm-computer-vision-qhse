FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY src ./src
# EXTRAS diisi "postgres,rfdetr" atau "postgres,yolo" untuk container kamera, lihat docker-compose.yml.
ARG EXTRAS=postgres
RUN pip install --no-cache-dir -c requirements.lock ".[$EXTRAS]"
# Paket deteksi membawa opencv-python yang butuh library layar. Server memakai versi headless.
RUN if pip show opencv-python >/dev/null 2>&1; then \
      pip uninstall -y opencv-python opencv-python-headless && pip install --no-cache-dir -c requirements.lock opencv-python-headless; fi
COPY configs ./configs
RUN useradd --uid 10001 pbmm && mkdir -p storage models && chown pbmm storage
USER pbmm
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["uvicorn", "pbmm.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
