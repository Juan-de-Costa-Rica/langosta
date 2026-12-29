FROM python:3.13-alpine
RUN adduser -D -u 1000 langosta && install -d -o langosta /data /reddit
COPY langosta /app/langosta
COPY LICENSE NOTICE.md /app/
WORKDIR /app
USER langosta
VOLUME /data /reddit
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=10s --start-period=120s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=5)"]
CMD ["python", "-m", "langosta"]
