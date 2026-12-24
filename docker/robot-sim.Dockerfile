# Valetudo's own simulated robot, prepared at build time by the same script the laptop setup uses.
FROM node:22-bookworm AS build
ENV ROBOT_MOCK_DIR=/opt/robot ROBOT_MOCK_PREPARE_ONLY=1
COPY robots/mock/start_mock.sh /tmp/start_mock.sh
RUN bash /tmp/start_mock.sh && rm -rf /opt/robot/valetudo-*/.git && mv /opt/robot/valetudo-* /opt/robot/app

FROM node:22-bookworm-slim
COPY --from=build --chown=node:node /opt/robot /opt/robot
USER node
WORKDIR /opt/robot/app
ENV VALETUDO_CONFIG_PATH=/opt/robot/config.json
CMD ["node", "backend/index.js"]
