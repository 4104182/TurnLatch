# Reliability evaluation · 28 December 2026

Python 3.14.7 on Linux. Run `python3 -m unittest -v` in this directory. All 14 tests passed in each of ten consecutive runs (0.621–0.625 seconds per suite). Tests shorten the three-second edit window to 60 ms. These timings measure the offline test harness, not inference latency.

| Experiment | Observed result | Remaining risk or next improvement |
|---|---|---|
| Generator ignored cancellation and yielded late text | No obsolete final answer or partial history entry | A blocked provider may continue consuming resources. Close transport on cancellation. |
| Edit 6 PM to 7 PM while waiting, then exercise stale worker separately | One confirmation and one row at 19:00. A stale revision with an unset cancellation signal was rejected. | Add process-crash tests before deployment. |
| Twelve callers released by a barrier | All 12 turns accepted. Only the last accepted title remained scheduled. | The winner depends on lock order. Test process-level contention with a shared revision store before scaling. |
| Thirty-two parallel submissions of one ID | One revision and 31 duplicates ignored | Add receipt retention and a durable status endpoint. |
| Repeated title, repeated timer tick, replay after delivery and ID conflict | One alert. Replayed ID ignored and changed payload rejected. | Cannot recover a lost console alert after deletion. |
| Edit after commit, then cancel. Stop before commit in a separate test | Existing row changed to 18:00, then disappeared. Stopped work saved nothing. | An already delivered alert is irreversible. |
| Mock SSE completion and truncated stream | Complete answer displayed. Missing end marker caused a visible error and discarded partial text. | Verify a live provider's event format and timeout behavior. |
| Simulated cloud disconnect and local timeout | Successful fallback returned only local text. With both providers down, an error appeared and profile updates still worked. | No live outage was induced. Add a circuit breaker for repeated failures. |
| Restart with corrected name, city and preference | All three recalled after conversation reset. Replaying the old name request left the correction intact. | Expand the grammar and add user-specific namespaces. |
| Inspect captured prompts and route selection | Corrected city included, superseded city excluded, follow-up retained prior query. Context-bearing and simple requests stayed local. | Measure relevance on paraphrases. |

## Manual evidence and limitations

The 43.8-second video renders the running CLI's input and output with captions. It uses an in-memory SQLite database and a scripted model. At about 16 seconds the schedule contains only the corrected time. The final scenes show corrected city, name and preference recall across resets.

This environment denied socket creation. Live Ollama and cloud inference, response quality, real network latency and API costs remain unverified. For a live smoke test, use the README setup, try a contextual follow-up, interrupt a longer answer, then stop the local provider and confirm that the CLI reports failure while /list remains usable. Check a real due-time alert with the terminal open. The automated timer test advances the clock directly.
