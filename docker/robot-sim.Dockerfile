# Valetudo's own simulated robot, prepared at build time by the same script the laptop setup uses.
FROM node:22-bookworm@sha256:9e8b1147e80ab337b0f2f41bfac690fea276ca07260da6131096cee403152d63 AS build
ENV ROBOT_MOCK_DIR=/opt/robot ROBOT_MOCK_PREPARE_ONLY=1
COPY robots/mock/start_mock.sh /tmp/start_mock.sh
RUN bash /tmp/start_mock.sh && rm -rf /opt/robot/valetudo-*/.git && mv /opt/robot/valetudo-* /opt/robot/app

FROM node:22-bookworm-slim@sha256:c88745c2d38bc82ba20d2bdfdb18423b1d2b8968dbcfc6dbae140044ed14b31e
COPY --from=build --chown=node:node /opt/robot /opt/robot
USER node
WORKDIR /opt/robot/app
ENV VALETUDO_CONFIG_PATH=/opt/robot/config.json
CMD ["node", "backend/index.js"]
