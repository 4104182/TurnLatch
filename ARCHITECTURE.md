# Architecture and technical notes

```mermaid
flowchart TD
    A["Terminal input"] --> B{"Seen request ID?"}
    B -->|Yes| X["Ignore replay or reject conflict"]
    B -->|No| C["Record receipt, cancel old turn, advance revision"]
    C --> D{"Parse intent"}
    D -->|Reminder| E["Wait for edits"]
    D -->|Profile| F["Read or replace fact"]
    D -->|Chat| G["Recent messages and relevant facts"]
    G --> H{"Cloud enabled, complex and no context?"}
    H -->|Yes| I["Cloud LLM"]
    H -->|No| J["Local LLM"]
    I -->|Failure| J
    I --> K{"Revision still current?"}
    J --> K
    E --> K
    K -->|No| L["Discard"]
    K -->|Yes| M["Publish reply or save schedule under lock"]
    M -->|Schedule| N[("SQLite")]
    F --> N
    N --> O["Remove due row and print alert"]
```

## Why cancellation needs a second check

The coordinator uses a single lock per assistant. The order in which requests acquire it defines acceptance order. A new request records its ID, signals the previous event and advances a revision counter. Input parsing and immediate profile writes happen inside the lock. Slow inference and the three-second edit window happen outside it.

Suppose turn 8 plans a call at 6 PM. Turn 9 acquires the lock and changes it to 7 PM. Even if turn 8 already finished waiting, its revision check fails when it reacquires the lock. The check and database commit share one critical section. A model worker follows the same rule when publishing a reply. Cancellation saves work when possible. The revision test protects correctness even if a socket is blocked.

If turn 8 commits first, the edit replaces the same title's row. While that edit is pending, the timer skips the focused reminder. If the user stops the edit, the previous committed schedule remains. An alert already printed cannot be withdrawn. Independent simultaneous requests also compete for the single active turn. A production service would separate users and independently editable tasks.

## Action boundary and retries

Only the deterministic parser writes actions. A generated sentence cannot invoke a tool. Only trust the scheduler's confirmation and /list for action state. Corrections use the last focused title. A chat message or /new clears focus, so an ambiguous edit asks for the full request. The grammar supports English reminders with AM/PM, one preference, one city and one name. Free-form paraphrases can miss these rules.

An integrating client should reuse the same request_id in Assistant.submit on transport retries. The CLI assigns fresh IDs to separate lines. A receipt holds the ID and a SHA-256 digest of normalized input. A replay does not interrupt the active turn. Reusing an ID for another payload raises an error. Separate IDs with the same case-folded reminder title still share one active schedule.

The timer polls once a second and deletes due rows transactionally before printing. This favors at-most-once delivery. A crash after deletion can lose an alert. A crash after recording a receipt can lose pending work. Restart picks up committed overdue reminders. Check /list before explicitly resubmitting with a fresh ID. External actions would need durable job states, a transactional outbox, provider idempotency keys and reconciliation of unknown outcomes.

## Memory and routing

A prompt includes at most 11 earlier message entries plus the current input. Interrupted user text remains available for follow-up instructions. Partial replies never enter history. Updating a fact truncates previous messages to prevent an obsolete value from competing with the replacement. This sacrifices unrelated context. Direct recall uses SQLite. Other prompts retrieve profile keys using keywords. Profile data is plaintext on disk. Receipts grow without expiry. Use an ephemeral database for private experiments.

| Path | Benefit | Cost or limitation |
|---|---|---|
| Parser | Predictable local execution without inference | Limited phrasing |
| Local model | Offline after download, no API charges, context stays local | Hardware, cold starts and weaker reasoning |
| Cloud model | More capable model for complex prompts | Network latency, availability, current-message disclosure and usage charges |

Cloud routing requires explicit opt-in, a key, no previous messages or retrieved facts, and at least 35 words or a reasoning keyword such as “compare” or “debug”. This conservative policy keeps follow-ups local. A first message can still contain private information. The router does not detect all sensitive text.

The adapter buffers streaming deltas until the completion marker. It discards a broken stream and permits one cloud-to-local fallback for generation only. A socket timeout limits individual blocking reads, not total generation time. The current prototype starts one daemon thread per asynchronous request. For sustained load, bound worker count and queue depth, apply an overall deadline and move revision checks into transactional storage before adding multiple processes.
