# Tools vs Resources vs Prompts

The most common mistake in an MCP server is putting a capability in the wrong
bucket. The three primitives differ by **who decides to use them**, not by what
they happen to touch.

| Primitive    | Triggered by | Mental model              | Side effects? |
|--------------|--------------|---------------------------|---------------|
| **Tool**     | the model    | a verb — *do this*        | often yes     |
| **Resource** | the client   | a noun — *here is context*| no (read-only)|
| **Prompt**   | the user     | a template — *fill this in*| no            |

One-line test:

- If the **model** should decide to call it to get something done -> **Tool**.
- If it's **data the client reads** to load context -> **Resource**.
- If it's a **template a person picks** from a menu -> **Prompt**.

---

## Why each capability here landed where it did

### Tools (model-invoked actions)

- **`document_search`** — the model decides, mid-reasoning, that it needs to look
  something up. It takes arguments the model chooses (`query`, `limit`). That's a
  verb the model invokes, so it's a tool — even though it only reads data. (The
  *document collection itself* is a resource; *searching it* is an action.)
- **`ticket_triage`** — the model runs a classification step and gets a result
  back to reason with. An action -> a tool.
- **`create_summary_note`** — it changes server state (saves a note). Anything
  with a side effect is unambiguously a tool.

### Resources (client-readable context)

- **`docs://collection`** — the full list of documents, addressable by URI. The
  client can load it as background context without the model "deciding" to. It's
  a noun you read, not a verb you invoke.
- **`stats://usage`** — usage counts. Pure data, read-only, URI-addressable.

Note the contrast: *reading the collection* is a resource, *searching it* is a
tool. Same underlying data, different primitive, because one is passive context
and the other is an action with inputs the model chooses.

### Prompts (user-invoked templates)

- **`triage_ticket`** — a reusable "triage this ticket" template a user picks
  (think a slash-command), which the server fills with the ticket text and
  returns as ready-to-send messages. The **user** starts it, not the model.
- **`summarize_documents`** — a "summarize the docs on X" template. Again
  user-initiated and parameterized.

---

## The trap to avoid

It's tempting to expose the document collection as a tool like `get_documents`.
Don't: there are no meaningful arguments and no action — the client just wants to
read it. Making it a resource means clients can pull it into context cheaply and
the model's tool list stays focused on genuine actions. A bloated tool list makes
the model's job harder; keeping passive data as resources keeps tools sharp.
