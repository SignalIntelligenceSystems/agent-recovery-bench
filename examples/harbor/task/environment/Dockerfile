FROM docker.io/library/python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
WORKDIR /opt/arb-public
COPY policies.py worker.py ./
RUN chmod 555 /opt/arb-public && chmod 444 policies.py worker.py
ENV PYTHONDONTWRITEBYTECODE=1
USER 65534:65534
