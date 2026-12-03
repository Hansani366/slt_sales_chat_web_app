# Next.js web app as a standalone server. Build context: the repo root.
FROM node:24-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# Links in answers only go to these domains (ISD-013). It is fixed at build time.
ARG NEXT_PUBLIC_ALLOWED_LINK_DOMAINS=slt.lk
ENV NEXT_PUBLIC_ALLOWED_LINK_DOMAINS=$NEXT_PUBLIC_ALLOWED_LINK_DOMAINS
RUN npm run build

FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -g 10001 app && adduser -D -u 10001 -G app app
COPY --from=build --chown=app:app /app/.next/standalone ./
COPY --from=build --chown=app:app /app/.next/static ./.next/static
COPY --from=build --chown=app:app /app/public ./public
USER app
EXPOSE 3000
CMD ["node", "server.js"]
