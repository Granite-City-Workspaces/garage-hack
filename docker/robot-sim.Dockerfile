# Valetudo's own simulated robot, prepared at build time by the same script the laptop setup uses.
FROM node:25-bookworm@sha256:78839ac448c23517f8eab2e8f7943d9b4f73979eb7f8bed2c73dbf72ff869e7b AS build
ENV ROBOT_MOCK_DIR=/opt/robot ROBOT_MOCK_PREPARE_ONLY=1
COPY robots/mock/start_mock.sh /tmp/start_mock.sh
RUN bash /tmp/start_mock.sh && rm -rf /opt/robot/valetudo-*/.git && mv /opt/robot/valetudo-* /opt/robot/app

FROM node:25-bookworm-slim@sha256:81db02c4b671288a03915da9534dbd54f96d0e7c24d80ccc54f5b36b2e684370
COPY --from=build --chown=node:node /opt/robot /opt/robot
USER node
WORKDIR /opt/robot/app
ENV VALETUDO_CONFIG_PATH=/opt/robot/config.json
CMD ["node", "backend/index.js"]
