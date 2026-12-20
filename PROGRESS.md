# ORBIT progress

## Current release

- Prepared **v0.1.0** for public source distribution with a new README, banner, screenshot tour, architecture diagram, changelog and feedback templates. The offline replay demonstrates 12 recognized synthetic speech turns using an isolated demo profile.
- The public release contains source and a video. Build instructions are in the [manual](MANUAL.md). Review bundled component distribution terms before releasing prebuilt binaries. The project-wide license is undecided.

- Added **Review work** under Missed and **Ctrl+R**. It lists ended local sessions for open tasks over the last seven days. You can report a full, partial or skipped session. Approval records the time spent and optionally books the remainder locally. One undo restores the previous record and removes the new block and its reminder.
- Added **Ctrl+P** and **Show my progress** with a chart for each open task. The day and week plans, top suggestion and recommendations account for reported minutes and upcoming reservations. The original estimate, task status and deadline stay intact.
- Added **Find time** when an appointment or work move collides with a booking. You can narrow the search, pick a time by number or give an exact time. Every choice opens a new preview. Moves keep all waiting reminders with their lead times.
- Improved the conversation layout so the first row of a card stays visible. Added short spoken replies and a combined request such as “I did 15 minutes of DBMS. Reschedule the rest for tomorrow after 5 PM.” The illustrated offline guide beside the EXE now includes 12 screenshots.
- Passed **161 automated tests**, the dependency check, and four checks on the rebuilt Windows executable. The hands-free test used locally generated speech, including a conflict, a spoken choice, cancellation and a progress query. Verified 1,370 runtime files and retained the prior executable in the ignored build folder. A scan of 70 publishable files found no common credential patterns, email addresses or Windows profile paths. The local release is unsigned.
- A separate seeded simulation covered 300 days across Asia/Kolkata, Europe/London and America/New_York. It checked 264 replacement blocks and 815 alternatives against busy periods and tested grouped undo. No live accounts, personal tasks, real microphone or speaker output were used.

## Weekly planning release

- Rebuilt the Windows executable, verified 1,370 runtime files and retained the previous EXE in the ignored build directory. The installed executable returned exit code 0 on all four checks covering the desktop planner, three local voices, repeated dictation and the expanded hands-free exchange. The offline guide beside the EXE includes eight screenshots. A publication scan of 65 source and documentation files found no common credential patterns, email addresses or Windows user paths. The release is unsigned. No real microphone, speaker playback or connected account was used during these checks.

- Added a seven-day agenda under the calendar icon and Ctrl+7. Each day opens a fresh agenda. Task and routine lists show three items per page with record-specific actions. The worker checks the displayed version before handling a click, including when two tasks share a name.
- Added weekly scheduling with adjustable start times, an option to keep weekends free, deadline capacity checks, existing reservation accounting, and a single undo for the whole group. The planner handles up to 12 local blocks across the week and reports estimated minutes left over.
- Added daily, weekday, weekend and named-day reminders with time clarification, preview, pause, resume, cancellation and single-occurrence snooze. Missed days coalesce after quiet hours or shutdown. Recurrences do not create tasks or sync to providers.
- Added repeating local appointments over one to four weeks. Proposals list the dates to reserve and any conflicts to skip. Availability is rechecked before a grouped save. Optional linked alerts, future-only series cancellation and grouped undo are included.
- Extended the shared grammar with “the day after tomorrow”, “in three days”, compound durations, morning, afternoon and evening windows, flexible work requests without an exact time, and “what about” changes to appointment drafts.
- Passed **138 automated tests**, the desktop smoke workflow, dependency checks and an extended synthetic conversation through local speech recognition. It covers a wake phrase, a booking, a correction during speech, a repeating reminder, the week view and ending the conversation. Inspected rendered Qt panels using fictional tasks.
- A separate seeded simulation checked 180 scheduling windows across Asia/Kolkata, America/New_York and Europe/London. All 2,154 blocks respected the tested deadlines, spacing, busy intervals, planning hours, estimates, daily limits and weekend exclusions. Undo restored each original task set. These tests use simulated calendars.

