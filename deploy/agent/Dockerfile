FROM --platform=linux/arm64 python:3.13-slim

WORKDIR /app
COPY backend /app/backend
COPY sample-data /app/sample-data
RUN pip install --no-cache-dir /app/backend
ENV CLAIMPAW_DATA_DIR=/app/sample-data \
    CLAIMPAW_DOCUMENT_STORE=/tmp/claimpaw/documents \
    CLAIMPAW_WORKFLOW_STORE=/tmp/claimpaw/workflows \
    CLAIMPAW_RAG_INDEX=/tmp/claimpaw/rag
EXPOSE 8080
CMD ["uvicorn", "claimpaw.api.app:app", "--host", "0.0.0.0", "--port", "8080"]
