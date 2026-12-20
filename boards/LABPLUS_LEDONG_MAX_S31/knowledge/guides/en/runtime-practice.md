# Scheduling work

Start with one loop using `time.ticks_ms()` and `time.ticks_diff()`. Do a small amount of work at each step.

Use [local rules](example:local_rule) for debounced events, [coroutines](example:async_tasks) for different periods and [threads](example:thread_result) for independent work. Blocking calls still delay a cooperative loop. Keep locks short and assign a single owner to each device. [Inspect memory](example:heap_watch) before adding buffers. Reuse models and clients. Release resources on exit.