## Previous release

- Reviewed README material from 118 related repositories and selected 100 distinct projects across ten areas. [Research notes](RESEARCH.md) give a feature comparison, links, design decisions and ten research papers. This was a documentation and literature review. The other applications were not benchmarked.
- Added a shared Windows microphone selector, a 12-second isolated input and wake test, local voice model status, adjustable pause detection and follow-up duration. **Check local AI** succeeded against the installed Qwen model. A second test asked about a fictional pet across two turns and received the correct name.
- Moved local chat and optional suggestion inference off the planner thread. During a slow reply a newer command can take priority. The app discards superseded answers and proposals. Natural interruption can also cancel a model turn before speech begins.
- Added Quick Start, keyboard command recall, day and free-time cards, context-sensitive controls, short spoken agenda summaries, deadlines by day, relative reminders and previews for conversational deadlines. Corrected AM parsing, noon, spoken durations, sub-minute event boundaries and UTC calendar display. A reminder no longer takes over a recently selected task during a conversation.
- Added **Plan my day** with up to three proposed blocks, deadline and priority ranking, five-minute gaps, renewed availability checks and one-step undo. These plans are stored locally. Personal appointments stay protected. Tested a batch planned around the three-hour movie.
- Added local focus and break timers with conflict checks, pause, resume, restart recovery and completed-minute totals. Timers can use the matching active work session and do not change task status. A hidden panel stops its countdown repaint timer.
- Added follow-up times for unfinished reminders. A live Qwen trial exposed copied instruction verbs. Corrected both “Track physics notes” and “log practice piano”, then verified the cleaned proposals with the installed model. “Remember to buy fruit” now produces a task preview even offline. No test proposal was accepted in the real model trial.
- Ran a repeatable offline simulation of 360 days with 887 scheduled blocks across Asia/Kolkata, Europe/Paris and America/Chicago, including randomly overlapping UTC intervals. Verified time windows, deadline bounds, minimum gaps, conflict checks and all-or-nothing undo. The simulation is in the regular test suite.
- The current build passed **110 automated tests**, dependency consistency checks and a source smoke test. Inspected the Qt start panel, agenda, free-time, timer, plan and input layouts using fictional data. Earlier test counts and resource samples below describe their respective milestones.
- Rebuilt the Windows executable and compared all 1,370 runtime files with the existing installation. The only ZIP metadata difference had identical library contents. All four checks on the final installed executable exited 0. They covered the task and calendar workflow, grouped day-plan undo, focus controls, three neural voices, synthetic wake and interruption with a forced primary miss, and six sequential synthetic dictations. No personal microphone, speaker playback or live calendar was used.
- Read the [everyday guide](GUIDE.md) or open **Start here.html** beside the packaged EXE for a tour with screenshots. Use **Quit ORBIT** before launching the replacement executable.

## Completed
- Reviewed the complete specification and provider documentation. Defined the architecture, local privacy boundaries and milestone tests.

- Milestone 1 passed four fixed-clock tests for task operations, confirmation, ambiguity, date handling and undo.

- Milestone 2 passed nine tests total, including the Wednesday exchange, offline wording, session movement, briefing, quiet hours, recovery, Hinglish and snooze.

- Milestone 3 passed 17 tests total, including simulated Notion and Google writes, pagination, ownership, uncertain creates, sync conflict review and opt-in isolation.

- Milestone 4 passed 19 tests total. Offscreen Qt verified entry, tray menu, collapse, settings, anchor state and transcript review. Speech download and CUDA failures used test doubles. Inspected rendered layouts with Segoe UI.

