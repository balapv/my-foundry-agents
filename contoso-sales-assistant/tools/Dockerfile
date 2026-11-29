# Contoso Sales Operations API.
# The build context is a staging directory containing the contents of tools/ plus data/*.json and the
# opportunity evidence Markdown (evidence/<OPP-ID>/*.md).
# scripts/deploy_tools.py prepares it. To build locally with Docker instead:
#   python scripts/deploy_tools.py --stage-only .deploy/tools
#   docker build -t contoso-sales-tools .deploy/tools
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SALES_DATA_DIR=/app/data \
    SALES_EVIDENCE_DIRS=/app/evidence

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --progress-bar off -r requirements.txt
COPY . .

EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
