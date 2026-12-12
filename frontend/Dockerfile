FROM node:22-bookworm-slim AS build
WORKDIR /srv/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY static/fonts /srv/static/fonts
COPY frontend ./
ENV NEXT_TELEMETRY_DISABLED=1 CAREER_PILOT_ORIGIN=http://pilot:5050 CAREER_API_ORIGIN=http://api:8000
RUN npm run build && npm prune --omit=dev
FROM node:22-bookworm-slim
WORKDIR /srv/frontend
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 CAREER_PILOT_ORIGIN=http://pilot:5050 CAREER_API_ORIGIN=http://api:8000
COPY --from=build --chown=node:node /srv/frontend ./
USER node
CMD ["npm","start","--","--hostname","0.0.0.0"]
