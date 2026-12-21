/**
 * Minimal zero-dependency Qonser webhook receiver in Node.js (18+).
 *
 * Usage:
 *   QONSER_WEBHOOK_SECRET="your_secret" node examples/node_webhook_receiver.mjs
 */

import crypto from "node:crypto";
import http from "node:http";

const SECRET = process.env.QONSER_WEBHOOK_SECRET || "";
const PORT = Number(process.env.PORT || 8080);
const MAX_AGE_SECONDS = 300;

// In production, store processed delivery IDs in Redis or a database.
const processedDeliveries = new Set();

function verifySignature(secret, timestamp, rawBody, signature) {
  if (!secret || !timestamp || !signature) return false;
  const ts = Number(timestamp);
  if (!Number.isFinite(ts) || Math.abs(Math.floor(Date.now() / 1000) - ts) > MAX_AGE_SECONDS) {
    return false;
  }

  const expected =
    "sha256=" +
    crypto
      .createHmac("sha256", secret)
      .update(`${timestamp}.`)
      .update(rawBody)
      .digest("hex");

  const sigBuf = Buffer.from(signature, "utf8");
  const expBuf = Buffer.from(expected, "utf8");
  return sigBuf.length === expBuf.length && crypto.timingSafeEqual(sigBuf, expBuf);
}

const server = http.createServer((req, res) => {
  if (req.method !== "POST") {
    res.writeHead(405).end("method not allowed");
    return;
  }

  const chunks = [];
  req.on("data", (chunk) => chunks.push(chunk));
  req.on("end", () => {
    const rawBody = Buffer.concat(chunks);
    const eventType = String(req.headers["x-console-event"] || "");
    const deliveryId = String(req.headers["x-console-delivery"] || "");
    const timestamp = String(req.headers["x-console-timestamp"] || "");
    const signature = String(req.headers["x-console-signature"] || "");

    if (SECRET && !verifySignature(SECRET, timestamp, rawBody, signature)) {
      res.writeHead(401).end("invalid signature");
      return;
    }

    if (deliveryId && processedDeliveries.has(deliveryId)) {
      res.writeHead(200).end("duplicate ignored");
      return;
    }

    const payload = JSON.parse(rawBody.toString("utf8"));

    if (eventType === "ping") {
      console.log("[qonser] received ping");
    } else if (eventType === "card.changed") {
      const nonApiChanges = (payload.changes || []).filter((c) => c.actor !== "api");
      if (nonApiChanges.length > 0) {
        console.log(`[qonser] card ${payload.card?.id} changed:`, nonApiChanges);
      }
    } else if (eventType === "chat.needs_owner") {
      console.log(`[qonser] chat needs owner: reason=${payload.reason}`);
    } else {
      console.log(`[qonser] event=${eventType} id=${deliveryId}`);
    }

    if (deliveryId) {
      processedDeliveries.add(deliveryId);
    }

    res.writeHead(200).end("ok");
  });
});

server.listen(PORT, "0.0.0.0", () => {
  console.log(`Listening for Qonser webhooks on http://0.0.0.0:${PORT}`);
});
