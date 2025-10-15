FROM node:20-slim AS build

WORKDIR /app

COPY package.json ./

RUN npm install

COPY . .

RUN npm run build

FROM node:20-slim AS runner

WORKDIR /app

ENV NODE_ENV=production \
    HOST=0.0.0.0 \
    PORT=3000 \
    PUBLIC_API_URL=http://api:8000

COPY --from=build /app /app

RUN npm prune --omit=dev

EXPOSE 3000

CMD ["node", "build/index.js"]

