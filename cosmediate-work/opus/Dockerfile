FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    COSMEDIATE_ENV=production \
    COSMEDIATE_DB=/data/cosmediate.db \
    COSMEDIATE_UPLOADS=/data/uploads
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY cosmediate ./cosmediate
COPY wsgi.py gunicorn.conf.py ./
RUN useradd --system --uid 1000 app && mkdir -p /data/uploads && chown -R app /data
USER app
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status==200 else 1)"
CMD ["gunicorn", "-c", "gunicorn.conf.py", "wsgi:app"]