- Milestone 5 completed. The final local suite passed **25 tests**. The source and frozen smoke runs exited 0. Both exercised a disposable Qt profile, typed task creation and the bundled voice activity detector on silence. Dependency consistency passed.
- Ran the interactive Windows native test. The tray icon, native shortcut registration, window filter, typed input, Escape and Windows SAPI speech rendered to memory passed. The packaged EXE started in the local personal profile and remained responsive. A ten-second idle sample used 78 MiB working set, 40.3 MiB private memory and 187.5 ms CPU time across 16 logical processors. This is a short sample with no speech model loaded.
- Built **dist/ORBIT/ORBIT.exe** and verified all 995 entries of **dist/ORBIT-Windows-x64.zip**. The portable ZIP is approximately 131.4 MiB. Keep the EXE and _internal folder together. The build is unsigned.
- Documented PowerShell setup and provider onboarding. Added a pinned Windows CI workflow. A local Git inclusion preview listed 31 files. A scan for common token formats, email addresses and local user paths found no matches. No commit, publication or push was performed.

## Dictated time correction
- Reproduced the rejected “Friday at 5 p.m.” transcript. Fixed dotted and spaced AM/PM, including spoken hours, for deadlines, reminders and work sessions. If an AM/PM clarification is needed after a weekday and hour, the next full time can complete the draft without changing a previously selected task.
- All 32 tests passed. Source and packaged smoke tests submitted the original dictated assignment and “Move it to 8 p.m.” in an isolated profile. Both passed. This tests the reviewed text after transcription without recording microphone input. Restart ORBIT to load the updated executable.

## Repeated microphone use
- Reproduced a hang during the second CUDA-enabled transcription after the first request fell back to CPU. Tested with the installed Whisper Base model and offline speech synthesized in memory. No microphone recording was made.
- Isolated Whisper in a reusable process, kept the CPU fallback for the rest of the launch and added automatic recovery, a visible Cancel button and request-specific handling of late completions.
- All 35 automated tests passed, including a deliberately stalled decoder, repeated capture, cancellation, silence, late responses and recovery. The revised engine completed 12 consecutive synthetic transcriptions. Source and packaged panel checks each processed six synthetic utterances with the installed model.

## Conversational replies and offline voice
- Task updates now acknowledge the specific edit. The panel and speaker omit internal IDs, default project labels and empty estimates. Ambiguous matches and sync conflicts use numbered choices. Short deadlines and names also appear in the next-action card. The narrow dictated pattern “to college, you Friday at 5pm” is recognized on add. Display cleanup for older titles leaves stored data untouched.
- Added offline voice selection, Warm, Bright and Natural styles, and a preview button. Microsoft Zira is preferred where installed. The app serializes spoken responses and escapes task content before speech synthesis. An existing preference to disable spoken responses is respected.
- All 39 tests passed. Rendered samples for all three styles with Microsoft Zira and inspected the Voice settings panel. The installed executable passed both the task update smoke test and six synthetic Warm-voice transcription cycles. The best delivery is a personal preference and can be changed without affecting the Windows default.

## Local neural speech
- Installed the verified Kokoro English v1.0 FP16 model and voice vectors in the personal profile. The app supports Heart, Bella and Sarah with three delivery speeds. The previous automatic female voice preference now selects Heart when installed. Explicit Windows voice choices and the spoken-replies switch are preserved.
- Added an opt-in installer with progress and SHA-256 validation, on-demand CPU inference, device-rate conversion, microphone interruption, idle release and Windows speech fallback. The offline inference path uses ONNX Runtime and eSpeak NG. Other machines can install the weights in Voice settings.
- All 44 automated tests and pip consistency checks passed. The installed executable passed the command smoke check, silent synthesis for all three voices and the six-turn dictation check. Whisper transcribed all three samples with the correct Friday 8 PM deadline. In one CPU sample run, Heart took 3.05 seconds including startup to generate 6.8 seconds of speech. Bella and Sarah each took about 1.5 seconds with the model loaded. Playback on the user's speakers and preferred delivery remain listening checks.

