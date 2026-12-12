# syntax=docker/dockerfile:1
# The Cairn web app, served by Caddy (which also adds HTTPS and forwards /api to the API).
# Build: docker build -t cairn-web frontend

# ---------- Stage 1: build the React app ----------
FROM node:24-slim AS build
WORKDIR /web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build

# ---------- Stage 2: Caddy with the built files ----------
FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /web/dist /srv
