FROM python:3.13-alpine
RUN adduser -D -u 1000 langosta && install -d -o langosta /data /reddit
COPY langosta /app/langosta
COPY LICENSE NOTICE.md /app/
WORKDIR /app
# Compiled here, because the app may not write in this folder: it starts faster.
RUN python -c "import langosta.__main__"
USER langosta
VOLUME /data /reddit
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=10s --start-period=120s \
    CMD ["wget", "-q", "-Y", "off", "-T", "5", "-O", "/dev/null", "http://127.0.0.1:8080/healthz"]
CMD ["python", "-m", "langosta"]