## Fixed appointments in conversation
- Added a local interpreter for appointments with a day, start and duration or end. It remembers incomplete details for five minutes, accepts a revised time and asks for confirmation. No language model or provider is required.
- Confirmed events block work suggestions without creating tasks or changing deadlines. ORBIT checks for overlaps at preview and confirmation. Users can review a day's schedule, move or cancel an event, set and snooze a reminder, and undo local changes.
- All 62 automated tests passed, including the two-message movie example, combined and shortened phrasing, conflicts, corrections, expiration, reminder changes and simulated Google availability. Both the staged and installed desktop executables passed the offscreen conversation test. The test entered reviewed text without recording speech or accessing the personal profile.

## Hands-free conversation and desktop redesign
- Installed the verified English Zipformer int8 wake pack alongside the local voice models. Added opt-in “Hey Orbit” activation, automatic English voice turns, interruptions, a 12-second follow-up window, quiet timeout, tray mic switch, lock notification handling and shared cancellable playback for Windows voices and Kokoro. No personal preferences were changed.
- Redesigned the 48-pixel companion and conversation panel with an illustrated next-action card, animated voice states, selectable chat bubbles and contextual confirmation buttons. Inspected offscreen renders with Segoe UI. The orb is static while waiting for the wake phrase.
- Added contextual corrections, spoken numbered choices, repeat, and optional bounded local chat. Verified two chat turns with the installed Ollama model on loopback. A temporary server used for that check was stopped. Run Ollama to use optional chat.
- All 72 tests passed, including echo rejection with synthetic frames, cancellation of stale approvals, lock handling and the tray switch. Dependency consistency and the native Windows tray, shortcut, lock registration and silent SAPI checks passed.
- Both the staged and installed Windows executables passed smoke, six repeated synthetic manual dictation turns and the hands-free check. The voice test used synthetic speech to wake ORBIT, interrupt a response, supply the movie duration, move the preview, confirm and end the chat. No speaker or physical microphone was used.
- In a standalone process, replaying one minute of quiet synthetic noise used 0.94 CPU seconds, with zero detections and approximately 120 MiB total working set including Python and the local inference libraries. This does not measure full desktop resource use or actual microphone conditions.

## Wake reliability and normal conversation
- Reproduced the “You are bit tomorrow I have a movie at 1 p.m.” failure. Corrected the leading address for this appointment pattern in both input paths. The planner asks about duration without contacting a model.
- Added alternate wake phrase tokenizations, an input level display, a silent-input warning and a **Start chat** control. Optional local Whisper checks can catch missed stand-alone greetings. The extra pass discards its transcript and can only start listening. It cannot submit a command. It is off by default because it transcribes short ambient speech locally.
- Ordinary conversation now falls through to chat when enabled. If the Ollama service is stopped, the first local AI request can start it from the standard Windows installation on loopback. Verified a real two-turn local chat from a stopped server. The server was left available.
- All 80 tests passed. A separate test disabled primary detection and played in-memory samples from three voices through the backup path. It accepted nine wake samples and rejected six similar-sounding controls. These are synthetic checks, not a real-world accuracy measure.
- Installed the updated executable and verified its smoke, hands-free and repeated dictation checks with exit code 0. The hands-free check now includes a forced primary miss and a real Whisper backup activation. Restart the older running copy from the tray to load the changes.

