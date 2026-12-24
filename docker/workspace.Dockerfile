FROM mcr.microsoft.com/devcontainers/python:3.13
COPY robots/requirements.txt /tmp/robots.txt
RUN pip install --no-cache-dir -r /tmp/robots.txt websockets==15.0.1
