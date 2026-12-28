# React web app (Vite). Build context: the repo root.
# Stage 1 builds the static files. Stage 2 serves them with Nginx.
FROM node:24-alpine AS build
WORKDIR /app
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
# Links in answers only go to these domains (ISD-013). It is fixed at build time.
ARG VITE_ALLOWED_LINK_DOMAINS=slt.lk
ENV VITE_ALLOWED_LINK_DOMAINS=$VITE_ALLOWED_LINK_DOMAINS
RUN npm run build

FROM nginx:1.31-alpine
COPY web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
