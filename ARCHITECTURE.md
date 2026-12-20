# ORBIT architecture and release plan

ORBIT is a single-user Windows 11 tray application. The first launch uses the local profile and Asia/Kolkata. A second, isolated demo profile never connects to accounts.

## Schedule recovery roadmap

1. Track explicit work on ended local sessions. Keep the original task estimate, deadline and appointment history intact. Check partial credit, duplicate titles, stale confirmations, conflict detection, restart and grouped undo in SQLite.
2. Resolve appointment collisions through a time-limited conversation. Search nearby openings only on request. Recheck local and selected calendar availability at confirmation and test changes during review.
3. Show session review, progress and choices in the chat. Exercise keyboard, card and spoken paths with disposable profiles. Inspect rendered screens, rebuild the Windows bundle and verify the packaged checks and archives.

## Boundaries

Fixed appointments use the same busy intervals, alerts, undo and optional Google transport as work sessions. A fixed session has no associated task. Its reminders reference the session directly. The local interpreter keeps one incomplete proposal in memory for five minutes and discards it on a different command. The planner checks the exact interval at preview and confirmation. A collision opens a choice of next steps. Only an explicit follow-up starts an alternative search.

- `alternatives.py` ranks five-minute starts by distance from the requested time, then selects up to three nonoverlapping options. A selection creates a preview. Calendar changes and expired or modified record snapshots invalidate the choice. Moving a session moves all waiting linked alerts with their lead times in one transaction.
- `recovery.py` keeps the original local session as history. An approved review adds the optional integer `worked` to that session. Zero means explicitly skipped. Absence means unreviewed. The same SQLite change can include a new local work block and a reminder. Undo restores the entire prior public record and keeps current provider metadata. No schema migration or provider fields are required.
- `effort.py` computes reported minutes, future reservations up to the deadline and estimated work still to plan in a single pass over sessions. The overview, daily and weekly allocation, recommendations, review and progress views use this calculation. Unestimated tasks get a 25-minute starter block until booked or credited. Focus timer totals are independent.

- PySide6 renders a 48 logical pixel orb, a small conversation panel and settings. A Windows foreground-window check follows Notion Calendar. Windows hotkeys and tray controls work while collapsed. Animation runs during active voice turns. Waiting for the wake phrase uses a static indicator.
- A serial worker owns the conversation, SQLite changes, planning, reminders and account requests. Network calls have timeouts. Audio capture, model loading and offline speech use separate workers. Qt receives text and plain data by signals. No recording files, web views, shell commands from user input or cloud inference.
- The command interpreter resolves a constrained action vocabulary, dates, a current task and a pending confirmation. Only explicit user input enters this interpreter. Remote titles are display data. Ambiguity requires a selection. A confirmed work session has its own identity, start, duration, reminder and optional remote event ID. It never edits a task deadline.
- SQLite stores per-user settings, task and session records, alerts, rollback snapshots and durable sync state. A dirty record is the outbox. A remote revision is its comparison point. Tombstones preserve identity. Undo must check for changed data before applying a compensating edit. Timestamps represent local calendar dates or offset-aware instants.
- Notion tasks use one selected data source and existing properties. Optional Google Calendar supplies busy intervals and receives explicitly approved sessions, with fresh availability checks, deterministic IDs and ownership checks. Offline time is unknown. Calendar confirmation wording requires provider acknowledgment. Credentials live in Windows Credential Manager.
- On the target 16 GB laptop, default to a small multilingual Whisper model on demand, CPU int8 with limited threads, optional CUDA float16 and fallback. Unload when idle. No resident language model is required.
- Spoken replies run on a serial narration thread. Optional Kokoro v1.0 FP16 uses the bundled eSpeak NG phonetic front end and ONNX Runtime on CPU with four threads. It checks pinned model hashes before loading, synthesizes 24 kHz English in chunks and converts to the playback device rate in memory. The interface can interrupt a reply to take dictation. The app releases the inference session after roughly three to four idle minutes. SAPI handles fallback independently of the model.
- Dictation uses a dedicated capture thread and a reusable child process for Whisper. Raw audio travels only over an in-memory local pipe. The decoder has a 12-second CUDA limit and a 25-second CPU limit. A failed GPU worker is discarded before retrying the same audio on CPU. This launch then stays on CPU. The panel tracks each recording separately, discards stale completions and resets its controls on cancellation, timeout, silence or error.

## Milestones and exit tests

1. SQLite, commands and conversation. Run fixed-clock task, disambiguation, confirmation and undo tests.
2. Planner, briefings, alerts and sessions. Run the Wednesday conversation, calendar gaps, rollover and recovery tests.
3. Notion and Google. Exercise HTTP contracts, permissions, retries, identity, pagination, concurrent edits and duplicate protection with simulated services.
4. Windows shell and local speech. Check typing, tray, interaction, settings, transcript review, fallback and demo isolation.
5. Distribution. Run the entire suite, freeze a windowed executable, launch it against isolated storage, review publishable files and document reproducible setup and live checks.

## Hands-free extension

The primary detector accepts several tokenizations of the wake phrase. Start chat enters the same listening state without a keyword and discards earlier mic samples. A separate opt-in CPU check uses the serial Whisper worker for short, isolated greetings. This pathway passes only a wake decision to the listener. It has no planner or chat access. The input meter receives peak levels without raw audio.

