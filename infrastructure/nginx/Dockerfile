# ============================================================
# Stage 1: Build React PWA
# Build context must be the repo root.
# ============================================================
FROM node:20-alpine AS frontend-build
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --silent
COPY frontend/ .
RUN npm run build

# ============================================================
# Stage 2: Serve with NGINX
# ============================================================
FROM nginx:alpine
COPY --from=frontend-build /build/dist /usr/share/nginx/html
