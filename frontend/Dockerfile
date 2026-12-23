FROM node:20-alpine AS build

WORKDIR /app

ARG VITE_WS_URL
ARG VITE_ALLOW_DEV_TOOLS=false
ENV VITE_WS_URL=$VITE_WS_URL
ENV VITE_ALLOW_DEV_TOOLS=$VITE_ALLOW_DEV_TOOLS

COPY package*.json ./
RUN npm install

COPY . .
RUN npm run build

FROM nginx:1.27-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
