"""Windows desktop voices and gentle prosody for spoken replies."""
from html import escape
import re
import winreg


TOKENS = r"SOFTWARE\Microsoft\Speech\Voices\Tokens"
# Speaking rate, pitch and volume. Settings are per utterance, never system-wide.
STYLES = {"Warm": (-1, 2, 92), "Bright": (1, 3, 96), "Natural": (0, 0, 100)}
PREVIEW = "You’re all set. I’ve moved your assignment to Friday at eight. Let’s take it one step at a time."


def voices():
    """Enumerate installed desktop SAPI tokens without initializing an audio device."""
    choices = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, TOKENS) as root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                key = winreg.EnumKey(root, i)
                try:
                    with winreg.OpenKey(root, key + r"\Attributes") as attrs:
                        name = winreg.QueryValueEx(attrs, "Name")[0]
                        gender = winreg.QueryValueEx(attrs, "Gender")[0]
                        choices[key] = (name.removesuffix(" Desktop"), gender)
                except OSError:
                    continue
    except OSError:
        pass
    return choices


def selected_voice(name, installed):
    if name == "female":
        women = [key for key, (_, gender) in installed.items() if gender.lower() == "female"]
        return next((key for key in women if "zira" in key.lower()), next(iter(women), None))
    return name if name in installed else None


def markup(text, pitch):
    # Only the constant wrapper is SAPI XML. Titles and remote content stay literal.
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text[:500])
    text = re.sub(r"\b(\d+)\s+min\b", r"\1 minutes", text)
    return f'<pitch absmiddle="{pitch}">{escape(text, quote=False)}</pitch>'


def speak(text, name="female", style="Warm", *, memory=False):
    """Render on the narration thread. Tests can request mono PCM instead of playback."""
    import pythoncom
    from win32com.client.dynamic import Dispatch
    pythoncom.CoInitialize()
    voice = token = stream = None
    try:
        voice = Dispatch("SAPI.SpVoice")
        key = selected_voice(name, voices())
        if key:
            token = Dispatch("SAPI.SpObjectToken")
            token.SetId("HKEY_LOCAL_MACHINE\\" + TOKENS + "\\" + key, "", False)
            voice.Voice = token
        rate, pitch, volume = STYLES.get(style, STYLES["Warm"])
        voice.Rate = rate
        voice.Volume = volume
        if memory:
            stream = Dispatch("SAPI.SpMemoryStream")
            stream.Format.Type = 18  # 16 kHz, mono, signed 16-bit
            voice.AudioOutputStream = stream
        voice.Speak(markup(text, pitch), 8 | 128)  # SVSFIsXML and SVSFParseSapi
        if memory:
            return bytes(stream.GetData())
    finally:
        del voice, token, stream
        pythoncom.CoUninitialize()
