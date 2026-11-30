ARG SOURCE_REVISION=unknown
FROM node:24-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json .npmrc ./
COPY patches ./patches
RUN npm ci --no-audit

COPY . .

ARG SOURCE_REVISION
ARG VITE_LOCALNET_PROXY=false
# These public settings match the upstream production workflow.
ARG VITE_DISPENSER_AUTH0_DOMAIN=dispenser-prod.eu.auth0.com
ARG VITE_DISPENSER_AUTH0_CLIENT_ID=Cg13HjvSV45pMme4dnK9yVJde8tVeDaM
ARG VITE_DISPENSER_AUTH0_AUDIENCE=api-prod-dispenser-user
ARG VITE_TESTNET_DISPENSER_API_URL=https://api.dispenser.algorandfoundation.tools
ARG VITE_TESTNET_DISPENSER_ADDRESS=Z5GPJQCHVU54C2I4FLYNE2XHRQRL5OV2GPJQKXJFMW34CRIN2KRQFXF7DI
RUN CF_PAGES_COMMIT_SHA="$SOURCE_REVISION" npm run build

FROM nginx:stable-alpine
ARG SOURCE_REVISION
LABEL org.opencontainers.image.source="https://github.com/algorandfoundation/algokit-lora" \
      org.opencontainers.image.revision="$SOURCE_REVISION"
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist/ /usr/share/nginx/html/
EXPOSE 80
