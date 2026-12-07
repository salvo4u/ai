# Tool Schema Versioning Strategy

An MCP server is a public contract. Once a client depends on a tool's schema, a
careless change breaks it. This is how we evolve tools without breaking callers.

## Every tool carries a version

Each tool reports a semantic version (see `Tool.version`), surfaced in
`tools/list`:

```json
{ "name": "document_search", "version": "1.0.0", "inputSchema": { ... } }
```

- **PATCH** (1.0.0 -> 1.0.1): wording of a description, a clarified example.
  No change to accepted inputs. Safe; clients need do nothing.
- **MINOR** (1.0.0 -> 1.1.0): add an **optional** field, or widen what's
  accepted. Old calls still work. Safe.
- **MAJOR** (1.0.0 -> 2.0.0): remove or rename a field, make an optional field
  required, or narrow accepted values. **Breaking** — never do this in place.

## The rule: additive changes only, in place

A deployed tool's schema may only change in backward-compatible ways:

- add optional properties (never a new `required` field)
- relax constraints (raise a `maximum`, loosen a pattern)
- improve descriptions

If a change can't be made additively, it is a **breaking change** and must not
overwrite the existing tool.

## Breaking changes: run both versions side by side

When a breaking change is unavoidable, expose a **new, separately named tool**
and keep the old one alive during a deprecation window:

```
document_search        (v1.x) -> still works, marked deprecated in its description
document_search_v2     (v2.0) -> the new shape
```

Old clients keep calling `document_search`; new clients adopt
`document_search_v2`. Nothing breaks on the day of the change.

Lifecycle:

1. **Ship** `document_search_v2` alongside `document_search`.
2. **Deprecate** v1 — note it in the description and in release notes, with a
   removal date.
3. **Remove** v1 only after the window closes and metrics show it's unused
   (the per-tool invocation count tells you this).

## Negotiate at the protocol level too

The `initialize` handshake exchanges a `protocolVersion`. A client and server
that disagree on the protocol version negotiate down to a shared one (or the
server refuses), so transport-level changes are handled the same way: agree
first, then talk.

## Why not just version inside the arguments?

Putting a `"schemaVersion"` field inside each call pushes the compatibility
burden onto every caller and every handler branch. Naming the new tool
separately keeps each tool's schema honest and lets the client discover exactly
what's available — which is the whole point of MCP.
