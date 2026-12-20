# Good morning, meet ORBIT

ORBIT lives in the small floating orb on your desktop. It keeps a local planner, listens when you choose, and can talk back. You can start without connecting any account.

## Try it in five minutes

If you downloaded the source beta, start with the [Windows setup instructions](README.md#try-the-demo). The following EXE instructions apply after you build locally.

1. If an older copy is running, right-click the orb or its tray icon and choose **Quit ORBIT**. Open **dist → ORBIT → ORBIT.exe**. Keep the **_internal** folder next to it. If using the portable ZIP, extract the whole folder first.
2. Click the orb or tap **Ctrl+Alt+O**. Press **Ctrl+K** to show Quick Start again. **New task** and **Remind me** start a draft. **Plan my day** and **Find free time** send a request.
3. Type **When am I free tomorrow?** Then try **And after 4 PM?** You can change the time or day for five minutes after an availability question. The card tells you which calendars ORBIT checked.
4. Say or type **Tomorrow I have a movie at 1 PM**. When asked how long, answer **Three hours**. Interrupt with **Actually, make it 5 PM**. You should see 5 to 8 PM. Say **No** to discard this example.
5. Open **Settings → Input** to test your microphone and local AI separately. Follow the setup below before relying on hands-free commands. You can always type while setting things up.

To practice with fictional tasks, quit the regular app. In PowerShell from the project folder run `.\dist\ORBIT\ORBIT.exe --demo`. This uses a separate profile. Voice downloads, account sync and Ollama are disabled in demo mode.

## Catch up after a busy day

1. Open the panel. Press **Ctrl+R** or choose **Missed → Review work**. ORBIT shows ended local work blocks linked to open tasks from the last seven days. It leaves out appointments, synced calendar sessions and tasks with unresolved sync issues. A block appearing here only means its time has passed.
2. Choose **Review** beside the session. If names repeat, check the day and time. Say **“I did it”**, **“I missed it”** or **“I did 15 minutes.”** For a partial session you can also click **Partial**, type the amount after “I did” and press Enter.
3. Check the suggested time. For a one-hour block with 15 minutes done, ORBIT looks for up to 45 minutes. It allows for time already booked and the deadline. Try **“Tomorrow after 5 PM”** or **“Move it to 8 PM.”** If the suggested window is busy, ask for another time. **Log only** skips a new booking.
4. Say **“Yes”** to save just what the preview shows. **“Yes, remind me 10 minutes before”** includes a new local reminder when there is a replacement block. **No** cancels. **Undo** reverses the latest change. A review keeps the overall task open. When the assignment itself is finished, mark the task done.
5. Press **Ctrl+P** or ask **“Show my progress.”** The green part shows work you reported. Purple shows upcoming time booked before the deadline. The remaining segment shows how much of your estimate still needs a slot. You can add an estimate with **“Estimate DBMS two hours.”** Focus timer statistics stay separate.

## Find a different time

If a movie would overlap a class, choose **Find time** or say **“Find another time.”** The nearest options come first. Try **“Anything later?”**, **“After 5 PM”** or **“Friday afternoon.”** Pick a time below the card or say **“The second one.”** Review the new preview and say **Yes** to save it. The class stays where it was.

Suggestions use 8 AM through 10 PM in the selected time zone. You can give another explicit time when booking a personal appointment. Options expire after five minutes. The card says **Local plans only** when no external calendar was checked.

## Make it sound right

| Settings tab | Suggested starting point |
| --- | --- |
| **General** | Use **Pin anywhere**, your time zone, morning briefing and quiet hours. Drag the orb wherever it fits. Enable sign-in launch only if you want ORBIT running after each login. |
| **Voice** | Enable **Read replies aloud**. Try **Kokoro · Heart** with **Warm**, then compare Bella and Sarah using **Preview voice**. The offline Windows voice is the fallback. Install multilingual Whisper Base once for speech input. |
| **Input** | Select the mic you actually use. If several entries have the same name, try the WASAPI one first. Click **Test mic and wake phrase**, say “Hey Orbit” together and pause. The test ends within about 12 seconds of listening and never sends commands. |
| **Hey Orbit** | Enable background listening and interruption if desired. Enable **Allow casual conversation with local Ollama** for chat. Save preferences, close settings and look for **Say “Hey Orbit”**. |
| **Notion** | Leave blank until you want two-way task sync. The access test is read-only. Enabling sync includes your existing local tasks. Use a dedicated data source and follow the [mapping guide](MANUAL.md#optional-notion-tasks-and-notion-calendar). |
| **Calendar** | Leave **Local planning only** selected for now. Google is optional for outside availability and individual event writes. The [setup guide](MANUAL.md#optional-google-calendar-work-sessions) covers desktop OAuth. |

If ORBIT cuts you off, try **Input → Pause to finish → Relaxed**. If it goes back to sleep while you think, try **Time to answer → 20 seconds**. The default is 12 seconds. Longer pauses let you speak more slowly but add a delay before transcription.

For a laptop with 16 GB RAM and a 6 GB GPU, start with CPU dictation. Whisper uses four CPU threads on demand. Enable CUDA if it works better on your machine. A CUDA failure triggers CPU retry and keeps subsequent requests on CPU until restart. The small wake detector can run without continually running Whisper. Leave the extra Whisper check off unless you need it.

## Three ways to talk

- **Type** and press Enter. Up and Down recall up to twelve recent requests for editing. Down returns to your unfinished draft. Recalling a command never submits it.
- **Hold Mic** or hold the shortcut, speak for up to 30 seconds and release. Edit the transcript and press Enter. **Cancel** dismisses a stalled or unwanted transcription. This is the best mode when names matter.
- **Hands-free** sends recognized requests directly. Say **Hey Orbit** or press **Start chat**. Wait for **Listening**, then speak. Once awake, you can follow up without saying the name again. With natural interruption on, speak over a reply or a slow local chat request. **Repeat that** repeats the previous response. **Go to sleep**, **End chat** or Escape ends the conversation. The wake detector remains on. Use **Hey Orbit · On** to switch it off.

The microphone pauses while settings are open except during an explicit input test. Background listening also pauses when the app receives a Windows lock notification. The detector cannot identify the speaker. Nearby voices, media or loud speakers can trigger commands. Use headphones or disable natural interruption if it hears itself.

## Your weekly planner

1. Click the calendar icon beside **Hey Orbit** or press **Ctrl+7**. The seven rows start today. Select a date to see everything on that day. **Next week** shows the following Monday to Sunday.
2. Say **Plan my week after 4 PM**. Check the proposed times and any work left over. Say **Keep weekends free** or **After 6 PM instead** to revise the proposal. Read the whole proposal before approving it.
3. Say **Yes** to save the proposed blocks locally, or **No** to discard. **Undo plan** removes the last unchanged group together. ORBIT leaves existing plans in place.
4. Try **Remind me to stretch every weekday at 5 PM**. Confirm it, then open **Routines** in the week view. Pause, resume or remove a reminder there. A snooze changes one occurrence. Recurring reminders stay local and do not add tasks.
5. Open **Tasks** to start focus or mark one task done. The arrow buttons show more tasks. Use **Completed** to reopen one. If a task has changed since the list appeared, refresh the list first.
6. For a class, try **I have a lab every Monday and Wednesday from 10 AM to 11 AM for 2 weeks**. Check the available and skipped dates. Say **Yes, remind me 10 minutes before** for an alert before each class. Use **List series** and **Cancel series lab** to review or remove future dates. A local series runs for one to four weeks. Without a duration in weeks the preview covers four weeks.

Weekly plans stay local. They use at most three blocks per day and twelve in total, each up to 50 minutes. The planner subtracts time you already scheduled. It can leave work unscheduled when hours or deadlines are tight. Your appointments block time. Repeating reminders appear in the agenda without taking up a time slot.

## How planning works

| Say this | What happens |
| --- | --- |
| I have a DBMS assignment due Friday at 5 PM | ORBIT proposes a task. Say **Make it 8 PM** to revise the preview, then **Yes** to save. |
| Add review notes to College due tomorrow at 5 PM needs two hours | A direct add saves immediately. **Prioritize it high** or **Move it to 8 PM** edits the selected task. |
| Agenda tomorrow | See local appointments, work blocks, reminders and open deadlines in order. Select **Free time** or **Plan day** for that date. |
| Find time for review notes tomorrow afternoon | ORBIT proposes an available slot in the requested part of the day. Morning runs from 8 AM to noon, afternoon to 5 PM and evening to 10 PM. |
| Remind me in an hour and a half to take a break | ORBIT combines hours and minutes into one duration. You can also use dates like **in three days** or **the day after tomorrow**. |
| Am I free tomorrow from 1 PM to 4 PM? | Check the whole interval. A deadline alone leaves the time available. Give both AM or PM markers or use 24-hour times. |
| Plan tomorrow after 10 AM | Preview up to three work blocks, using deadlines, priority, estimates and existing commitments. Choose **Yes** or **No**. **Undo plan** removes the group when it is still the last unchanged edit. |
| Find me an hour for review notes tomorrow after 2 PM | Propose a single work session. If the first slot is taken, ORBIT searches later. Say **Yes, remind me 15 minutes before** to include a reminder. |
| Focus on review notes for 20 minutes | Start a persistent countdown. Use **Pause timer**, **Resume timer**, **Time left** and **Stop timer**. “Start focus” during a scheduled work session uses the current task and shortens the timer to fit. |
| Take a break | Start a five-minute break. **Focus stats** reports completed focus timer minutes today. The clock does not verify activity or mark tasks complete. |
| Remind me in twenty minutes to stretch | Create a reminder and its task. Try **Snooze it for 10 minutes** after the alert. **Missed** reviews missed reminders and overdue work. |
| Remind me to check my submission tomorrow | ORBIT asks for a time. Reply **At noon** or **8 PM**. The draft waits up to five minutes. |
| Remember to buy fruit | Review the suggested task and say **Yes** to keep it. Include a time if you want a reminder. |
| What should I do now? | Get a recommendation using free time, priority, remaining estimates and urgency. **Briefing** gives a longer overview. |

Day plans use 8 AM to 10 PM, or a morning, afternoon or evening window. They leave at least ten minutes before the first new block today. They allow up to 25 minutes per eligible task, one suggestion per task per day and at least five minutes between proposed blocks. Overdue work, unresolved conflicts and tasks already scheduled that day are skipped. The preview rechecks availability before saving. These batches stay in ORBIT even when Google is connected. Use individual scheduling for Google events.

A fixed appointment protects its exact time after confirmation. ORBIT refuses overlapping reservations. **Move event Movie to 6 PM** changes the event. **Move deadline assignment to Friday at 8 PM** changes only the deadline. Type **help** for more examples. An ambiguous name produces a numbered choice. **Undo** reverses one eligible edit. It is not a multi-step history.

## If something goes wrong

| Symptom | First thing to check |
| --- | --- |
| The bars never move | Check Windows desktop microphone access and mute. Choose another input, then repeat the test. Reopen Settings after plugging in a device. |
| Sound registers but the phrase is missed | Try **Start chat**. Enable **Double-check missed wake phrases with Whisper** for extra coverage, say only “Hey Orbit” and pause. This extra local check uses more CPU and memory. |
| Voice input works but casual chat fails | In **Input**, click **Check local AI**. It may start the installed Ollama service and sends a fixed sample prompt to this PC. If the model is missing, open PowerShell and run `ollama pull qwen2.5:1.5b` once. Enable chat separately under **Hey Orbit**. |
| The assistant misunderstood | Use Up to edit the request. If the mistaken request already saved a change, check the result and use **Undo** before submitting a corrected one. Use **No** to discard a pending proposal. |
| The orb disappears | Switch **General → Orb position** to **Pin anywhere**. Following Notion Calendar hides the orb when that desktop app is not in front. |
| A reminder arrived late | The PC must be awake with ORBIT running. Check quiet hours, notifications, Windows Do Not Disturb and the time zone. Routine morning briefings wait during a running focus or break timer. |

## What stays on this computer

The planner stores tasks, settings, timers and alerts in a local SQLite database under `%LOCALAPPDATA%\OrbitDesktop\personal`. Treat it as private. It is not encrypted by ORBIT. Account secrets go into Windows Credential Manager. The demo has separate storage. The floating panel holds up to 80 messages in memory until you quit. Ending a voice chat clears the active model conversation and unconfirmed voice requests. It does not erase the visible panel.

Speech processing is local. Audio passes through memory. Model downloads need internet once. Casual chat uses Ollama on this PC with up to three recent chat exchanges. Chat answers can be wrong and cannot execute commands or inspect your schedule. The planner handles direct requests. The separate optional setting for unfamiliar phrasing can propose a restricted action which you must approve.

Notion task sync, Google event access and following the Notion Calendar window are independent. With local planning, outside events are invisible. With Google enabled, availability checks use selected calendars and individual approved sessions can be sent to the writable calendar. The agenda does not import titles of outside events. Keep accounts disconnected until you want to use them.

See [installation and integrations](README.md), [the implementation record](PROGRESS.md), [architecture](ARCHITECTURE.md) and [research notes](RESEARCH.md).
