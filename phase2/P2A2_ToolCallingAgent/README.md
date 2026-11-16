# Phase 2: Conversational Knowledge Assistant

## 1. Overview

Phase 2 evolves the Phase 1 knowledge assistant from a
question-answering RAG chatbot into a conversational AI agent that can:

-   Call application functions and tools dynamically.
-   Maintain short-term and long-term memory across conversations.
-   Reuse existing semantic-search and RAG capabilities.
-   Build a relevant context for each LLM request.
-   Manage context-window limits through token budgeting, summarization,
    and compaction.
-   Track tool execution, token usage, latency, and errors.

The central engineering challenge is **context engineering**: deciding
which information should be included in each LLM request, what should be
retrieved when needed, and what can safely be summarized or discarded.

## 2. Phase 1 repositories

The Phase 2 design builds on the following repositories:

-   [P1A2 Semantic
    Search](https://github.com/salvo4u/ai/tree/phase2/phase1/P1A2_SematicSearch)
-   [P1A3 RAG
    Chatbot](https://github.com/salvo4u/ai/tree/phase2/phase1/P1A3_RAGChatBot)

The intended reuse is:

  -----------------------------------------------------------------------
Existing repository     Existing capability     Phase 2 role
  ----------------------- ----------------------- -----------------------
`P1A2_SematicSearch`    Embedding generation,   `semantic_search` tool
vector search, relevant
chunk retrieval

`P1A3_RAGChatBot`       Retrieval, prompt       `rag_query` tool
construction, grounded  
answer generation
  -----------------------------------------------------------------------

The existing implementations should be wrapped behind stable function
interfaces rather than rewritten. The exact integration points should be
confirmed by inspecting the repository source code.

## 3. High-level architecture

``` mermaid
flowchart TB
    U["1. User / Chat UI"] --> API["2. Conversation API"]
    API --> CM["3. Conversation Manager"]
    CM --> ORCH["4. Agent Orchestrator"]

    subgraph CONTEXT["Context Engineering"]
        CR["5. Context Retriever"]
        CB["6. Context Builder"]
        TB["7. Token Budget Manager"]
        SUM["8. Summarizer / Compaction"]
    end

    subgraph MEMORY["Memory Layer"]
        STM[("9. Short-term Memory")]
        LTM[("10. Long-term Memory")]
        CS[("11. Conversation Summary")]
    end

    subgraph AGENT["Agent Layer"]
        LLM["12. LLM / Function Calling"]
        DEC{"13. Tool required?"}
        EXEC["14. Tool Executor"]
    end

    subgraph TOOLS["Available Tools"]
        SEM["15. Semantic Search"]
        RAG["16. RAG Query"]
        MEM["17. Memory Search / Update"]
        EXT["18. External Functions"]
    end

    subgraph KNOWLEDGE["Knowledge Layer"]
        VDB[("19. Vector Database")]
        DOC[("20. Document Store")]
    end

    subgraph PERSISTENCE["Persistence / Monitoring"]
        DB[("21. Conversation Database")]
        LOG["22. Tool / Audit Logs"]
        MET["23. Token / Cost Metrics"]
    end

    ORCH --> CR
    CR --> STM
    CR --> LTM
    CR --> CS
    CR --> CB
    CB --> TB
    TB --> LLM
    TB -. "Over budget" .-> SUM
    SUM --> CS

    LLM --> DEC
    DEC -->|"Yes"| EXEC
    DEC -->|"No"| RESP["24. Final Response"]

    EXEC --> SEM
    EXEC --> RAG
    EXEC --> MEM
    EXEC --> EXT

    SEM --> VDB
    RAG --> VDB
    RAG --> DOC

    SEM --> LLM
    RAG --> LLM
    MEM --> LLM
    EXT --> LLM

    RESP --> CM
    CM --> DB
    CM --> STM
    CM --> LOG
    CM --> MET
```

### Architecture note

The diagram numbers identify the components and their place in the
request flow. They do not mean every component executes once, or that
all components are independent services.

-   Short-term memory, long-term memory, and conversation summaries are
    stores accessed by the Context Retriever.
-   The vector database and document store are accessed by tools such as
    semantic search and RAG.
-   The LLM/tool cycle can repeat multiple times during one user
    request.
-   The final response is returned only when the agent decides no
    further tool call is required.

## 4. Numbered component responsibilities

  ------------------------------------------------------------------------
                     \# Component        Responsibility   Execution point
  --------------------- ---------------- ---------------- ----------------
                      1 User / Chat UI   Accepts the      Starts the
                                         user's message   request

                      2 Conversation API Receives the     API entry point
                                         message and      
                                         conversation ID  

                      3 Conversation     Loads            Before agent
                        Manager          conversation     execution
                                         state and        
                                         persists the     
                                         incoming message 

                      4 Agent            Coordinates      Main control
                        Orchestrator     context          flow
                                         building, LLM    
                                         calls, and tool  
                                         execution        

                      5 Context          Retrieves recent Before each LLM
                        Retriever        messages,        call as needed
                                         relevant         
                                         memories, and    
                                         summary          

                      6 Context Builder  Assembles system Before each LLM
                                         instructions,    call
                                         query, history,  
                                         memories, and    
                                         tool results     

                      7 Token Budget     Estimates input  Before each LLM
                        Manager          size and         call
                                         reserves output  
                                         capacity         

                      8 Summarizer /     Compresses older Only when
                        Compaction       history and      context needs
                                         removes          compaction
                                         redundant        
                                         content          

                      9 Short-term       Holds recent     Retrieved during
                        Memory           messages and     context building
                                         active           
                                         conversation     
                                         state            

                     10 Long-term Memory Holds persistent Retrieved when
                                         facts,           relevant
                                         preferences, and 
                                         useful decisions 

                     11 Conversation     Holds a          Retrieved during
                        Summary          compressed       context
                                         representation   building;
                                         of older         updated during
                                         conversation     compaction
                                         history          

                     12 LLM / Function   Interprets the   After context is
                        Calling          request and      assembled
                                         chooses a        
                                         response or tool 
                                         call             

                     13 Tool Required?   Branches between After each LLM
                                         tool execution   response
                                         and final        
                                         response         

                     14 Tool Executor    Validates and    When a tool is
                                         dispatches       requested
                                         requested tools  

                     15 Semantic Search  Finds relevant   When selected by
                                         knowledge chunks the LLM

                     16 RAG Query        Retrieves source When selected by
                                         material and     the LLM
                                         produces         
                                         grounded answers 

                     17 Memory Search /  Retrieves or     When selected by
                        Update           updates          the LLM or
                                         persistent       memory policy
                                         memory           

                     18 External         Executes other   When selected by
                        Functions        approved         the LLM
                                         application      
                                         operations       

                     19 Vector Database  Stores and       Accessed by
                                         searches         relevant tools
                                         document or      
                                         memory           
                                         embeddings       

                     20 Document Store   Stores original  Accessed by
                                         documents and    RAG/document
                                         metadata         tools

                     21 Conversation     Persists         During request
                        Database         messages,        processing and
                                         summaries, and   completion
                                         conversation     
                                         state            

                     22 Tool / Audit     Records tool     During tool
                        Logs             requests,        execution
                                         outcomes, and    
                                         failures         

                     23 Token / Cost     Records token    During and after
                        Metrics          usage, model,    LLM calls
                                         latency, and     
                                         cost estimates   

                     24 Final Response   Returns the      When no more
                                         completed answer tools are
                                         to the user      required
  ------------------------------------------------------------------------

## 5. End-to-end execution sequence

For a request such as:

> Based on our previous discussion, explain our SuiteApp deployment
> architecture and find the relevant documentation.

The expected flow is:

1.  The user submits the message through the chat UI.
2.  The API receives the message and conversation ID.
3.  The Conversation Manager loads the conversation and records the
    incoming message.
4.  The Agent Orchestrator starts the agent cycle.
5.  The Context Retriever loads relevant memories, the conversation
    summary, and recent messages.
6.  The Context Builder assembles the prompt context.
7.  The Token Budget Manager checks whether the assembled context fits
    the model's input budget.
8.  If it does not fit, Summarizer / Compaction compresses older history
    and removes redundant content. The context is then rebuilt and
    checked again.
9.  The LLM receives the context and decides whether a tool is needed.
10. If a tool is required, the Tool Executor validates and invokes it.
11. Semantic Search may query the vector database; RAG may query the
    vector database and document store.
12. The tool result is added to the working context.
13. The Token Budget Manager checks the context again before the next
    LLM call.
14. The LLM interprets the tool result and either requests another tool
    or produces the final response.
15. The Conversation Manager persists the response and updated
    conversation state.
16. Tool logs and token/cost metrics are recorded.
17. The API returns the final response to the user.

## 6. Agent tool-calling loop

Function calling is a loop, not a single linear step. An LLM may request
more than one tool before it can answer.

``` mermaid
flowchart TD
    A["12. LLM receives assembled context"] --> B{"13. Tool required?"}
    B -->|"Yes"| C["14. Tool Executor"]
    C --> D["15-18. Execute selected function"]
    D --> E["Append tool result to working context"]
    E --> F["7. Recheck token budget"]
    F --> A
    B -->|"No"| G["24. Generate final response"]
```

Example:

``` text
LLM call 1
  -> semantic_search()

LLM call 2
  -> rag_query()

LLM call 3
  -> search_memory()

LLM call 4
  -> final answer
```

Each tool call must be validated and executed by the application. The
LLM requests a tool call; it does not directly execute Python code or
access databases.

## 7. Memory design

### 7.1 Short-term memory

Short-term memory supports the active conversation. It can include:

-   Recent user and assistant messages.
-   Recent tool calls and concise tool results.
-   Current task and pending operations.
-   Current conversation summary or working state.

### 7.2 Long-term memory

Long-term memory preserves useful information across sessions, such as:

-   User preferences.
-   Stable project facts.
-   Important decisions.
-   Repeatedly referenced information.

Memory should be selective. Do not save every message as a long-term
memory. Store useful, durable information with metadata such as source,
timestamp, scope, and confidence.

### 7.3 Suggested storage

  -----------------------------------------------------------------------
Storage                             Suggested use
  ----------------------------------- -----------------------------------
PostgreSQL or SQLite                Conversations, messages, structured
memories, summaries, and metadata

Existing vector database            Semantic retrieval of document
chunks and, optionally, memories

Redis (optional)                    Fast temporary session state and
caching
  -----------------------------------------------------------------------

For an initial implementation, SQLite or PostgreSQL plus the existing
vector database is sufficient. Redis can be introduced if measured
performance or concurrency requirements justify it.

## 8. Context engineering strategy

An LLM has a finite context window. The prompt may contain:

-   System instructions.
-   Tool definitions.
-   Current user message.
-   Recent conversation messages.
-   Conversation summary.
-   Retrieved memories.
-   Retrieved document chunks.
-   Tool results.

The system must not simply append every message and tool result
indefinitely.

### 8.1 Context priority

    Priority Context item                           Handling
  ---------- -------------------------------------- ----------------------------------
           1 System instructions and safety rules   Always retain
           2 Current user query                     Always retain
           3 Active task and pending state          Preserve while relevant
           4 Relevant long-term memories            Retrieve selectively
           5 Recent conversation messages           Retain within budget
           6 Conversation summary                   Retain and update
           7 Retrieved document chunks              Include only relevant evidence
           8 Old tool outputs                       Summarize, reference, or discard
           9 Irrelevant historical messages         Discard from the active prompt

Preserve meaning and important decisions, not every historical message.

### 8.2 Context-management mechanisms

**Sliding window**

Keep a bounded number of recent messages for immediate conversational
continuity.

``` python
recent_messages = messages[-10:]
```

The value `10` is an example configuration, not a universal default.

**Conversation summarization**

Compress older messages into a structured summary. Preserve important
decisions, constraints, unresolved questions, and references to source
messages.

Example:

``` json
{
  "project": "Knowledge Assistant",
  "technologies": ["Python", "FastAPI"],
  "decisions": [
    "Reuse semantic search for document retrieval",
    "Use persistent memory for durable preferences"
  ],
  "open_tasks": [
    "Implement function calling",
    "Implement context management"
  ]
}
```

**Semantic memory retrieval**

Retrieve only memories relevant to the current query rather than
injecting the entire memory store.

**Tool-result compression**

Keep concise findings, document IDs, chunk IDs, source references, and
relevant metadata. Retrieve the full result again if required.

### 8.3 Token budgeting

The Context Manager should:

1.  Estimate tokens using a tokenizer or model-specific token-counting
    mechanism.
2.  Reserve capacity for the model response and possible tool-call
    cycles.
3.  Allocate the remaining input budget across instructions, query,
    memory, history, tools, and retrieved evidence.
4.  Remove or compress lower-priority content if the budget is exceeded.
5.  Recount tokens after compaction.
6.  Fail safely or request clarification if the required context still
    cannot fit.

Never use character count as a substitute for token counting.

## 9. Context overflow and compaction

``` mermaid
flowchart TD
    A["New user message"] --> B["Load conversation state"]
    B --> C["Calculate token usage"]
    C --> D{"Within input budget?"}
    D -->|"Yes"| E["Build prompt and call LLM"]
    D -->|"No"| F["Trigger context compaction"]
    F --> G["Identify important facts and decisions"]
    G --> H["Summarize older messages"]
    H --> I["Preserve recent messages and active state"]
    I --> J["Remove redundant tool outputs"]
    J --> K["Retrieve relevant long-term memories"]
    K --> L["Rebuild and recount context"]
    L --> D
    E --> M["Execute tools or return answer"]
```

Compaction must preserve:

-   Important user constraints and preferences relevant to the task.
-   Architectural decisions and their rationale.
-   Active tasks and pending operations.
-   Facts needed to interpret references such as "that approach" or "the
    previous API".
-   Provenance links to original messages and documents where practical.

Compaction should not treat an old assistant-generated statement as
verified fact merely because it appears in a summary. Preserve source
and confidence information where possible.

## 10. Suggested project structure

``` text
knowledge-assistant/
|
|-- src/
|   |-- api/
|   |   `-- chat.py
|   |
|   |-- agent/
|   |   |-- orchestrator.py
|   |   |-- agent_loop.py
|   |   |-- tool_registry.py
|   |   `-- prompts.py
|   |
|   |-- tools/
|   |   |-- semantic_search.py
|   |   |-- rag_query.py
|   |   |-- memory_tools.py
|   |   `-- document_tools.py
|   |
|   |-- memory/
|   |   |-- short_term.py
|   |   |-- long_term.py
|   |   |-- memory_store.py
|   |   `-- memory_retriever.py
|   |
|   |-- context/
|   |   |-- context_manager.py
|   |   |-- token_counter.py
|   |   |-- summarizer.py
|   |   |-- context_selector.py
|   |   `-- compaction.py
|   |
|   |-- services/
|   |   |-- conversation_service.py
|   |   `-- llm_service.py
|   |
|   |-- repositories/
|   |   |-- conversation_repository.py
|   |   `-- memory_repository.py
|   |
|   `-- models/
|       |-- conversation.py
|       |-- message.py
|       |-- memory.py
|       `-- tool_result.py
|
|-- tests/
|   |-- agent/
|   |-- memory/
|   |-- context/
|   `-- tools/
|
|-- requirements.txt
`-- README.md
```

This is a proposed logical structure. The modules can initially be
implemented in a single deployable application; they do not need to
become separate microservices.

## 11. Suggested tool contracts

Start with a small, explicit tool set:

  -------------------------------------------------------------------------
Tool                                  Example responsibility
  ------------------------------------- -----------------------------------
`semantic_search(query, top_k)`       Search the existing knowledge index

`rag_query(query, source_ids)`        Answer using selected source
documents

`search_memory(query, scope)`         Retrieve relevant persistent
memories

`save_memory(content, metadata)`      Save a useful durable memory

`update_memory(memory_id, content)`   Update an existing memory

`get_document_details(document_id)`   Retrieve document metadata or
content
  -------------------------------------------------------------------------

Each tool should have:

-   A clear description and typed input schema.
-   Input validation.
-   A bounded execution time.
-   Structured output.
-   Error handling.
-   Authorization checks where required.
-   Logging and trace information.

Memory writes should follow an explicit policy. The LLM can propose a
memory update, but the application should validate whether the
information is appropriate to retain.

## 12. Implementation roadmap

  ------------------------------------------------------------------------
                         Phase Work item             Expected outcome
  ---------------------------- --------------------- ---------------------
                             1 Wrap semantic search  Existing Phase 1
                               and RAG as tools      capabilities are
                                                     callable

                             2 Implement agent loop  LLM can select and
                               and tool registry     invoke functions

                             3 Add conversation      Conversations survive
                               persistence           application restarts

                             4 Implement short-term  Relevant information
                               and long-term memory  can be reused

                             5 Implement token       Every LLM call
                               counting and context  receives bounded
                               building              context

                             6 Add summarization and Long conversations
                               compaction            remain coherent

                             7 Add observability and Tool usage, token
                               evaluation            consumption, latency,
                                                     and quality can be
                                                     measured
  ------------------------------------------------------------------------

## 13. Testing and acceptance criteria

### Function calling

-   [ ] The agent selects the appropriate function for a query.
-   [ ] Tool names and arguments are validated.
-   [ ] The agent can invoke multiple tools in one request.
-   [ ] Tool failures are handled without crashing the conversation.
-   [ ] The agent stops when it has enough information to answer.

### Memory

-   [ ] Conversation history survives application restarts.
-   [ ] Relevant memories can be retrieved in a new session.
-   [ ] Irrelevant memories are excluded from context.
-   [ ] Memory updates do not create uncontrolled duplicates.
-   [ ] Memory provenance and timestamps are retained.

### Context engineering

-   [ ] Token usage is measured before each LLM call.
-   [ ] Output capacity is reserved.
-   [ ] Long conversations trigger compaction.
-   [ ] Important decisions survive compaction.
-   [ ] Large tool results are compressed or retrieved on demand.
-   [ ] Context remains within the configured model limit.

### Grounding and observability

-   [ ] RAG answers include source references.
-   [ ] Retrieved evidence is distinguishable from conversation memory.
-   [ ] Tool calls and outcomes are traceable.
-   [ ] Token usage, latency, and errors are measured.
-   [ ] Summaries do not silently turn unsupported statements into
    facts.

## 14. Key architectural principles

1.  **The agent decides; the application executes.** The LLM requests
    tool calls, while the orchestrator validates and executes them.
2.  **Memory is not conversation history.** Short-term history supports
    continuity; long-term memory stores selected durable information.
3.  **Context is curated, not accumulated.** Each LLM call receives the
    most relevant information within a defined budget.
4.  **RAG evidence and conversational memory are different.** Previous
    decisions should not be presented as verified documentation.
5.  **Compaction must preserve meaning.** Important decisions,
    constraints, active work, and provenance should survive removal of
    older messages.
6.  **Start with a modular monolith.** Keep the responsibilities
    separate in code without introducing distributed-system complexity
    prematurely.

## 15. Final expected outcome

The completed Phase 2 assistant should behave as a stateful
conversational agent rather than a stateless question-answering
pipeline.

It should understand follow-up questions, dynamically call tools, reuse
Phase 1 retrieval capabilities, remember relevant information across
sessions, and remain coherent even when conversations exceed the
available context window.

**The core architectural separation is:**

-   Agent Orchestrator: decides what action to take.
-   Tool Executor: performs approved actions.
-   Memory Manager: decides what information to retain and retrieve.
-   Context Manager: decides what information enters each LLM request.
-   RAG and Semantic Search: provide grounded knowledge and evidence.
