# Ashwas web (Next.js standalone output).
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN mkdir -p public
# Rewrites (/api -> backend) and NEXT_PUBLIC_* values are fixed at build time.
ARG BACKEND_URL=http://api:8000
ARG NEXT_PUBLIC_USSD_CODE=
ARG NEXT_PUBLIC_SANDBOX_URL=
ARG SITE_URL=
ARG CONTACT_EMAIL=
ARG NEXT_PUBLIC_TURNSTILE_SITE_KEY=
ENV BACKEND_URL=$BACKEND_URL NEXT_PUBLIC_USSD_CODE=$NEXT_PUBLIC_USSD_CODE NEXT_PUBLIC_SANDBOX_URL=$NEXT_PUBLIC_SANDBOX_URL SITE_URL=$SITE_URL CONTACT_EMAIL=$CONTACT_EMAIL NEXT_PUBLIC_TURNSTILE_SITE_KEY=$NEXT_PUBLIC_TURNSTILE_SITE_KEY
RUN npm run build

FROM node:22-alpine
WORKDIR /app
ENV NODE_ENV=production PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER node
EXPOSE 3000
CMD ["node", "server.js"]
