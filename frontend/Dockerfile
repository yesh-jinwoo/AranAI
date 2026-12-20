FROM node:22-alpine AS build

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

ARG VITE_API_BASE_URL=http://localhost:8000/api/v1
ARG VITE_DATA_SOURCE=api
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
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
