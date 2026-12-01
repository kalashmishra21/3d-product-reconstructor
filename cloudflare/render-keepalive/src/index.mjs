const HEALTH_PATH = "/api/v1/health";
const REQUEST_TIMEOUT_MS = 5_000;

function renderHealthUrl(value) {
  let url;
  try {
    url = new URL(value);
  } catch {
    throw new Error("RENDER_HEALTH_URL is not a valid URL");
  }

  if (
    url.protocol !== "https:" ||
    !(url.hostname === "onrender.com" || url.hostname.endsWith(".onrender.com")) ||
    (url.port !== "" && url.port !== "443") ||
    url.username !== "" ||
    url.password !== "" ||
    url.pathname !== HEALTH_PATH ||
    url.search !== "" ||
    url.hash !== ""
  ) {
    throw new Error("RENDER_HEALTH_URL must be the HTTPS Render health endpoint");
  }

  return url;
}

export default {
  async scheduled(controller, env) {
    if (env.KEEPALIVE_ENABLED !== "true") return;

    let url;
    try {
      url = renderHealthUrl(env.RENDER_HEALTH_URL);
    } catch (error) {
      controller.noRetry();
      console.warn("Render health ping skipped: invalid endpoint configuration", error.name);
      return;
    }

    try {
      const response = await fetch(url, {
        method: "GET",
        headers: { Accept: "application/json" },
        // Cloudflare Workers does not implement redirect: "error". Manual
        // mode keeps the request on the exact validated Render health URL;
        // response.ok below rejects any 3xx instead of following it.
        redirect: "manual",
        cache: "no-store",
        signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      });

      if (!response.ok || !response.headers.get("content-type")?.includes("application/json")) {
        controller.noRetry();
        console.warn("Render health ping returned an unexpected response", response.status);
        return;
      }

      const body = await response.json();
      if (body?.status !== "ok" || body?.service !== "3d-reconstruction-api") {
        controller.noRetry();
        console.warn("Render health ping did not match the API health contract");
        return;
      }

      console.log("Render API health ping succeeded");
    } catch (error) {
      controller.noRetry();
      console.warn("Render API health ping failed", error.name);
    }
  },
};
