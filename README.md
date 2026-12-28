# TurnLatch

**An interruptible Python assistant that checks whether a request is still current before it acts.**

Ask TurnLatch to remind you to call Rahul at 6 PM. While the reminder is pending, type “Actually, make that 7 PM.” TurnLatch keeps the task, replaces the time, and saves one reminder. The same check prevents a late model response from appearing after you change the subject.

[Watch the 44-second demo](demo.mp4) · [Explore the architecture](ARCHITECTURE.md) · [Read the reliability report](TESTING.md)

[![TurnLatch terminal showing a pending 6 PM reminder interrupted and replaced by a single 7 PM reminder](preview.png)](demo.mp4)

## Quick start

Use Python 3.10 or newer with SQLite and the IANA time zone database. On systems missing time zone data, install it with `python3 -m pip install tzdata`. The rest of the application uses the Python standard library.

```sh
git clone https://github.com/Dewolf1/TurnLatch.git
cd TurnLatch
```

### Try it offline

Run the following in Bash or Zsh. No model download or credentials are needed.

```sh
TURNLATCH_MODE=demo TURNLATCH_DB=:memory: python3 turnlatch.py
```

The demo uses a scripted reply for free-form chat. The scheduler, cancellation logic and SQLite queries all run locally. The in-memory database disappears when you exit.

1. Type `Remind me to call Rahul at 6 PM` and press Enter.
2. Within three seconds, send `Actually, make that 7 PM`.
3. Wait for **Scheduled**, then type `/list`. You should see `call Rahul at 19:00 IST`.

If you miss the three-second window, the edit still updates the saved reminder while it remains in focus. Use `Cancel it` to remove it.

### Chat with a local model

Start [Ollama](https://ollama.com/) and run these commands in a fresh terminal from the repository root.

```sh
ollama pull qwen2.5:1.5b
python3 turnlatch.py
```

If the local server is offline, run `ollama serve` in a separate terminal. Try asking “Explain caching in five paragraphs” and immediately follow with “Actually, give me a one-line analogy.” The terminal accepts input throughout generation. TurnLatch buffers the stream until completion so an interrupted answer leaves no partial text in the conversation.

## How interruptions work

Each accepted input gets a revision number. A new input signals the previous worker to stop. A slow worker can miss that signal, so it must also check its revision while holding the same lock used to accept new input.

```mermaid
sequenceDiagram
    participant U as User
    participant C as Coordinator
    participant W as Reminder workers
    participant D as SQLite
    U->>C: Call Rahul at 6 PM
    C->>W: Start revision 1
    U->>C: Actually, make that 7 PM
    C->>W: Cancel 1 and start 2
    W-->>C: Late result for revision 1
    C-->>C: Discard stale result
    W->>C: Revision 2 ready
    C->>D: Save one reminder for 7 PM
    C-->>U: Scheduled
```

- **Ordering** follows lock acquisition. Concurrent requests share a single active turn.
- **Replay protection** uses a persistent request ID and input digest. Clients can pass `request_id` to `Assistant.submit()` when retrying. The CLI assigns a fresh ID to each line.
- **Action safety** comes from a small command parser. Model output has no permission to run tools or write reminders.
- **Delivery** uses a one-second polling loop. The timer removes a due row before printing the alert. A crash between those steps can lose an alert.

See [Architecture](ARCHITECTURE.md) for the commit boundary, race conditions and recovery trade-offs.

## Commands and memory

| Input | Result |
| --- | --- |
| `/stop` | Interrupt pending work and clear reminder focus. Saved reminders remain. |
| `/new` | Start a fresh conversation while retaining saved facts and reminders. |
| `/list` | Show committed reminders. Like any new input, this interrupts pending work. |
| `/quit` | Exit the CLI. Overdue saved reminders are checked on the next launch. |

Recent messages stay in memory. The prompt can include up to 11 earlier messages. SQLite stores the current name, city and preference. Saving a fact clears older conversation entries to prevent stale details from competing with the correction.

| Save or correct | Ask after `/new` | Expected value |
| --- | --- | --- |
| `My name is Adeeb` | `What is my name?` | Adeeb |
| `I live in Mumbai` followed by `Actually, I live in Delhi` | `Where do I live?` | Delhi |
| `I prefer tea` | `What do I prefer?` | tea |

For a contextual example, ask “Suggest nearby walks” after saving a city. TurnLatch includes the city in the local model prompt. It has no live location feed.

## Inference and privacy

Local inference is the default. An optional cloud model can handle a complex first message when there is no chat history or relevant saved profile data. The router looks for reasoning keywords or at least 35 words. A failed cloud stream gets one local fallback. Scheduling and profile commands never need a model.

| Environment variable | Default or purpose |
| --- | --- |
| `TURNLATCH_MODE` | Leave unset for live inference. Set to `demo` for a scripted reply. |
| `TURNLATCH_DB` | `turnlatch.db` in the working directory. Use `:memory:` for temporary storage. |
| `LOCAL_URL` / `LOCAL_MODEL` | `http://127.0.0.1:11434/v1` / `qwen2.5:1.5b` |
| `ALLOW_CLOUD` / `CLOUD_API_KEY` | Cloud routing requires both `ALLOW_CLOUD=1` and a nonempty key. |
| `CLOUD_URL` / `CLOUD_MODEL` | `https://api.openai.com/v1` / `gpt-4o-mini` |

Use an OpenAI-compatible streaming chat endpoint. Supply credentials through the process environment. An eligible cloud request includes the current message and can incur charges. Keep cloud routing disabled for sensitive conversations. Local SQLite data is plaintext.

## Tests

```sh
python3 -m unittest -v
```

The 14 offline tests cover simultaneous requests, a worker that ignores cancellation, duplicate retries, reminder edits, memory across restarts, truncated streams and provider failures. Mocked providers let the suite run without credentials. Live model quality and latency remain unverified.

| File | Responsibility |
| --- | --- |
| [turnlatch.py](turnlatch.py) | Terminal loop, turn ordering, memory, reminder scheduling and alerts |
| [models.py](models.py) | Routing policy and streaming model client |
| [test_turnlatch.py](test_turnlatch.py) | Concurrency, recovery and persistence checks |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Commit boundary, race conditions, retry and routing notes |
| [TESTING.md](TESTING.md) | Offline reliability evaluation and unverified live checks |

## Scope

TurnLatch supports one user and one process per database. Reminder times use the next occurrence of the supplied AM/PM time in India. Each normalized title has one active schedule. Keep the terminal open for on-time alerts. The parser recognizes a limited set of English phrases, and an alert already printed cannot be recalled.

## Contributing

Contributions are welcome. Pick an open issue labeled [`good first issue`](https://github.com/Dewolf1/TurnLatch/labels/good%20first%20issue), [`bug`](https://github.com/Dewolf1/TurnLatch/labels/bug), or [`enhancement`](https://github.com/Dewolf1/TurnLatch/labels/enhancement) to get started.

1. Read [ARCHITECTURE.md](ARCHITECTURE.md) before changing locking, cancellation, or reminder scheduling behavior.
2. Keep changes focused and preserve offline testability.
3. Add or update tests in [test_turnlatch.py](test_turnlatch.py) and run `python3 -m unittest -v` from the repository root (no API key or model download required).
