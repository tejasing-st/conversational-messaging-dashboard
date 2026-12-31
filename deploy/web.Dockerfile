# Front proxy: the built React UI served by Caddy, which also proxies /api to the gateway,
# asks for a username and password (basic auth) and gets HTTPS certificates by itself.
# Build from the repository root: docker build -f deploy/web.Dockerfile .
FROM node:22-alpine AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Empty gateway URL: the UI calls /api on its own origin, which Caddy proxies.
ENV VITE_GATEWAY_URL=""
RUN npm run build

FROM caddy:2-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY deploy/caddy-entrypoint.sh /usr/local/bin/caddy-entrypoint.sh
COPY --from=build /app/dist /srv
RUN chmod +x /usr/local/bin/caddy-entrypoint.sh
ENTRYPOINT ["/usr/local/bin/caddy-entrypoint.sh"]
