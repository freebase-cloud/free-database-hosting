# Examples

Two throwaway diagnostics. Neither writes anything you have to clean up, apart from one Redis key
that expires by itself after a minute.

## wire_smoke_test.sh

Confirms the three native wire-protocol endpoints answer. Everything is optional — unset variables
and uninstalled clients are skipped, not failed.

```bash
export FREEBASE_PG_DSN="postgresql://freebase@HOST:5432/mydb"
export FREEBASE_REDIS_URL="redis://HOST:6379"
export FREEBASE_MONGO_URI="mongodb://HOST:27017/mydb"

chmod +x wire_smoke_test.sh
./wire_smoke_test.sh
```

Clients, if you do not have them: `psql` ships in `postgresql-client`, `redis-cli` in `redis-tools`,
and `mongosh` is a separate download from MongoDB.

Exit code is non-zero if a check that actually ran failed, so this is usable as a health probe in
a Makefile or a CI step.

## list_mcp_tools.mjs

Speaks the MCP handshake directly and prints the tools your token exposes. Node 18 or newer; no
`npm install`.

```bash
export FREEBASE_MCP_URL="https://freebase.cloud/api/mcp/YOUR_TOKEN"
node list_mcp_tools.mjs
```

Expected output shape:

```
server:   freebase.cloud 1.x
protocol: 2026-07-28
session:  (stateless — no mcp-session-id header)

4 tool(s):

  catalog_query
      Run a read query against the connection and return rows.
      required: query
  catalog_store
  catalog_list_tables
  catalog_annotate_table

Connection name in use: "catalog"
```

The prefix comes from the connection name you chose when creating the session, not from the engine.
If you named it `catalog`, the tools are `catalog_*` regardless of whether the engine underneath is
Postgres or Neo4j.

Common failures and what they mean:

| Symptom | Cause |
| --- | --- |
| `HTTP 404` | Token revoked, or the connection it pointed at was deleted. |
| `HTTP 401` / `403` | The URL was truncated when copied — the token is the whole final path segment. |
| Zero tools returned | The endpoint answered but has no connection bound. Generate a new token. |
| Hangs, then times out | Something between you and the endpoint is blocking outbound HTTPS. |

If this script works and your editor still cannot connect, the problem is the client config, not the
endpoint. The usual culprits are a missing `"type": "http"` in Claude Code's `.mcp.json`, and using
`url` instead of `httpUrl` in Gemini CLI's `settings.json` — the latter silently selects the
deprecated SSE transport.
