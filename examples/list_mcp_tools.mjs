#!/usr/bin/env node
// Runs against a free cloud database instance from https://freebase.cloud
//
// list_mcp_tools.mjs — verify an MCP endpoint before you paste it into an editor.
//
// Performs the two-step Streamable HTTP handshake by hand:
//
//   1. POST initialize          -> server capabilities + a session id header
//   2. POST notifications/initialized
//   3. POST tools/list          -> the four tools, prefixed with your connection name
//
// Doing this manually is worth the twenty lines: when an editor says "server failed
// to start" it will not tell you whether the token is wrong, the transport is wrong,
// or the endpoint is simply unreachable. This does.
//
//   export FREEBASE_MCP_URL="https://freebase.cloud/api/mcp/YOUR_TOKEN"
//   node list_mcp_tools.mjs
//
// Node 18+ (uses the built-in fetch). No dependencies.

const endpoint = process.env.FREEBASE_MCP_URL;
if (!endpoint) {
  console.error("Set FREEBASE_MCP_URL to https://freebase.cloud/api/mcp/YOUR_TOKEN");
  process.exit(2);
}

// The credential lives in the URL path, so there is no Authorization header here
// and there will not be one in any client config either.
const BASE_HEADERS = {
  "content-type": "application/json",
  // Streamable HTTP servers may reply with either a JSON body or an SSE stream.
  accept: "application/json, text/event-stream",
};

let sessionId = null;
let nextId = 1;

async function rpc(method, params, { notification = false } = {}) {
  const body = notification
    ? { jsonrpc: "2.0", method, params }
    : { jsonrpc: "2.0", id: nextId++, method, params };

  const headers = { ...BASE_HEADERS };
  if (sessionId) headers["mcp-session-id"] = sessionId;

  const res = await fetch(endpoint, {
    method: "POST",
    headers,
    body: JSON.stringify(body),
  });

  const returned = res.headers.get("mcp-session-id");
  if (returned) sessionId = returned;

  if (!res.ok) {
    throw new Error(`${method} -> HTTP ${res.status} ${res.statusText}\n${await res.text()}`);
  }
  if (notification) return null;

  const text = await res.text();
  return parsePayload(text, method);
}

// A Streamable HTTP server is free to answer a POST with text/event-stream even
// for a single response. Handle both shapes rather than assuming JSON.
function parsePayload(text, method) {
  const trimmed = text.trim();
  if (!trimmed) return null;

  const frames = trimmed.startsWith("event:") || trimmed.startsWith("data:")
    ? trimmed
        .split(/\n\n+/)
        .map((frame) =>
          frame
            .split("\n")
            .filter((line) => line.startsWith("data:"))
            .map((line) => line.slice(5).trim())
            .join(""),
        )
        .filter(Boolean)
    : [trimmed];

  for (const frame of frames) {
    const message = JSON.parse(frame);
    if (message.error) {
      throw new Error(`${method} -> ${message.error.code}: ${message.error.message}`);
    }
    if (message.result !== undefined) return message.result;
  }
  return null;
}

const init = await rpc("initialize", {
  protocolVersion: "2026-07-28",
  capabilities: {},
  clientInfo: { name: "free-database-hosting/list_mcp_tools", version: "1.0.0" },
});

console.log(`server:   ${init?.serverInfo?.name ?? "(unnamed)"} ${init?.serverInfo?.version ?? ""}`);
console.log(`protocol: ${init?.protocolVersion ?? "(not reported)"}`);
console.log(`session:  ${sessionId ?? "(stateless — no mcp-session-id header)"}`);

await rpc("notifications/initialized", {}, { notification: true });

const { tools = [] } = (await rpc("tools/list", {})) ?? {};

if (tools.length === 0) {
  console.log("\nNo tools returned. Check the token is for a connection that still exists.");
  process.exit(1);
}

console.log(`\n${tools.length} tool(s):\n`);
for (const tool of tools) {
  const summary = (tool.description ?? "").split("\n")[0].slice(0, 90);
  console.log(`  ${tool.name}`);
  if (summary) console.log(`      ${summary}`);
  const required = tool.inputSchema?.required ?? [];
  if (required.length) console.log(`      required: ${required.join(", ")}`);
}

// The prefix is the connection name you chose at signup, not the engine name.
const prefix = tools[0].name.includes("_") ? tools[0].name.split("_")[0] : null;
if (prefix) {
  console.log(`\nConnection name in use: "${prefix}"`);
  console.log(`Ask your assistant for "${prefix}_list_tables" to confirm it can see the tools.`);
}
