FROM node:22-alpine AS builder

WORKDIR /build
COPY package.json package-lock.json ./
COPY packages/contracts ./packages/contracts
COPY packages/orf-engine ./packages/orf-engine
COPY apps/web ./apps/web
COPY packs ./apps/web/public/packs

RUN npm install --no-audit --no-fund && npm run build

FROM nginx:1.27-alpine AS runtime
COPY infra/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /build/apps/web/dist /usr/share/nginx/html

EXPOSE 3000
CMD ["nginx", "-g", "daemon off;"]
