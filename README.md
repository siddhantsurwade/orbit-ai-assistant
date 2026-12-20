![ORBIT • Your day, in orbit. A desktop assistant for Windows 11](docs/media/orbit.png)

# ORBIT

**A voice-first planner for Windows 11.** Pin the floating orb beside your work, tell it what changed and review a new plan without leaving your desktop. Typed planning, reminders and focus timers work offline. Speech and chat run on your PC with optional model downloads.

[**Get the v0.1.0 beta**](https://github.com/siddhantsurwade/orbit-ai-assistant/releases/tag/v0.1.0) · [**Watch the 45-second demo**](https://github.com/siddhantsurwade/orbit-ai-assistant/releases/download/v0.1.0/ORBIT-demo.mp4) · [Windows checks](https://github.com/siddhantsurwade/orbit-ai-assistant/actions/workflows/windows.yml) · [User guide](GUIDE.md)

> “I only did 15 minutes of DBMS. Reschedule the rest for tomorrow after 5 PM.”
>
> “Actually, move it to 8 PM.”

For a one-hour study block, ORBIT looks for up to 45 minutes before the deadline. It checks what you’ve already booked, keeps the date when you change the time and waits for confirmation. You can undo the review and new booking together.

| Plan a week | Resolve a conflict | Track your work |
| :---: | :---: | :---: |
| ![Seven days of deadlines and appointments](docs/media/week.png) | ![A class overlaps a movie. ORBIT finds three other times.](docs/media/alternatives.png) | ![Reported minutes, booked time and work still to plan](docs/media/progress.png) |

The screenshots use fictional tasks. The demo pairs real app responses with synthetic speech played through the local recognition pipeline. The timing is edited for readability.

## Try the demo

Use **Windows 11 x64** and **[64-bit Python 3.12](https://www.python.org/downloads/windows/)** with the Python launcher. Download and extract the [source ZIP](https://github.com/siddhantsurwade/orbit-ai-assistant/archive/refs/tags/v0.1.0.zip). Open the folder containing `main.py` in PowerShell and run these lines. The first installation needs internet access.

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe -m pip check
.\.venv312\Scripts\python.exe main.py --demo
```

Click the orb or press **Ctrl+Alt+O**. Type each message separately.

1. **I have a movie tomorrow from 5 PM to 8 PM** → **Yes**
2. **I have a class tomorrow at 6 PM for an hour** → **Find another time**
3. **The first one** → **Yes** → **Show my week**

The demo uses its own local profile with sample tasks. Model downloads and account sync are disabled. For a personal planner, right-click the tray icon, choose **Quit ORBIT** and launch again without `--demo`. Check the time zone in **Settings → General**. The initial zone is Asia/Kolkata.

## Everyday shortcuts

| In the panel | Try saying or typing |
| --- | --- |
| **Ctrl+K** opens Quick Start | “What should I do now?” |
| **Ctrl+7** opens the week | “Plan my week after 4 PM” followed by “Keep weekends free” |
| **Ctrl+R** opens work review | “I missed my DBMS session” |
| **Ctrl+P** opens progress | “Show my progress” |
| Hold **Mic** to dictate and review | “Remind me to stretch every weekday at 8 AM” |
| **Esc** hides the panel | “Focus on algebra for 25 minutes” |

## What runs locally

- **Planning** uses a Python command interpreter, interval searches and SQLite. It can suggest work blocks, protect fixed appointments and track progress. Routine reminders require the PC awake and ORBIT running.
- **Voice** uses an optional sherpa-onnx wake phrase, Whisper transcription and Kokoro or a Windows voice. Hands-free mode is opt-in. Anyone nearby can give commands while it listens. Use hold-to-talk to review transcripts before sending.
- **Conversation** can use Ollama with `qwen2.5:1.5b`. Chat replies cannot execute commands. The planner works without a language model.
- **Connections** are optional. Notion can sync tasks with a dedicated data source. A compatible date property lets you view those tasks in Notion Calendar. Google Calendar can check availability and receive approved individual sessions. Day and week batches stay local.

Planner records live in plaintext under `%LOCALAPPDATA%\OrbitDesktop`. Credentials use Windows Credential Manager. Initial model downloads and configured integrations use the network. [Voice setup and privacy](GUIDE.md) · [Integration instructions](MANUAL.md#optional-notion-tasks-and-notion-calendar)

## How it fits together

```mermaid
flowchart LR
    UI["Floating orb and panel"] -->|Typed requests| Worker["Serial planner worker"]
    Mic["Mic or Hey Orbit"] --> STT["Local Whisper"]
    STT --> Worker
    Worker -->|Plans and reminders| DB[("SQLite")]
    Worker -->|Optional chat| LLM["Local Ollama"]
    Worker -->|Replies| UI
    UI -->|Optional speech| TTS["Kokoro or Windows voice"]
    Worker <-->|Optional task sync| Notion["Notion"]
    Worker <-->|Availability and approved sessions| Google["Google Calendar"]
```

[Architecture](ARCHITECTURE.md) · [Research notes](RESEARCH.md) · [Source walkthrough and test commands](MANUAL.md#test-and-build)

## Build and verification

From the installed source folder, run the tests and build a Windows executable locally.

```powershell
.\.venv312\Scripts\python.exe -m pytest -q
.\.venv312\Scripts\python.exe main.py --smoke
.\build.ps1
```

Keep `dist\ORBIT\ORBIT.exe` beside its `_internal` directory. This beta distributes source and a demo video. The local build is unsigned. The [manual](MANUAL.md#test-and-build) covers the optional synthetic speech checks.

**Beta limits** — The planner uses bounded searches and a constrained command vocabulary. Recognition varies with the room and microphone. The local release checks used synthetic speech and simulated providers. Live account behavior and physical microphone accuracy still need field testing.

[Known issues](PROGRESS.md#known-issues) · [Changelog](CHANGELOG.md) · [Reporting a problem](CONTRIBUTING.md)

## License and credits

No project-wide license has been selected for this beta. Third-party components retain their own terms. See [credits and notices](THIRD_PARTY.md).
