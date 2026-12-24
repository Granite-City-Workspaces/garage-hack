FROM mcr.microsoft.com/devcontainers/python:3.13@sha256:5bbf05ac5b550e812a3f7fb3c35c5e99131567f24fdb3e2d29525e5e1c6972a2
COPY robots/requirements.txt /tmp/robots.txt
RUN pip install --no-cache-dir -r /tmp/robots.txt
