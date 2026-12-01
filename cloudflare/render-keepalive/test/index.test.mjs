import assert from "node:assert/strict";
import test from "node:test";
import worker from "../src/index.mjs";

const validEnv = {
  KEEPALIVE_ENABLED: "true",
  RENDER_HEALTH_URL: "https://pixel3mesh-api.onrender.com/api/v1/health",
};

function controller() {
  return { retriesDisabled: false, noRetry() { this.retriesDisabled = true; } };
}

function jsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" },
  });
}

async function withFetch(mock, action) {
  const originalFetch = globalThis.fetch;
  const originalLog = console.log;
  const originalWarn = console.warn;
  globalThis.fetch = mock;
  console.log = () => {};
  console.warn = () => {};
  try {
    await action();
  } finally {
    globalThis.fetch = originalFetch;
    console.log = originalLog;
    console.warn = originalWarn;
  }
}

test("disabled keep-alive makes no request", async () => {
  let calls = 0;
  await withFetch(async () => { calls += 1; }, async () => {
    await worker.scheduled(controller(), { ...validEnv, KEEPALIVE_ENABLED: "false" });
  });
  assert.equal(calls, 0);
});

test("enabled keep-alive sends one bounded GET to the Render health path", async () => {
  let calls = 0;
  await withFetch(async (input, init) => {
    calls += 1;
    assert.equal(String(input), validEnv.RENDER_HEALTH_URL);
    assert.equal(init.method, "GET");
    assert.equal(init.redirect, "manual");
    assert.equal(init.cache, "no-store");
    assert.equal(init.signal.aborted, false);
    assert.equal(init.body, undefined);
    assert.deepEqual(init.headers, { Accept: "application/json" });
    return jsonResponse({ status: "ok", service: "3d-reconstruction-api" });
  }, async () => {
    const event = controller();
    await worker.scheduled(event, validEnv);
    assert.equal(event.retriesDisabled, false);
  });
  assert.equal(calls, 1);
});

test("redirect responses are rejected without following them", async () => {
  let calls = 0;
  await withFetch(async (input, init) => {
    calls += 1;
    assert.equal(String(input), validEnv.RENDER_HEALTH_URL);
    assert.equal(init.method, "GET");
    assert.equal(init.redirect, "manual");
    return new Response(null, {
      status: 302,
      headers: { location: "https://example.com/redirected" },
    });
  }, async () => {
    const event = controller();
    await worker.scheduled(event, validEnv);
    assert.equal(event.retriesDisabled, true);
  });
  assert.equal(calls, 1);
});

test("unverified hosts and malformed endpoints are rejected without a request", async () => {
  let calls = 0;
  await withFetch(async () => { calls += 1; }, async () => {
    for (const endpoint of [
      "http://pixel3mesh-api.onrender.com/api/v1/health",
      "https://example.com/api/v1/health",
      "https://pixel3mesh-api.onrender.com/api/v1/readiness",
      "https://pixel3mesh-api.onrender.com/api/v1/health?inference=true",
    ]) {
      const event = controller();
      await worker.scheduled(event, { ...validEnv, RENDER_HEALTH_URL: endpoint });
      assert.equal(event.retriesDisabled, true);
    }
  });
  assert.equal(calls, 0);
});

test("unhealthy or malformed responses fail once without rapid retries", async () => {
  let calls = 0;
  await withFetch(async () => {
    calls += 1;
    return jsonResponse({ status: "unavailable" }, 503);
  }, async () => {
    const event = controller();
    await worker.scheduled(event, validEnv);
    assert.equal(event.retriesDisabled, true);
  });
  assert.equal(calls, 1);
});

test("network errors disable scheduled retries", async () => {
  let calls = 0;
  await withFetch(async () => {
    calls += 1;
    throw new TypeError("network unavailable");
  }, async () => {
    const event = controller();
    await worker.scheduled(event, validEnv);
    assert.equal(event.retriesDisabled, true);
  });
  assert.equal(calls, 1);
});
