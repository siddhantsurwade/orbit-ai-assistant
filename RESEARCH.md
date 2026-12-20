# What informed this ORBIT build

## How to read this review

I screened 118 public project documents, selected 100 distinct repositories across ten areas, and compared their README descriptions, feature lists and usage examples. I read targeted sections on speech timing, wake detection, local model control, cancellation and focus planning. The table links to the project pages. Its last column records design ideas for ORBIT, including ideas left for future testing. A row does not mean I installed, benchmarked, audited or copied that project. Some older projects document useful approaches despite being discontinued. Linked projects may change.

## Decisions

- [Super Productivity](https://github.com/johannesjo/super-productivity), [Pomotroid](https://github.com/Splode/pomotroid) and [Stretchly](https://github.com/hovancik/stretchly) led me to combine a day plan with a controllable focus clock. Finishing a timer leaves task completion to the user.
- [Chrono](https://github.com/wanasit/chrono) and [Nextcloud Tasks](https://github.com/nextcloud/tasks) reinforced keeping inferred dates, due dates and work periods distinct. A due date is useful in the agenda without making the user busy all day.
- [Handy](https://github.com/cjpais/Handy), [RealtimeSTT](https://github.com/koljaB/RealtimeSTT) and [Wyoming Faster Whisper](https://github.com/rhasspy/wyoming-faster-whisper) offer useful comparisons for shortcuts and speech timing. ORBIT keeps reviewed dictation and hands-free actions separate.
- [LibreChat](https://github.com/danny-avila/LibreChat) and [OpenVoiceOS](https://github.com/OpenVoiceOS/ovos-core) illustrate how reply processing and intent handling can be separated. ORBIT’s model receives a limited snapshot. Only the planner can change the database.

## Ten papers and how they informed the work

This is a targeted reading of abstracts and selected research summaries. The choices below are engineering decisions. The papers do not validate ORBIT’s accuracy.

| Paper | Relevant observation and design response |
| --- | --- |
| [Hello Edge](https://arxiv.org/abs/1711.07128) | Always-on word detection has a resource budget. Keep a small first stage and make additional checks optional. |
| [Robust Speech Recognition via Large-Scale Weak Supervision](https://arxiv.org/abs/2212.04356) | General speech recognition can work across tasks, while a particular voice or name still needs testing. Test the actual phrase separately. |
| [Turning Whisper into Real-Time Transcription System](https://arxiv.org/abs/2307.14743) | Streaming introduces a delay versus stability tradeoff. ORBIT waits for a complete utterance before executing commands. It does not implement the paper’s streaming algorithm. |
| [Voice Activity Projection](https://arxiv.org/abs/2205.09812) | Turn timing depends on the activity of both speakers. Adjustable pauses and explicit interruption are a practical starting point. |
| [Moshi](https://arxiv.org/abs/2410.00037) | Overlapping speech is difficult for a staged voice pipeline. Test interruptions during actual synthesis. ORBIT retains independent local components. |
| [Careless Whisper](https://arxiv.org/abs/2402.08021) | Transcription can contain invented words. Keep editable dictation, protect consequential actions and test silence. |
| [Investigation of Whisper ASR Hallucinations Induced by Non-Speech Audio](https://arxiv.org/abs/2501.11378) | Non-speech can produce text. A secondary wake check can only activate listening. It cannot submit its transcript as an action. |
| [Guidelines for Human-AI Interaction](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) | Show what is happening, make correction available and let users dismiss unwanted results. Keep Cancel and Undo visible when relevant. |
| [BusyBody](https://erichorvitz.com/busybody_cscw.htm) | Interruption cost varies with the activity. Use an explicitly started focus period without monitoring other apps. |
| [Attention-Sensitive Alerting](https://www.microsoft.com/en-us/research/publication/attention-sensitive-alerting/) | Delaying every alert has a cost too. Defer routine briefings during focus and retain explicit reminders with their normal quiet-hours policy. |

## Project comparison

### Calendars and natural dates

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 1 | [calcom/cal.com](https://github.com/calcom/cal.com) | Scheduling interface | Show the actual interval before reserving it |
| 2 | [dateutil/dateutil](https://github.com/dateutil/dateutil) | Python date helpers | Keep date arithmetic out of chat phrasing |
| 3 | [facebook/duckling](https://github.com/facebook/duckling) | Structured text parsing | Extract day, time and duration as separate facts |
| 4 | [fullcalendar/fullcalendar](https://github.com/fullcalendar/fullcalendar) | Drag-based calendar | A move should preserve duration unless the user asks for a new length |
| 5 | [icalendar/icalendar](https://github.com/icalendar/icalendar) | iCalendar data model | Keep export compatibility as a future option |
| 6 | [Microsoft/Recognizers-Text](https://github.com/Microsoft/Recognizers-Text) | Time and unit recognition | Treat an hour and a clock time as different inputs |
| 7 | [nextcloud/calendar](https://github.com/nextcloud/calendar) | Shared calendars | Distinguish ORBIT plans from external availability |
| 8 | [nextcloud/tasks](https://github.com/nextcloud/tasks) | Separate task start and due fields | A work block must never overwrite a deadline |
| 9 | [pimutils/khal](https://github.com/pimutils/khal) | Terminal calendar | A compact day list can work without a full calendar grid |
| 10 | [pimutils/todoman](https://github.com/pimutils/todoman) | Tasks stored as iCalendar records | Use explicit item types even in one combined view |
| 11 | [scrapinghub/dateparser](https://github.com/scrapinghub/dateparser) | Human date phrases | Keep the reference date and time zone predictable |
| 12 | [wanasit/chrono](https://github.com/wanasit/chrono) | Known versus inferred components | Ask before inferring a missing hour or meridiem |

### Desktop interaction and focus

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 13 | [albertlauncher/albert](https://github.com/albertlauncher/albert) | Keyboard launcher | Keep opening the assistant a single gesture |
| 14 | [espanso/espanso](https://github.com/espanso/espanso) | Text expansion | Make repeatable short phrases work consistently |
| 15 | [Flow-Launcher/Flow.Launcher](https://github.com/Flow-Launcher/Flow.Launcher) | Windows launcher | Keep typing available while optional features load |
| 16 | [hluk/CopyQ](https://github.com/hluk/CopyQ) | Tray and shortcut access | Offer equivalent controls from different entry points |
| 17 | [hovancik/stretchly](https://github.com/hovancik/stretchly) | Break postponement | Give users control of focus and break timing |
| 18 | [microsoft/PowerToys](https://github.com/microsoft/PowerToys) | Modular Windows utilities | Keep each desktop feature individually testable |
| 19 | [Splode/pomotroid](https://github.com/Splode/pomotroid) | Configurable work and rest durations | Add adjustable work and break countdowns |
| 20 | [Ulauncher/Ulauncher](https://github.com/Ulauncher/Ulauncher) | Quick application access | Minimize navigation for frequent requests |

### Local chat and inference

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 21 | [ChatboxAI/chatbox](https://github.com/ChatboxAI/chatbox) | Desktop chat client | Retain an input field even in a voice session |
| 22 | [CherryHQ/cherry-studio](https://github.com/CherryHQ/cherry-studio) | Model conversations | Separate casual conversation from planner commands |
| 23 | [danny-avila/LibreChat](https://github.com/danny-avila/LibreChat) | Background reply controls | Discard late completions after cancellation |
| 24 | [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp) | Local model inference | Fit the default path to laptop resources |
| 25 | [janhq/jan](https://github.com/janhq/jan) | User-controlled local models | Make the language model optional |
| 26 | [lmstudio-ai/lms](https://github.com/lmstudio-ai/lms) | Server lifecycle commands | Distinguish a missing model from a stopped server |
| 27 | [LostRuins/koboldcpp](https://github.com/LostRuins/koboldcpp) | Local model front end | Let a local process own inference |
| 28 | [Mintplex-Labs/anything-llm](https://github.com/Mintplex-Labs/anything-llm) | Document chat | Avoid silently adding private task data to prompts |
| 29 | [mudler/LocalAI](https://github.com/mudler/LocalAI) | Local inference API | Keep the model transport outside the planner |
| 30 | [nomic-ai/gpt4all](https://github.com/nomic-ai/gpt4all) | Desktop resource requirements | Keep a CPU-only route |
| 31 | [ollama/ollama](https://github.com/ollama/ollama) | Local and remote models | Reject remote model metadata before sending chat |
| 32 | [oobabooga/text-generation-webui](https://github.com/oobabooga/text-generation-webui) | Hardware-specific builds | Exercise the fallback path separately |
| 33 | [open-webui/open-webui](https://github.com/open-webui/open-webui) | Offline operation | Keep planning available without a model server |

### Local notes and memory

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 34 | [laurent22/joplin](https://github.com/laurent22/joplin) | Notes and to-dos | Keep conversational text separate from saved work |
| 35 | [letta-ai/letta](https://github.com/letta-ai/letta) | Persistent agent state | Define which state survives a session |
| 36 | [logseq/logseq](https://github.com/logseq/logseq) | Privacy-oriented knowledge work | Avoid saving raw utterances |
| 37 | [mem0ai/mem0](https://github.com/mem0ai/mem0) | Efficient memory | Bound the casual conversation context |
| 38 | [silverbulletmd/silverbullet](https://github.com/silverbulletmd/silverbullet) | Personal knowledge base | Keep simple personal use lightweight |
| 39 | [siyuan-note/siyuan](https://github.com/siyuan-note/siyuan) | Block references | Use stable record IDs internally for edits |
| 40 | [TriliumNext/Trilium](https://github.com/TriliumNext/Trilium) | Note hierarchy | Group work by project without exposing database keys |
| 41 | [usememos/memos](https://github.com/usememos/memos) | Timeline of thoughts | Show items chronologically |
| 42 | [zk-org/zk](https://github.com/zk-org/zk) | Plain-text notes | Let users inspect the source guide offline |

### Project planning and time tracking

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 43 | [ActivityWatch/activitywatch](https://github.com/ActivityWatch/activitywatch) | Activity history | Prefer a voluntary timer to background activity logging |
| 44 | [AppFlowy-IO/AppFlowy](https://github.com/AppFlowy-IO/AppFlowy) | Project and knowledge workspace | Offer a local overview before external integrations |
| 45 | [kanboard/kanboard](https://github.com/kanboard/kanboard) | Kanban workflow | Keep explicit completion separate from elapsed time |
| 46 | [kimai/kimai](https://github.com/kimai/kimai) | Time tracking | Use stored timestamps for elapsed time |
| 47 | [Leantime/leantime](https://github.com/Leantime/leantime) | Planning for non-specialists | Explain each next action in ordinary language |
| 48 | [makeplane/plane](https://github.com/makeplane/plane) | Issues and cycles | Distinguish long-term projects from today’s work |
| 49 | [mattermost-community/focalboard](https://github.com/mattermost-community/focalboard) | Standalone project board | A personal workflow should work without a team server |
| 50 | [plankanban/planka](https://github.com/plankanban/planka) | Calendar and timeline views | Reuse one schedule for different views |
| 51 | [wekan/wekan](https://github.com/wekan/wekan) | Personal and team boards | Keep day-to-day actions quick even with many tasks |

### Speech output

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 52 | [coqui-ai/TTS](https://github.com/coqui-ai/TTS) | Multilingual speech generation | State the actually supported output language |
| 53 | [espeak-ng/espeak-ng](https://github.com/espeak-ng/espeak-ng) | Compact speech synthesis | Keep a lightweight fallback when neural files are missing |
| 54 | [hexgrad/kokoro](https://github.com/hexgrad/kokoro) | Compact neural voice | Offer expressive speech on CPU |
| 55 | [koljaB/RealtimeTTS](https://github.com/koljaB/RealtimeTTS) | Real-time speech engines | Keep playback interruptible in short blocks |
| 56 | [myshell-ai/MeloTTS](https://github.com/myshell-ai/MeloTTS) | Multilingual output | Avoid assuming one English voice handles every language |
| 57 | [OHF-Voice/piper1-gpl](https://github.com/OHF-Voice/piper1-gpl) | Local phonemization | Keep pronunciation work on the device |
| 58 | [resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox) | Speech model families | Use a preview instead of selecting a voice blindly |
| 59 | [thewh1teagle/kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) | Separate model and voice vectors | Check both assets before starting |
| 60 | [yl4579/StyleTTS2](https://github.com/yl4579/StyleTTS2) | Style control | Expose delivery preferences separately from voice identity |

### Speech recognition and dictation

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 61 | [alphacep/vosk-api](https://github.com/alphacep/vosk-api) | Offline recognition | Keep typed planning independent of recognizer availability |
| 62 | [ArgmaxInc/WhisperKit](https://github.com/ArgmaxInc/WhisperKit) | On-device transcription | Keep hardware assumptions visible |
| 63 | [cjpais/Handy](https://github.com/cjpais/Handy) | Keyboard dictation | Preserve editable push-to-talk alongside live voice |
| 64 | [collabora/WhisperLive](https://github.com/collabora/WhisperLive) | Live transcription | Bound the recording period |
| 65 | [ggml-org/whisper.cpp](https://github.com/ggml-org/whisper.cpp) | CPU-only recognition | Preserve usability without a working CUDA runtime |
| 66 | [m-bain/whisperX](https://github.com/m-bain/whisperX) | Word alignment | Future timing instrumentation could pinpoint clipped words |
| 67 | [openai/whisper](https://github.com/openai/whisper) | Multilingual recognition | Keep manual language recognition separate from short live replies |
| 68 | [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | CTranslate2 inference | Reuse an isolated model worker across turns |
| 69 | [thewh1teagle/vibe](https://github.com/thewh1teagle/vibe) | Device-local transcription | Keep recordings out of the release package |
| 70 | [ufal/SimulStreaming](https://github.com/ufal/SimulStreaming) | Simultaneous speech processing | Avoid blocking UI updates on decoding |
| 71 | [ufal/whisper_streaming](https://github.com/ufal/whisper_streaming) | Streaming speech | Distinguish a pause from confirmed speech completion |

### Task managers

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 72 | [alainm23/planify](https://github.com/alainm23/planify) | Project sections and reordering | Keep focus selection tied to a concrete task |
| 73 | [go-vikunja/vikunja](https://github.com/go-vikunja/vikunja) | User-owned tasks | Keep local records usable after disconnection |
| 74 | [johannesjo/super-productivity](https://github.com/johannesjo/super-productivity) | Daily schedule and timed focus | Combine the day view with task-aware focus sessions |
| 75 | [tasks/tasks](https://github.com/tasks/tasks) | Task app across devices | Keep local ownership clear before enabling sync |
| 76 | [todotxt/todo.txt-cli](https://github.com/todotxt/todo.txt-cli) | Project and context tags | Show meaningful project names without requiring tag syntax |

### Voice assistants

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 77 | [home-assistant/core](https://github.com/home-assistant/core) | Local-first automation | Avoid requiring a remote service for core features |
| 78 | [Leon-AI/leon](https://github.com/Leon-AI/leon) | Personal assistant | Maintain one entry point for common activities |
| 79 | [livekit/agents](https://github.com/livekit/agents) | Semantic turn detection | Expose pause tolerance while retaining a small local detector |
| 80 | [MycroftAI/mycroft-core](https://github.com/MycroftAI/mycroft-core) | Voice assistant maintenance history | Keep the essential planner independent of speech dependencies |
| 81 | [OpenVoiceOS/ovos-core](https://github.com/OpenVoiceOS/ovos-core) | Skills and intent matching | Resolve supported commands before generating prose |
| 82 | [pipecat-ai/pipecat](https://github.com/pipecat-ai/pipecat) | Multistage agent framework | Use explicit voice states for each handoff |
| 83 | [rhasspy/rhasspy](https://github.com/rhasspy/rhasspy) | Command templates | Prefer a predictable parser for time and action requests |
| 84 | [rhasspy/wyoming](https://github.com/rhasspy/wyoming) | Voice component protocol | Separate wake, audio, recognition and reply events |
| 85 | [rhasspy/wyoming-faster-whisper](https://github.com/rhasspy/wyoming-faster-whisper) | Adjustable end-of-speech delay | Offer a longer pause for thoughtful speech |
| 86 | [rhasspy/wyoming-openwakeword](https://github.com/rhasspy/wyoming-openwakeword) | Custom wake model support | Keep the detector independent from the transcript model |
| 87 | [rhasspy/wyoming-piper](https://github.com/rhasspy/wyoming-piper) | Speech output service | Keep synthesis away from the UI thread |
| 88 | [rhasspy/wyoming-satellite](https://github.com/rhasspy/wyoming-satellite) | Remote microphone endpoint | Handle input loss and recovery explicitly |
| 89 | [StarmoonAI/Starmoon](https://github.com/StarmoonAI/Starmoon) | Two-way voice hardware | Test the audio path independently from planner semantics |

### Wake and turn detection

| No. | Project | Area reviewed | ORBIT takeaway |
| --- | --- | --- | --- |
| 90 | [dscripka/openWakeWord](https://github.com/dscripka/openWakeWord) | Noise and speech filtering | Diagnose the mic separately from keyword detection |
| 91 | [k2-fsa/sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | Streaming and offline ONNX support | Reuse the same small detector in the input test |
| 92 | [koljaB/RealtimeSTT](https://github.com/koljaB/RealtimeSTT) | Wake words and timing callbacks | Let the conversation length and speech pause vary independently |
| 93 | [noisetorch/NoiseTorch](https://github.com/noisetorch/NoiseTorch) | Virtual mic filtering | Allow users to select an input explicitly |
| 94 | [Picovoice/porcupine](https://github.com/Picovoice/porcupine) | Keyword sensitivity | Measure missed greetings and false activations separately |
| 95 | [ricky0123/vad](https://github.com/ricky0123/vad) | Speech segment callbacks | Keep the audio capture loop independent of commands |
| 96 | [snakers4/silero-vad](https://github.com/snakers4/silero-vad) | Neural speech detection | Use a speech gate for follow-up turns |
| 97 | [Ten-framework/ten-framework](https://github.com/Ten-framework/ten-framework) | Multimodal assistants | Provide equivalent typed and spoken routes |
| 98 | [werman/noise-suppression-for-voice](https://github.com/werman/noise-suppression-for-voice) | Voice denoising plugin | Check unprocessed input before recommending filters |
| 99 | [wiseman/py-webrtcvad](https://github.com/wiseman/py-webrtcvad) | Frame duration requirements | Test the expected sample count at every detector boundary |
| 100 | [xiph/rnnoise](https://github.com/xiph/rnnoise) | Recurrent noise suppression | Consider denoising only after real room measurements |
