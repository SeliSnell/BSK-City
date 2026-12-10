# ==============================================================================
# React Frontend Production Dockerfile (Multi-stage build)
# ==============================================================================

# Stage 1: Build the React application
FROM node:22-alpine AS build-stage

WORKDIR /app

ARG VITE_OPERATIONS_PORTAL_URL=https://ops.bskcity.com/dashboard
ARG VITE_RESIDENT_PORTAL_URL=https://resident.bskcity.com/login
ENV VITE_OPERATIONS_PORTAL_URL=$VITE_OPERATIONS_PORTAL_URL
ENV VITE_RESIDENT_PORTAL_URL=$VITE_RESIDENT_PORTAL_URL

COPY package.json package-lock.json* ./
RUN npm install

COPY . .

# Build production assets to /app/dist
RUN npm run build

# Stage 2: Serve static files with Nginx
FROM nginx:alpine AS production-stage

# Remove default nginx static assets
RUN rm -rf /usr/share/nginx/html/*

# Copy built frontend assets from build stage
COPY --from=build-stage /app/dist /usr/share/nginx/html

# Copy custom Nginx configuration
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
