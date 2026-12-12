FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

ARG VITE_API_BASE_URL=http://localhost:8000/api/v1
ARG VITE_DATA_SOURCE=mock
ARG VITE_MAX_UPLOAD_MB=5
ARG VITE_MAX_UPLOAD_FILES=10

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_DATA_SOURCE=$VITE_DATA_SOURCE \
    VITE_MAX_UPLOAD_MB=$VITE_MAX_UPLOAD_MB \
    VITE_MAX_UPLOAD_FILES=$VITE_MAX_UPLOAD_FILES

COPY . .
RUN npm run build

FROM nginx:alpine

COPY --from=build /app/dist /usr/share/nginx/html
RUN printf 'server {\n  listen 80;\n  root /usr/share/nginx/html;\n  index index.html;\n  add_header X-Content-Type-Options "nosniff" always;\n  add_header X-Frame-Options "DENY" always;\n  add_header Referrer-Policy "no-referrer" always;\n  add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;\n  add_header Content-Security-Policy "default-src '\''self'\''; script-src '\''self'\''; style-src '\''self'\'' '\''unsafe-inline'\''; img-src '\''self'\'' data: blob:; font-src '\''self'\'' data:; connect-src '\''self'\'' http://localhost:* http://127.0.0.1:*; frame-ancestors '\''none'\''; base-uri '\''self'\''; form-action '\''self'\''" always;\n  location / {\n    try_files $uri $uri/ /index.html;\n  }\n}\n' > /etc/nginx/conf.d/default.conf

EXPOSE 80
