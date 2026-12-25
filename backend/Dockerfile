# Build from the project root, on a computer that has the trained weights:
#   docker build -f backend/Dockerfile -t neuroscandx-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# The CPU build of PyTorch is several gigabytes smaller than the default one.
COPY backend/requirements.txt backend/
RUN pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu \
    torch==2.16.0+cpu torchvision==0.29.1+cpu -r backend/requirements.txt

COPY backend backend
COPY models models
COPY scripts/create_admin.py scripts/
# Stop the build here if the weights are missing, not later on the server.
RUN test -f models/classifier/weights/best_model_robust.pt && test -f models/segmenter/weights/best_unet.pt

# The database file lives in data/, the only folder the app may write to.
RUN useradd --no-create-home app && mkdir data && chown app data
USER app

# Hosts such as Hugging Face and Render set PORT themselves.
ENV PORT=8000
EXPOSE 8000
HEALTHCHECK --start-period=60s CMD python -c \
    "import os, urllib.request as r; r.urlopen(f'http://localhost:{os.environ[\"PORT\"]}/health')"
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port $PORT"]