## Pending live verification
- Enable the wake switch when ready. Try a wake phrase on its own, a one-breath command, a correction during a reply, speaker echo with and without headphones, and the tray switch. Verify the Windows mic indicator clears on lock, disable and quit.
- Connect a dedicated Notion Tasks source through Settings. Verify read access, map all six fields, enable sync, add Due to Notion Calendar and move one deadline there. Refresh ORBIT and confirm it changes once. Edit both copies before refresh and review the conflict.
- If Google is the intended provider, sign in with a desktop client and select calendars. Try the Wednesday conversation with Thursday 6–7 PM busy. Verify only the approved 7–8 PM event appears, then move and remove it independently of the deadline. Try a network outage and refresh.
- Select Follow Notion Calendar, then move, resize, minimize and switch focus on the installed app. Check a second monitor and mixed scaling if available. Test Ctrl+Alt+O with a tap and a hold. Verify actual notification delivery after sleep and the optional startup toggle on sign-in.
- Verify repeated physical microphone presses with English and Hinglish, and GPU acceleration on an installation with working CUDA libraries. The synthetic tests verified the CPU fallback and text delivery. Planner suggestions, local casual chat and the fixed diagnostic prompt have passed targeted checks with the installed model. Unfamiliar phrasing still needs individual review.
- Check the current [Windows workflow](https://github.com/siddhantsurwade/orbit-ai-assistant/actions/workflows/windows.yml) for fresh-checkout build results. Local checks and live verification have separate scopes.

## Known issues
- Reviews cover local ended sessions linked to open tasks. They exclude external calendar sessions and fixed appointments. A reviewed block becomes history. Only the latest edit can be undone. The report uses the minutes you supply. Timer completion alone does not credit a task.
- Automatic replacement searches use a single day from 8 AM to 10 PM and need a continuous gap. A no-fit preview can still log work without creating a booking. Alternative choices use five-minute start times. Connected availability depends on the provider responding.
- Weekly scheduling uses a bounded greedy search. A different order can sometimes fit more work. The allocator does not infer school hours, commute time or personal days off. Give an explicit start time or keep weekends free when needed.
- Repeating reminders use the creation time zone and a single next delivery. A delayed restart summarizes missed days. Hourly, monthly and alternating-week schedules are unsupported.
- Recurring appointments are finite local groups of one to four weeks. They do not renew automatically or create Google events. They cannot cross midnight.
- The local day planner proposes a bounded first work session per selected task. It cannot guarantee that an entire project fits. External calendar titles do not appear in the agenda. The free-time display explicitly labels local-only checks.
- Cancelling local AI immediately ignores the answer. A running request in Ollama can still consume resources until it returns. The built-in speech and planner grammars do not cover every phrase or accent.
- The focus total counts completed timer lengths, including time while the PC was asleep. It does not measure actual attention. Quiet hours and system notification restrictions still apply.
- Wake detection is English-only and does not authenticate speakers. Anyone nearby can give commands. The echo filter may miss speech in a loud room or respond to background audio. Headphones or the wake-phrase-only interruption option can help. In a synthetic sample one deliberately paused “Hey, Orbit” from Zira was missed. Real-room recognition remains unverified.
- Fixed appointments currently support one day per event. Overnight requests need separate entries. Schedule listings include ORBIT records. Other Google events appear only as availability constraints. In local mode, ORBIT cannot detect outside commitments.
- No live account credentials were used during testing. Whisper was already installed. The requested Kokoro pack was downloaded and verified separately. Its selected voices are English-only. Real microphone accuracy and GPU resource use remain unmeasured. The built-in command grammar is limited. Calendar provider support for real events currently covers Google only.
- Pin anywhere is the default. Local alerts need the app running and the PC awake. Windows can suppress notifications. The optional Notion and Google requests share a serial worker with commands and reminders, so a slow provider or OAuth authorization may delay replies or alerts while the interface remains usable.
- Notion checks the remote edit timestamp immediately before writing. A simultaneous edit inside that short window can still race. Multiple indistinguishable pages after a lost response require manual review. Google session edits made externally are checked when ORBIT next writes to the event. Deleted events cannot be restored by undo once removal is acknowledged.

## Next milestone
- Test catch-up conversations with natural pauses, several similarly named assignments and a changing timetable. Evaluate custom study hours and splitting long catch-up sessions across multiple gaps.
- Test a real week of short deadlines, partial estimates and late timetable changes. Compare the proposed sessions with the user's preferred hours before expanding scheduling rules.
- Test the input meter, keyword and interruption controls with real speech in a quiet and a noisy room. Record accuracy and latency with consent. Compare the default and chosen microphone before adjusting detection thresholds.
- Tune the wake phrase and interruption timing with the user's actual microphone and speaker layout.
- Verify appointment dictation and follow-up timing with a physical microphone. Test a fixed event against a busy interval on a user-selected calendar.
- Run the live acceptance checklist with user-selected providers and voice model. Record provider-specific issues and measure transcription latency on CPU and CUDA.
