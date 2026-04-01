FROM node:20-alpine AS builder

WORKDIR /app

# Install dependencies
COPY package.json .
RUN npm install

# Copy source and build
COPY . .
RUN npm run build

# Production stage — serve with Nginx
FROM nginx:1.27-alpine

COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD wget -q --spider http://localhost:80/ || exit 1

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
