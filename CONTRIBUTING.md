# Feedback and testing

The most useful beta feedback is a short sequence of messages that produces an unexpected schedule.

1. Reproduce the issue with fictional tasks in the [demo profile](README.md#try-the-demo) when possible.
2. Include the ORBIT version, Windows version, time zone, input mode, exact messages, expected result and actual result.
3. For speech issues, include whether the input meter moved and whether the failure happened during a wake phrase, dictation or a follow-up. A typed example of a misheard phrase is usually enough.
4. Remove names, contact details, notification previews, calendar links, file paths and secrets from screenshots. Never attach a planner database, authentication material or personal recordings.

For security-sensitive issues, avoid posting exploit details, access tokens or private data in public discussions. Use GitHub’s private vulnerability reporting option when available.

## Local checks

Use Python 3.12 on Windows x64. Follow the [manual](MANUAL.md#install-from-source) to install the pinned dependencies. Run the test suite against temporary profiles, then exercise the packaged demo before reporting a build failure.

```powershell
.\.venv312\Scripts\python.exe -m pytest -q
.\.venv312\Scripts\python.exe main.py --smoke
```

The [architecture notes](ARCHITECTURE.md) describe the worker, audio and storage boundaries. Test scheduling changes with a fixed clock and simulated providers. Keep provider credentials, audio recordings and model weights outside version control.
