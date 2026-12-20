# ORBIT manual for Windows 11

For a new checkout, [install from source](#install-from-source) first. See the [everyday guide](GUIDE.md) for a walkthrough and the [research notes](RESEARCH.md) for background.

A small desktop planner with a floating orb, local SQLite storage and optional voice, Notion and Google Calendar connections. No account, model download, hosted backend or paid API is needed for typing, planning and local reminders.

## Start the built app

In this workspace, open **dist → ORBIT** and double-click **ORBIT.exe**. Keep the adjacent **_internal** folder with the executable. If you have the portable ZIP, extract everything first. This is an unsigned local build.

From PowerShell in the project folder, run

```powershell
.\dist\ORBIT\ORBIT.exe
```

1. Click the orb or tap **Ctrl+Alt+O**. Type a request, then press Enter. Press Escape to collapse. The tray icon stays active. Use its **Quit ORBIT** action to stop the app.
2. Drag to pin anywhere. For calendar anchoring, choose **Settings → General → Follow Notion Calendar** and save. The orb follows the active Windows desktop app and hides when it loses focus. The browser version cannot be anchored. Pinning is the initial default, so you can use the app before configuring Calendar.
3. Select the time zone, briefing time, notifications, quiet hours, shortcut and optional sign-in launch in **General**. Time zones use IANA names. The default is **Asia/Kolkata**. A shortcut needs a modifier and a letter or digit.
4. Start with the examples below. Type **help** for more. Single-task results set the current task. Use a task name or say **it**. When names overlap, ORBIT asks you to choose a number. The panel keeps up to 80 messages in memory until you quit. Use **Up** and **Down** in the command box to recall and edit recent requests. **Ctrl+K** toggles Quick Start.

## When plans change

- **Ctrl+R** or **Missed → Review work** opens ended local work sessions from the last seven days. Choose one, then report all, part or none of the session. ORBIT waits for your approval. It keeps the task open.
- Try **“I did 15 minutes of DBMS. Reschedule the rest for tomorrow after 5 PM.”** Follow up with **“Move it to 8 PM”**, **“Log only”** or **“Yes, remind me 10 minutes before.”** A replacement block stays local. **Undo** reverses the latest review and its new booking together.
- **Ctrl+P** shows logged minutes, already booked time and work still to plan for each open task. A completed focus timer alone adds no credit. You decide how much you did.
- If an appointment overlaps a plan, ask **“Find another time.”** Pick a suggested start time or say **“The second one.”** ORBIT asks again before saving. Use **Earlier**, **Later** or **“Friday afternoon”** to change the search.

## Plan a day

1. Add **“Add review notes due tomorrow at 5 PM”** and **“Add prepare slides needs 15 minutes”**. Alternatively, say **“I have a project due tomorrow at 5 PM”** and check the proposed task before confirming.
2. Ask **“Agenda tomorrow”**. Select **Free time** to inspect gaps or ask **“Am I free tomorrow from 1 PM to 4 PM?”**. The card lists ORBIT deadlines, reminders and work or personal sessions. External calendar entries only constrain availability.
3. Try **“Plan tomorrow after 10 AM”**. ORBIT proposes up to three local blocks of up to 25 minutes each, with at least five minutes between proposed blocks. It skips overdue work, tasks already scheduled that day, unresolved conflicts and blocks that cannot fit by the deadline. The default planning window is 8 AM to 10 PM. For today, the first possible start is at least ten minutes away.
4. **Yes** saves the whole proposal locally. **No** discards it. **Undo** removes the last saved group if safe. Day plans do not create Google events. To request a calendar write, plan an individual work session or appointment after connecting a provider.
5. Use **Focus** or **“Focus on slides for 15 minutes”** for a countdown. Pause, resume or stop it from the card or by voice. **“Take a break”** starts a five-minute break. **“Focus stats”** counts completed focus timers today, including time elapsed if ORBIT was closed. The clock does not mark tasks done. A running timer defers routine briefings while requested reminders still follow your notification and quiet-hour settings.

## Plan a week

Click the calendar icon by the wake switch, press **Ctrl+7** or say **Show my week** for the next seven days. Select a day to open its agenda. **This week** uses the current Monday through Sunday. **Next week** begins on the coming Monday. These are views of your ORBIT records. External events affect availability without importing their titles.

- Try **Plan my week**, **Plan next week after 4 PM** or **Plan this week, weekdays only**. Revise an open proposal with **After 6 PM instead**, **Keep weekends free** or **Include weekends**. Check the dates, the remaining work and the proposed blocks before approving.
- The weekly planner checks time from 8 AM to 10 PM. It subtracts existing work sessions, compares remaining estimates with the hours before deadlines, and proposes up to 12 blocks, at most three per day and 50 minutes per block. It leaves at least five minutes between its own suggestions. An unestimated task gets one 25-minute suggestion if it has no future work block.
- It checks availability again before saving. Unavailable connected calendars, changes to selected tasks and newly overlapping sessions can invalidate the whole plan. A confirmed week stays local and supports a single grouped undo. Planning never marks a task complete. Use single sessions for approved Google writes.
- **Tasks** opens a list with individual **Focus**, **Done** and **Reopen** controls. Page through three records at a time. Each click rechecks the displayed version and targets the selected record, even when names match.

## Set up a repeating reminder

1. Say **Remind me to stretch every weekday at 5 PM** or **Remind me every Monday and Friday at 8 AM to review notes**. Daily and weekend reminders also work. Give a missing time when asked or say **Actually, make it 6 PM** during the preview.
2. Say **Yes** to save or **No** to discard. The reminder is separate from tasks and calendar events. It stays local and keeps the time zone where you created it. The agenda projects upcoming occurrences without occupying a time block.
3. Open **Routines** in the week view, or ask **List routines**. Use **Pause**, **Resume** or **Remove**. Removing requires a confirmation. You can also say **Pause routine stretch** or **Cancel routine stretch**.
4. Just after a reminder, **Snooze it for ten minutes** postpones that occurrence only. After quiet hours or an extended shutdown, missed days are combined into one notice per routine. Custom intervals such as every other week are unsupported.

## Reserve repeating appointments

Try **I have a robotics lab every Monday and Wednesday at 10 AM for 90 minutes for 2 weeks**. Use **What about 3 PM?** or **For 3 weeks** to revise the preview. ORBIT lists the exact dates it can reserve and separately lists busy dates it will skip. **Yes, remind me 10 minutes before** adds an alert for each accepted date. Availability is checked again before saving. If it has changed, ask for a fresh preview.

Series span one to four upcoming weeks, defaulting to four if no span is specified. **List series** shows future appointments. **Cancel series robotics** asks before removing future occurrences and their alerts. Past or ongoing appointments stay in place. Series are independent local reservations and never post a batch of Google events. There is no automatic renewal.

## Talk to ORBIT hands-free

1. Quit any old copy using **Quit ORBIT** in the Windows tray. Open the updated **ORBIT.exe**. For use away from Calendar, choose **Settings → General → Pin anywhere**.
2. Open **Hey Orbit · Off** in the panel. If prompted, download **Whisper Base** in **Voice** and select **Get wake model** in **Hey Orbit**. Skip downloads when the models are already ready. The English [sherpa-onnx keyword model](https://k2-fsa.github.io/sherpa/onnx/kws/index.html) downloads once from GitHub. ORBIT checks its SHA-256 checksum and installs about 5 MB of files under Local AppData.
3. Check **Listen for “Hey Orbit” in the background**, **Read replies aloud** and **Let me interrupt by talking over a reply**. Choose **Save preferences**. Look for the green dot on the orb and the **Say “Hey Orbit”** status. Allow desktop microphone access in Windows **Settings → Privacy & security → Microphone** if needed.
4. Say **“Hey Orbit, tomorrow I have a movie at one PM.”** Wait for the question and say **“Three hours.”** While ORBIT reads the proposal, try **“Actually, make it five PM.”** Check the new time. Say **“Yes”** to save or **“No”** to discard. You can also say **“Repeat that”** or choose a numbered match with **“The second one.”**
5. Say **“Go to sleep”**, click **End chat** or press Escape to end the current conversation. After the chosen answer window (12 seconds by default) without a reply, ORBIT also returns to wake detection and drops any unconfirmed voice proposal. **These actions leave the wake microphone open.** To release it, click **Hey Orbit · On**, choose **Turn off Hey Orbit** in the tray or quit ORBIT.

**Privacy and limitations.** Push-to-talk remains the default. Once enabled, hands-free mode opens the microphone selected under **Input** whenever ORBIT runs, including when the panel is hidden. It pauses in Settings and on Windows session lock notifications. It uses a rolling 1.92-second buffer to include commands spoken with the wake phrase. Audio stays in RAM. Single turns are limited to 30 seconds. Pause for about a second at the end of a request. English live transcripts go directly to the planner and can change tasks. Anyone nearby or a recording can trigger commands. For private or sensitive input, turn off the wake phrase and use **Mic** to review text before submitting. Synchronization only applies if configured.

**Interruptions.** The orb and status wave animate during conversation. Speak while ORBIT replies to cut it short. With loud speakers, room echo or background conversation, try headphones. If replies keep cutting off, uncheck **Let me interrupt by talking over a reply** and interrupt by saying **“Hey Orbit”** instead. Tap **Stop voice** to silence a spoken answer outside hands-free mode. Keep **Mic** pressed to dictate manually.

**If ORBIT misses your voice.** Watch the small bars next to **Say “Hey Orbit”** while speaking. They show the signal on your chosen input. In **Settings → Input**, select a device and run **Test mic and wake phrase**. Save preferences to keep it. If they stay flat, check Windows **Settings → System → Sound → Input**, select the correct microphone and reopen ORBIT. Click **Start chat** to skip the wake phrase and speak directly. The separate **Mic** button still uses hold, review and Enter.

**Optional backup detection.** Select **Settings → Hey Orbit → Double-check missed wake phrases with Whisper**, save, then say **“Hey Orbit”** by itself. Pause until **Listening** appears, then ask your question. If the small detector misses an isolated greeting, this option transcribes short bursts of speech locally in RAM while waiting. Only a whole greeting can wake the app through this path. It discards the text without running commands, showing it or passing it to Ollama. The first check can be slower while Whisper loads. This extra CPU and memory use is optional.

**Optional casual chat.** With the local qwen2.5:1.5b model installed, check **Allow casual conversation with local Ollama** in **Hey Orbit**. Try “Can we just talk?” followed by “Tell me a short story.” On the first local AI request, ORBIT tries to start a stopped Ollama service from the default Windows install folder on 127.0.0.1. This service may remain available after ORBIT closes. ORBIT does not change sign-in settings or download a model. If Ollama is installed elsewhere, open the app yourself. Only chat prompts and up to three recent chat exchanges go to the chat model. Its answers cannot execute commands, access your planner or verify facts. End a voice conversation to clear its chat context. Planner actions and wake detection work without Ollama, Notion or Google.

To use fictional data with account sync and model downloads disabled, quit any open instance, then run

```powershell
.\dist\ORBIT\ORBIT.exe --demo
```

Only one regular instance runs per Windows user. You can launch silently with `--tray`.

## Commands to try

| Goal | Type |
| --- | --- |
| Ask about time | When am I free tomorrow after 2 PM? · How about Friday? · And before noon? |
| Review a day | What's my day like tomorrow? · What tasks are due Friday? |
| Schedule work | Plan my day · Plan my afternoon · Plan tomorrow after 10 AM |
| Focus | Start focus · Time left · Pause timer · Resume timer · Stop timer · Focus stats |
| Relative reminder | Remind me in twenty minutes to stretch · Remind me to call home in half an hour |
| Capture | Add my DBMS practical file to College. It's due Friday at 5 PM and needs two hours. |
| Plan | Find me an hour for it tomorrow after 6 PM. |
| Protect a time slot | Tomorrow I have a movie scheduled on 1 p.m. |
| Finish the plan | Three hours · Yes |
| Reserve in one message | Block tomorrow from 1 PM to 4 PM for a movie |
| Review or change plans | Show my schedule tomorrow · Move event Movie to 5 PM · Cancel event Movie |
| Confirm with alert | Yes. Remind me 15 minutes before I start. |
| Move a session | Move it to 8 PM |
| Check scheduled work | List sessions |
| Cancel an event | Cancel session DBMS |
| Undated or date-only | Add buy stationery · Add report due Friday |
| Multiword project | Add diagrams to project Science Fair |
| Review | List tasks · Show completed · Search report · All tasks |
| Edit | Rename report to Essay · Set project Essay to College · Estimate Essay 45 minutes |
| Set priority | Prioritize Essay high |
| Deadline | Move deadline Essay to Friday at 5 PM · Clear deadline Essay |
| Alert | Remind me 15 minutes before the deadline |
| Hinglish | Kal shaam 7 baje mujhe DBMS revise karne ki yaad dilana. |
| Follow up | Move reminder to 8 PM · Snooze it for 20 minutes · Mark that done · Undo that |
| Change status | Complete Essay · Reopen Essay · Delete Essay |
| Plan the day | What should I do now? · I have 30 minutes before class · Briefing |
| Review deadlines | What's due this week? · What did I miss? |

Each example separated by a middle dot is a separate command. Use today, tomorrow, a weekday or YYYY-MM-DD. Use AM/PM or 24-hour HH:mm. Durations are whole minutes or hours. Free-form English and Romanized Hindi use a limited grammar. Check the reply and use undo if a title was split incorrectly. A date-only deadline remains a date. The planner uses the end of that date for urgency.

ORBIT accepts dictated times like **5 p.m.**, **8:30 a.m.** and **eight PM**. If you add a task due **Friday at 5** and ORBIT asks for AM or PM, reply with the full time, such as **8 PM**. The draft keeps Friday for five minutes or until the next command. After ORBIT says **Added**, you can say **Move it to 8 PM** to change the deadline.

For a fixed appointment, give a day, a start time and either a duration or an end time on the same day. ORBIT asks for missing details. Reply within five minutes. Before confirming, try “Actually, make it 5 PM” to shift the proposed start while keeping the duration. Reply **yes** to save, **yes, remind me 15 minutes before** to include an alert or **no** to discard it. A different command ends the conversation about that draft.

Confirmed appointments reserve time in ORBIT without creating a task. ORBIT checks for overlaps and schedules work around them. **Show my schedule tomorrow** lists ORBIT plans, including work sessions. In local mode ORBIT can check only its own plans. With Google connected, it checks the selected calendars and sends approved events to the writable calendar. Other apps can still schedule events independently.

Work sessions are separate from deadlines. A local plan stays local even if Google is connected later. With Google enabled, a new session waits for confirmation and an availability check. Only an acknowledged event is described as booked. Unverified calendar time is labeled. The planner estimates available working time between 08:00 and 22:00 over the next week, subtracts planned time and never moves a commitment on its own. Estimates do not track work actually performed. Update the estimate or mark the task done.

Deletion and bulk edits require a preview and **yes**. Confirmations expire after five minutes or a change to a previewed record. Removing a task cancels its reminders and leaves its calendar sessions in place. Use **Cancel session** separately. **Undo** reverses the most recent user change when safe. A remote event already deleted from Google must be scheduled again.

## Briefings and reminders

The briefing runs once a day after the configured time while notifications and briefing are enabled. Local alerts require **the PC awake and ORBIT running**. Quiet hours hold alerts. Equal start and end times disable quiet hours. Wake or restart summarizes missed alerts once. Click the Windows notification or open ORBIT, then use **Missed**, a reminder’s **Snooze 10m** shortcut or **Done**. A snooze defaults to ten minutes. Windows Do Not Disturb or disabled notifications can suppress tray banners. The panel still shows notices while the app runs. Task reminders must be requested explicitly.

## Optional speech and local language model

- **Settings → Voice → Download multilingual Whisper Base** downloads four model files from the [Systran multilingual Base repository](https://huggingface.co/Systran/faster-whisper-base/tree/main). Wait for **Model ready**. No microphone audio is sent to an online service.
- Hold **Mic** or the shortcut. Start speaking once **Listening** appears. You can speak for up to 30 seconds. When you release, the recording dot changes to **Cancel** while Whisper works. Press **Cancel** to discard the request or wait, review the text and press Enter. Allow microphone access for desktop apps in Windows Privacy settings. Typed input works with no model or microphone.
- If CUDA fails, ORBIT retries the audio on CPU and stays on CPU until you quit. For CPU-only use, clear **Try NVIDIA CUDA first** under Voice and save preferences. A stalled decoder is automatically stopped. The next recording starts a fresh decoder. After updating the executable, quit ORBIT from the tray and reopen it.
- The default is CPU int8 with four threads. The model loads on demand and is released after roughly three to four idle minutes. The CUDA option tries float16 on the RTX 4050 and retries on CPU if the runtime is unavailable. See the [faster-whisper GPU requirements](https://github.com/SYSTRAN/faster-whisper#gpu) if you want acceleration. ORBIT does not install system CUDA libraries.
- For spoken replies, enable **Settings → Voice → Read replies aloud**. Select **Kokoro · Heart** and **Warm** for a relaxed English voice. Try **Bella** and **Sarah** with **Preview voice**, then click **Save preferences**. The delivery setting adjusts the speaking pace. You can switch back to an installed Windows voice whenever you like.
- If the neural voices are missing, select **Get Kokoro · 192 MB** in the personal profile. The button changes to **Verify voice pack** after installation. The [Kokoro model and voices](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) are downloaded once into `%LOCALAPPDATA%\OrbitDesktop\personal\kokoro-v1`. The source archive and portable build exclude the weights. The installer checks both SHA-256 hashes. [Voice credits and licenses](THIRD_PARTY.md) list the upstream projects.
- Kokoro runs locally on up to four CPU threads. The first reply takes extra time to load the model. Pressing Mic interrupts neural playback. Windows speech remains available as a fallback. The model is English-only, so Hindi or Hinglish words may sound different. No text or audio is sent out for synthesis. ORBIT leaves system-wide Windows voice settings unchanged.
- Optional Ollama assistance requires an installed local `qwen2.5:1.5b` model and Ollama listening on `127.0.0.1:11434`. Enable it in **Voice**. ORBIT only sends unfamiliar command text to loopback. It checks structured suggestions against a small set of commands and asks for confirmation. It never downloads the model, gives it access to calendar content or lets it control Windows. See [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs).

## Optional Notion tasks and Notion Calendar

Start with an empty, dedicated data source. Enabling sync uploads **all local tasks** and imports the selected source. Existing, independently entered tasks are not merged by title. Use a test source first if you have important data. A profile remains bound to its original source to avoid mixing accounts.

1. In Notion, create a full-page **Tasks** database. Add these properties yourself. The app never changes your schema.

| Suggested name | Type | Values |
| --- | --- | --- |
| Title | Title | Task name |
| Due | Date | Single date, optional time, no range |
| Status | Select or Status | Open, Done |
| Priority | Select | Low, Normal, High, Urgent |
| Project | Text | Project name |
| Estimate | Number | Whole minutes |
| Orbit ID | Text | Optional, recommended for automatic recovery after a lost create response |

2. Create an internal connection in [Notion integrations](https://www.notion.so/my-integrations) for the correct workspace with read, insert and update content access. Open the database menu, choose **Connections** and grant access to that connection. Copy the **data source ID** from the database's data source management menu. The database URL may contain a different ID. See [Notion data sources](https://developers.notion.com/reference/query-a-data-source).
3. Open **ORBIT → Settings → Notion**, enter the connection token and source ID, and map each field to its existing property name. Use **Test access · read only**. This checks the schema and queries one record. It cannot verify write permissions. If the test passes, use **Enable two-way sync**.
4. In Notion Calendar, connect the same Notion workspace. Add the database from the sidebar or use **Open in Calendar** on a dated database view. Choose **Due** as the date property. [Notion’s database calendar guide](https://www.notion.com/help/use-notion-calendar-with-notion) describes this setup. The [Calendar local API](https://www.notion.com/help/notion-calendar-connections) supports opening events. ORBIT syncs these deadlines through the task pages and never creates duplicate deadline events.

Sync runs on launch, after local task edits, on manual refresh and every five minutes. The status line shows pending records and errors. Offline writes survive a restart. Type **conflicts** to inspect both versions, then **keep local 1** or **use remote 1** for the first item. Review and confirm with **yes**. For an uncertain create, inspect Notion before approving any retry. Multiple identical candidates need manual reconciliation. A pre-write comparison checks the last edit time. Two writes in the brief interval between a Notion read and update can still race.

## Optional Google Calendar work sessions

1. Choose **Google Calendar** in **Settings → Calendar** only if that is the calendar account you want to use. Other event providers are unsupported. You can use Notion task sync independently.
2. In [Google Cloud Console](https://console.cloud.google.com/), create or select a project, enable the Google Calendar API and configure the OAuth consent screen. If the app is in testing, add your own account as a test user. Create an OAuth client of type **Desktop app**. See [Google’s installed-app OAuth guide](https://developers.google.com/identity/protocols/oauth2/native-app).
3. Enter the desktop client ID and secret in ORBIT. Choose **Sign in with Google**, approve in your browser and return to ORBIT. Select calendars to check and one writable calendar for work sessions. Choose **Connect selected calendars**. The target is always included in availability checks. No invitation list is sent.
4. Connect that same Google account to Notion Calendar to view the work sessions there. Availability uses [Google free/busy](https://developers.google.com/workspace/calendar/api/v3/reference/freebusy/query). Event writes use [Google Calendar events](https://developers.google.com/workspace/calendar/api/guides/create-events) with stable IDs, ownership markers and revision checks. Other events appear as anonymous busy blocks. ORBIT cannot move unrelated events. External edits to an ORBIT session are checked on the next attempted write.

**Disconnect** removes ORBIT’s stored credential. To revoke a grant at the provider too, use the relevant provider's connected-app settings. Local records remain.

## Install from source

For GitHub source users, install 64-bit [Python 3.12 for Windows](https://www.python.org/downloads/windows/) with the Python launcher. Open the project folder in Explorer, right-click an empty area and choose **Open in Terminal**. Run each line in PowerShell. If this workspace already contains a working `.venv312`, skip the first two lines.

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe -m pip check
.\.venv312\Scripts\python.exe main.py
```

## Test and build

Quit running copies before rebuilding. The build replaces **dist/ORBIT**. The app is distributed as a Windows executable with adjacent dependencies. Keep the directory intact.

```powershell
.\.venv312\Scripts\python.exe -m pytest -q
.\.venv312\Scripts\python.exe main.py --smoke
.\.venv312\Scripts\python.exe -m tests.native_check
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build.ps1
$p = Start-Process .\dist\ORBIT\ORBIT.exe -ArgumentList '--smoke' -WindowStyle Hidden -Wait -PassThru
$p.ExitCode
```

The optional native check needs an interactive Windows desktop. The smoke test uses a temporary profile and exits with zero on success. It tests a typed task, speech imports and voice activity detection on silence. The Windows CI workflow runs offline tests and packages the app without live credentials.

To test hands-free mode silently, install the three model packs (Whisper, Kokoro and the wake model) and run the following. A successful exit code is 0. The test uses an isolated demo with synthetic speech, a simulated speaker and the real wake and transcription engines.

~~~powershell
$models = Join-Path $env:LOCALAPPDATA 'OrbitDesktop\personal'
$p = Start-Process .\dist\ORBIT\ORBIT.exe -ArgumentList '--handsfree-check', ('"' + $models + '"') -WindowStyle Hidden -Wait -PassThru
$p.ExitCode
~~~

With Whisper Base installed, this optional test sends six synthetic commands through the panel and local decoder without opening the microphone, using speakers or modifying your tasks. Exit code 0 means all six produced text and returned the mic to idle.

```powershell
$model = Join-Path $env:LOCALAPPDATA 'OrbitDesktop\personal\whisper-base'
$p = Start-Process .\dist\ORBIT\ORBIT.exe -ArgumentList '--voice-check', ('"' + $model + '"') -Wait -PassThru -WindowStyle Hidden
$p.ExitCode
```

To test the three Kokoro voices silently after installing the pack, run

```powershell
$pack = Join-Path $env:LOCALAPPDATA 'OrbitDesktop\personal\kokoro-v1'
$p = Start-Process .\dist\ORBIT\ORBIT.exe -ArgumentList '--neural-check', ('"' + $pack + '"') -Wait -PassThru
$p.ExitCode
```

Exit code 0 means all three synthesized audio. If the test returns 6, 7 or 8, use **Verify voice pack** in Settings and retry.

## Privacy and publishing

Personal data lives under `%LOCALAPPDATA%\OrbitDesktop\personal`. Demo data lives in the sibling `demo` folder. SQLite holds tasks, schedules, alert history, configuration, provider IDs and sync state in plaintext under your Windows account. Protect backups accordingly. Credentials are stored in **Windows Credential Manager** under **Orbit.Desktop/**. Never paste tokens in chat or source files. The sample `config.example.json` documents settings and is not loaded. Configure the app using Settings.

Review Git status before publishing. Keep all personal exports, credentials, audio, databases, logs, build folders and weights out of version control. No automatic publishing is configured. See [architecture](ARCHITECTURE.md) and [progress and live checks](PROGRESS.md).
