/* Dedicated Background Web Worker for Rust Native Full-Life Causal Script Engine.
 * Runs off the main UI thread so 85-year / 31,047-day / 372,564-hour JSON hydration
 * and singularity filtering never drop a single 60fps UI frame.
 */
"use strict";

const archiveCache = new Map();

async function postJson(route, payload) {
  const resp = await fetch(route, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  if (!resp.ok || data.error) {
    throw new Error(data.error || `HTTP ${resp.status}`);
  }
  return data;
}

self.addEventListener("message", async (ev) => {
  const msg = ev.data || {};
  const { type, resultId } = msg;

  try {
    if (type === "COMPILE_FULL_LIFE") {
      if (archiveCache.has(resultId)) {
        self.postMessage({
          type: "FULL_LIFE_READY",
          resultId,
          payload: archiveCache.get(resultId),
          workerCached: true,
        });
        return;
      }
      const res = await postJson("/expert/rust_full_life", { result_id: resultId });
      archiveCache.set(resultId, res);
      self.postMessage({
        type: "FULL_LIFE_READY",
        resultId,
        payload: res,
        workerCached: false,
      });
      return;
    }

    if (type === "QUERY_ARBITRARY_DAY") {
      const res = await postJson("/expert/rust_day", {
        result_id: resultId,
        date: msg.date,
      });
      self.postMessage({
        type: "ARBITRARY_DAY_READY",
        resultId,
        date: msg.date,
        payload: res,
      });
    }
  } catch (err) {
    self.postMessage({
      type: "WORKER_ERROR",
      resultId,
      error: err && err.message ? err.message : String(err),
    });
  }
});
