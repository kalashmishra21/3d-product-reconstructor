# Render health keep-alive

This scheduled Cloudflare Worker makes one GET request to the Render FastAPI `/api/v1/health` endpoint every ten minutes. It does not call model readiness or inference, and it does not expose a public Worker route.

The deployment is deliberately disabled by default in `wrangler.toml`. Do not enable the scheduled config until a real Render HTTPS URL has been deployed and verified.

## Render service

The repository-root `render.yaml` defines a Free Python web service with `backend/` as its root. Render installs only the base dependencies in `backend/pyproject.toml`; PyTorch, the model checkpoint, and background-removal weights are not installed or copied. The 1.68 GB model remains on the separately managed T4 worker.

Create a Render Blueprint from this repository and inspect the plan and environment prompts before creating it. Set:

- `SUPABASE_URL` to the confirmed project URL.
- `TRIPOSR_REMOTE_URL` to the HTTPS URL for the authenticated inference worker.
- `TRIPOSR_REMOTE_TOKEN` to the matching server-side bearer token.
- `CORS_ORIGINS` is preconfigured for the current Cloudflare Pages origin.

After deployment, verify `https://<service>.onrender.com/api/v1/health` returns HTTP 200 with `{"status":"ok","service":"3d-reconstruction-api"}`. The health endpoint does not access Supabase or load model weights. Render Free services can sleep after 15 minutes without inbound traffic and can take about a minute to wake.

## Enable the Cloudflare schedule

Only after the actual Render health URL passes the check above:

1. In Cloudflare, create a Worker from `cloudflare/render-keepalive/src/index.mjs` or deploy it with Wrangler.
2. Add the plain-text Worker variable `RENDER_HEALTH_URL` with the exact verified `https://<service>.onrender.com/api/v1/health` URL. This URL is not a credential. Do not put any bearer token in Cloudflare or a `VITE_*` variable.
3. From this directory, run `npx wrangler deploy --config wrangler.keepalive.toml`. The config enables the `*/10 * * * *` Cron Trigger and the Worker performs at most one 5-second-timeout GET per invocation. Failure is logged without the response body or URL, and `noRetry()` prevents rapid automatic retries.

Cron triggers use UTC and can take up to 15 minutes to propagate after deployment.

## Disable

From this directory, run `npx wrangler deploy --config wrangler.toml`. This deploys the same Worker name with an empty Cron list and `KEEPALIVE_ENABLED=false`. Alternatively, remove the Cron Trigger in the Cloudflare dashboard. The Worker makes no request while disabled.

## Free-tier limits and availability

At ten-minute intervals the Worker invokes 144 times per day, far below the current Workers Free allowance of 100,000 requests per day. The handler does only URL checks and one fetch; network wait does not count toward Worker CPU time. Cloudflare's current Free CPU limit is 10 ms per Cron invocation, so validate this simple handler in Wrangler before enabling it.

Render Free provides 750 instance-hours per workspace per month, shared across Free services. If this ping keeps a single instance running continuously, it can use about 720 hours in a 30-day month (up to 744 in a 31-day month), leaving little room for other Free services. Render may restart or suspend Free services, and free instances are not an uptime-guaranteed production plan. A keep-alive reduces idle sleeps; it cannot guarantee zero downtime or remove cold starts after missed pings, restarts, or platform maintenance.
