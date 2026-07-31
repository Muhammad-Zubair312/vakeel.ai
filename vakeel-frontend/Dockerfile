FROM node:25-alpine AS builder
WORKDIR /app
COPY package*.json ./
# `npm install`, not `npm ci`: the lockfile is generated on whatever host
# devs happen to run on (often Windows/macOS), which never resolves the
# linux-musl optional-dependency subtree (npm only recurses into an optional
# dep's own deps when its platform matches the host) — so a Linux build
# container hits packages the lockfile has no record of. `npm install`
# resolves for its actual platform instead of demanding an exact match.
# Also pulls devDependencies (typescript, tailwindcss, postcss), required
# for the build — they're pruned out of the final image regardless since
# the runner stage only copies the standalone output below.
RUN npm install
COPY . .
# This project has no public/ dir (favicon lives under app/ via the App
# Router convention) — ensure the path exists so the runner stage's COPY
# below doesn't fail if that ever changes.
RUN mkdir -p public
RUN npm run build

FROM node:25-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
# Docker sets HOSTNAME to the container ID for every container, and the
# standalone server.js binds to process.env.HOSTNAME instead of 0.0.0.0 —
# without this override it only listens on the container's bridge IP, so
# localhost/loopback connections (incl. the healthcheck below) are refused.
ENV HOSTNAME=0.0.0.0
ENV PORT=3000
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs

COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

USER nextjs

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD wget -qO- http://127.0.0.1:3000/ || exit 1

EXPOSE 3000
CMD ["node", "server.js"]
