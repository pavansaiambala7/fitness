FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
# Vite bakes these into the bundle at build time, so they must be passed as build args
# (see the frontend service in docker-compose*.yml), not as runtime environment.
ARG VITE_KEYCLOAK_URL=http://localhost:8181
ARG VITE_KEYCLOAK_REALM=fitness-oauth2
ARG VITE_KEYCLOAK_CLIENT_ID=fitness-frontend
ENV VITE_KEYCLOAK_URL=${VITE_KEYCLOAK_URL} \
    VITE_KEYCLOAK_REALM=${VITE_KEYCLOAK_REALM} \
    VITE_KEYCLOAK_CLIENT_ID=${VITE_KEYCLOAK_CLIENT_ID}
RUN npm run build

FROM nginx:alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 5173
