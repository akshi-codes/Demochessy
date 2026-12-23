FROM node:20-alpine AS build

WORKDIR /app

ARG VITE_WS_URL
ARG VITE_ALLOW_DEV_TOOLS=false
ARG VITE_TURNSTILE_SITE_KEY
ARG VITE_BMC_URL=https://buymeacoffee.com/demochessy
ARG VITE_UPI_ID
ENV VITE_WS_URL=$VITE_WS_URL
ENV VITE_ALLOW_DEV_TOOLS=$VITE_ALLOW_DEV_TOOLS
ENV VITE_TURNSTILE_SITE_KEY=$VITE_TURNSTILE_SITE_KEY
ENV VITE_BMC_URL=$VITE_BMC_URL
ENV VITE_UPI_ID=$VITE_UPI_ID

COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
