FROM node:22-slim

# NOTE: runs `next dev`, not a production build+start. Fine for a
# mini-project demo (hot reload during development/review), but this is
# NOT how you'd deploy this to real users — a real deployment needs
# `npm run build && npm run start` (or a static export), plus a reverse
# proxy in front of it. Document this honestly if asked about "cloud
# deployment readiness" — dev mode is not production-hardened.
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

ENV NEXT_TELEMETRY_DISABLED=1

EXPOSE 3000

CMD ["npm", "run", "dev"]