After the deterministic planner, casual speech goes to local chat if enabled. Structured suggestions are reserved for planning language when both options are on. A refused loopback connection can start the installed Ollama executable locally on demand. A running service is reused.

1. Verify the local, single-threaded Zipformer keyword engine with in-memory positive and negative examples. Keep the mic opt-in, independent of sign-in startup.
2. Use a single audio reader, a bounded rolling buffer, active-turn Silero voice detection and the existing cancellable Whisper process. During replies compare input against outgoing speech samples. Test interruption, timeouts, silence, playback leakage and replies spoken without the wake phrase.
3. Keep task focus, event drafts and confirmation authority in the serial planner. A live conversation can request a repeat, revise a preview, confirm or end. Drop outstanding confirmations on conversation end. Test the entire exchange against disposable storage.
4. Surface armed, listening, working and speaking states on the orb and panel. Provide controls to interrupt, end a turn and release the microphone. Inspect rendered layouts and test keyboard and tray operation.
5. Build and test with isolated storage and synthetic input. Reserve microphone accuracy, loudspeaker acoustics and provider access for live checks.

## Reliability roadmap

1. Route manual and live audio through one input selector. Verify the selected device and run a short, isolated keyword test with no route to the planner.
2. Keep reminders and task requests responsive during casual model replies. Test out-of-order completions and conversation cancellation.
3. Verify the packaged build with synthetic audio, refresh the release archives and document everyday use and limits.

## Day planning and active work

The UI sends keyboard and reviewed or live transcripts to one command router. The GUI only displays state and runs the visible countdown. The serial worker owns SQLite, selections, proposals and approval. Network requests to providers are still serialized on that worker. A separate daemon handles local language model inference. It receives an immutable command string and a copy of the limited chat context. There is at most one in-flight request and one replaceable queued request. Cancellation invalidates its result. It cannot forcibly stop work already running inside Ollama. A late answer cannot create a proposal or update chat memory after cancellation.

- **Input.** The shared microphone selector resolves a device by name and host API on every new stream. The input test owns the device temporarily and sends levels and keyword outcomes to Settings. It has no planner callback. Follow-up silence and sentence pauses have separate thresholds. A natural interruption can replace an unfinished model turn while the deterministic planner remains available.
- **Agenda.** Deadlines and alerts are points in time. Only active timers, scheduled sessions, appointments and known external busy periods reserve time. A day query returns a plain transcript, a bounded spatial layout for short lists and a spoken summary of at most three items. Unrecognized dates and incomplete ranges require clarification. A recent availability question can be reused only for a restricted, read-only follow-up.
- **Day plan.** The planner ranks eligible tasks by imminent deadline and then priority. A greedy gap search rounds starts up to five-minute boundaries and reserves five minutes between its proposed blocks. It checks tasks, time zone, selected calendar and availability again before storing a group. One transaction inserts all local blocks and their shared undo record. Existing events and external calendars are never modified by a day plan.
- **Focus.** Timers store an absolute finish timestamp or paused seconds in preferences. A precise one-shot and the ordinary reminder tick converge on the same completion check. A running timer participates in the busy calculation. A work timer may use its own active work session if it fits. The visible countdown stops repainting when the panel is hidden. A timer is independent of task completion, undo and calendar writes.
- **Tests.** Fixed-clock cases cover missed notifications, day boundaries, provider failures, stale proposals, and grouped undo. Offscreen Qt tests check task recovery, interruptions, cancellation and settings without opening a microphone. The Windows smoke scenario drives the same actions through the packaged panel.

## Weekly planning

1. Extend the shared date grammar and store repeating reminders as independent local records. Test short replies, weekday boundaries, quiet hours, snoozing and recovery after a missed day.
2. Share the existing busy-period and deadline checks with a multi-day planner. Test the scheduling limits and require a fresh availability check before saving a group.
3. Add a keyboard-accessible week view to the panel. Exercise it in a disposable desktop profile, then rebuild and verify the Windows distribution.

The week view uses the same day rows as the agenda. Day buttons request a date from the planner again. Task and routine cards pass a typed action with the displayed SQLite record snapshot back to the worker. A change invalidates an old card. The title never becomes an executable command. The UI creates only three item rows per page.

The weekly allocator estimates remaining capacity before a deadline, subtracts already reserved work, and checks calendar availability at proposal and confirmation. Only the local store receives a batch. One change group supports a single undo. This is a greedy schedule with a daily and weekly block budget. It does not guarantee optimal packing.

A repeating reminder has one local routine record. Its next timestamp advances after delivery and remains anchored to the original timezone. A missed occurrence is summarized once on return. During a daylight saving gap the clock moves forward and a repeated hour uses the first occurrence. A repeating appointment instead creates a finite set of fixed local sessions linked by a series identifier. Busy dates are named before confirmation. If the set of conflicts changes at confirmation the whole write is refused.

## Integration references

- [Notion Calendar database dates](https://www.notion.com/help/use-notion-calendar-with-notion) and [local API scope](https://www.notion.com/help/notion-calendar-connections)
- [Notion data sources](https://developers.notion.com/reference/query-a-data-source) and [page changes](https://developers.notion.com/reference/patch-page)
- [Google free/busy](https://developers.google.com/workspace/calendar/api/v3/reference/freebusy/query), [event creation](https://developers.google.com/workspace/calendar/api/guides/create-events) and [desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app)
