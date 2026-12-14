FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1
COPY requirements-web.txt ./
RUN python -m pip install --only-binary=:all: --no-cache-dir --no-deps -r requirements-web.txt && python -m pip check
COPY voucher/__init__.py voucher/operations.py voucher/scenarios.py voucher/web.py ./voucher/
COPY voucher/static/index.html voucher/static/app.js voucher/static/mark.svg voucher/static/style.css ./voucher/static/
COPY policy/decision.py policy/verify.py policy/scenario.py ./policy/
COPY uplift/ranking.py ./uplift/
COPY docs/phase05/freeze.json docs/phase05/opened.json docs/phase05/completed.json docs/phase05/summary.json docs/phase05/economics.json docs/phase05/curves.json ./docs/phase05/
USER 10001:10001
RUN python -m policy.verify docs/phase05 && python -c "from voucher.web import create_app; create_app()"
EXPOSE 8080
HEALTHCHECK --interval=20s --timeout=4s --start-period=10s --retries=3 CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:8080/healthz', timeout=3).read()"]
CMD ["python","-m","uvicorn","voucher.web:create_app","--factory","--host","0.0.0.0","--port","8080","--no-access-log","--no-proxy-headers","--no-server-header","--log-level","warning"]
