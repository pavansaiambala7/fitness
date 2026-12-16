FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libpq-dev && rm -rf /var/lib/apt/lists/*

# Install the CPU-only PyTorch wheel first so sentence-transformers doesn't pull multi-GB CUDA builds.
# Keep this version in step with the torch that requirements.txt was resolved against.
ARG TORCH_VERSION=2.15.0
RUN pip install --no-cache-dir "torch==${TORCH_VERSION}" --index-url https://download.pytorch.org/whl/cpu

# requirements.txt is a full lock (every package pinned), so rebuilds install the same versions.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the embedding model into the image, so a container (re)start never has to download it.
ARG EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
ENV HF_HOME=/opt/huggingface
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${EMBEDDING_MODEL}', device='cpu')"
# The model is in the image now; don't call Hugging Face at runtime.
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

COPY alembic.ini .
COPY migrations/ ./migrations/
COPY app/ ./app/
COPY nginx.conf .
EXPOSE 8080
# Exactly one process: the outbox relay runs inside the API process, so several uvicorn
# workers would start several relays and publish duplicate events. Scale the worker instead.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*"]
