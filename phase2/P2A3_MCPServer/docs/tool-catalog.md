# Tool Catalog

The public contract for every tool this server exposes. Written for a consumer
who has **no access to the source** — a model or a developer should be able to
use these correctly from this page alone.

Each tool lists its scope (what a caller must be authorized for), its rate-limit
cost, and the exact JSON schema of its arguments.

---

## `document_search`  (v1.0.0)

Search the knowledge base and return matching documents. Use it to find policy
or help articles by topic.

- **Scope required:** `search`
- **Rate-limit cost:** 1 (read)

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "query": { "type": "string", "description": "Words to search for, e.g. 'refund policy'." },
    "limit": { "type": "integer", "minimum": 1, "maximum": 10, "default": 5,
               "description": "Max results to return (1-10)." }
  },
  "required": ["query"]
}
```

**Result**

```json
{
  "content": [{ "type": "text", "text": "Found 1 document(s) for \"refund\"." }],
  "results": [{ "id": "DOC-1", "title": "Refund Policy", "category": "billing" }]
}
```

**Errors:** `-32602` (missing/empty `query`, or `limit` out of range),
`-32004` (knowledge backend unavailable).

---

## `ticket_triage`  (v1.0.0)

Classify an incoming support ticket into a category (`billing`, `account`,
`general`) and a priority (`low`, `medium`, `high`).

- **Scope required:** `triage`
- **Rate-limit cost:** 5 (write-class)

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "subject": { "type": "string", "description": "The ticket subject line." },
    "body":    { "type": "string", "description": "The full text of the customer's message." }
  },
  "required": ["subject", "body"]
}
```

**Result**

```json
{
  "content": [{ "type": "text", "text": "Triaged as billing / high." }],
  "category": "billing",
  "priority": "high"
}
```

**Errors:** `-32602` (missing `subject` or `body`), `-32003` (rate limited),
`-32004` (backend unavailable).

---

## `create_summary_note`  (v1.0.0)

Save a short summary note to the knowledge base and return its id. This is a
**write** action.

- **Scope required:** `write`
- **Rate-limit cost:** 5 (write)

**Input schema**

```json
{
  "type": "object",
  "properties": {
    "title":   { "type": "string", "description": "Note title." },
    "content": { "type": "string", "description": "Note body text." }
  },
  "required": ["title", "content"]
}
```

**Result**

```json
{
  "content": [{ "type": "text", "text": "Saved note NOTE-1." }],
  "noteId": "NOTE-1"
}
```

**Errors:** `-32602` (missing `title` or `content`), `-32002` (caller lacks the
`write` scope), `-32003` (rate limited), `-32004` (backend unavailable).

---

## Resources (read-only context)

| URI                | MIME type          | Contents                                   |
|--------------------|--------------------|--------------------------------------------|
| `docs://collection`| `application/json` | Every document (id, title, category).      |
| `stats://usage`    | `application/json` | Counts of documents, notes, and searches.  |

Reading a resource requires the `read` scope.

## Prompts (user-invoked templates)

| Name                  | Arguments | What it produces                                |
|-----------------------|-----------|-------------------------------------------------|
| `triage_ticket`       | `ticket`  | A message asking the model to triage a ticket.  |
| `summarize_documents` | `topic`   | A message asking the model to search + summarize. |

---

## Error codes

| Code     | Meaning                                   |
|----------|-------------------------------------------|
| `-32602` | Invalid params (validation failed)        |
| `-32601` | Unknown method or tool                    |
| `-32603` | Internal error (never leaks a stack trace)|
| `-32001` | Unauthenticated (missing/invalid key)     |
| `-32002` | Forbidden (missing required scope)        |
| `-32003` | Rate limited (bucket exhausted)           |
| `-32004` | Upstream service unavailable              |

All errors follow the JSON-RPC shape:

```json
{ "jsonrpc": "2.0", "id": 1, "error": { "code": -32002, "message": "..." } }
```
