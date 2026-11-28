"""Voice transcription and compact browser-based speech playback for CloudBot."""

from __future__ import annotations

import json
import re
from typing import Optional

from groq import Groq

from config import GROQ_API_KEY, GROQ_STT_MODEL


class VoiceInputError(RuntimeError):
    """Raised when audio cannot be transcribed."""


def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "cloudbot-recording.wav",
    language: Optional[str] = None,
) -> str:
    """Transcribe a chat-composer microphone recording with Groq Whisper."""
    if not GROQ_API_KEY:
        raise VoiceInputError("GROQ_API_KEY is missing. Add it to your .env file and restart CloudBot.")
    if not audio_bytes:
        raise VoiceInputError("The recording is empty. Please record your message again.")
    if len(audio_bytes) > 25 * 1024 * 1024:
        raise VoiceInputError("The recording is larger than 25 MB. Please record a shorter message.")

    try:
        client = Groq(api_key=GROQ_API_KEY)
        request = {
            "file": (filename or "cloudbot-recording.wav", audio_bytes, "audio/wav"),
            "model": GROQ_STT_MODEL,
            "response_format": "json",
            "temperature": 0.0,
            "prompt": (
                "Technical vocabulary: AWS, Amazon EC2, Boto3, CloudBot, t2.micro, t2.small, "
                "t3.micro, t3.small. مصطلحات تقنية: أمازون إي سي تو، كلاود بوت، تي تو دوت ميكرو."
            ),
        }
        if language in {"ar", "en"}:
            request["language"] = language

        result = client.audio.transcriptions.create(**request)
        transcript = (getattr(result, "text", None) or "").strip()
        if not transcript:
            raise VoiceInputError("I couldn't detect speech in that recording. Please try again.")
        return transcript
    except VoiceInputError:
        raise
    except Exception as exc:
        raise VoiceInputError(
            "Voice transcription failed. Check your internet connection, Groq API key, and Groq usage limits. "
            f"Details: {exc}"
        ) from exc


def _markdown_to_plain_text(markdown_text: str) -> str:
    """Remove common Markdown formatting before browser speech playback."""
    text = markdown_text or ""
    text = re.sub(r"```[\s\S]*?```", " Code block omitted. ", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^[\s]*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = text.replace("**", "").replace("__", "").replace("*", "")
    text = text.replace("|", " ")
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\n{2,}", ". ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:5000]


def render_speech_player(markdown_text: str) -> None:
    """Render a small read-aloud control beneath an assistant message."""
    import streamlit.components.v1 as components

    plain_text = _markdown_to_plain_text(markdown_text)
    if not plain_text:
        return

    js_text = json.dumps(plain_text, ensure_ascii=False)
    js_text = js_text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    component_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  html, body {{ margin: 0; padding: 0; background: transparent; overflow: hidden; }}
  body {{ font-family: Arial, sans-serif; color: #aaa; }}
  .row {{ display: flex; gap: 7px; align-items: center; height: 34px; }}
  button {{ border: 1px solid #454545; border-radius: 20px; padding: 5px 10px;
            background: #2b2b2b; color: #c8c8c8; cursor: pointer; font-size: 11px; }}
  button:hover {{ background: #3a3a3a; color: #fff; }}
  #status {{ color: #888; font-size: 10px; }}
</style>
</head>
<body>
  <div class="row">
    <button id="speak" type="button" title="Read this reply aloud">🔊 Listen</button>
    <button id="stop" type="button" title="Stop playback">Stop</button>
    <span id="status" aria-live="polite"></span>
  </div>
<script>
(() => {{
  const textToSpeak = {js_text};
  const status = document.getElementById('status');
  const speakButton = document.getElementById('speak');
  const stopButton = document.getElementById('stop');
  const isArabic = /[\\u0600-\\u06FF]/.test(textToSpeak);
  const targetLang = isArabic ? 'ar-EG' : 'en-US';

  function getVoice() {{
    const voices = window.speechSynthesis.getVoices();
    return voices.find(v => (v.lang || '').toLowerCase() === targetLang.toLowerCase()) ||
      voices.find(v => (v.lang || '').toLowerCase().startsWith(isArabic ? 'ar' : 'en')) || null;
  }}

  speakButton.addEventListener('click', () => {{
    if (!('speechSynthesis' in window) || !('SpeechSynthesisUtterance' in window)) {{
      status.textContent = 'Not supported in this browser.';
      return;
    }}
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(textToSpeak);
    utterance.lang = targetLang;
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    const voice = getVoice();
    if (voice) utterance.voice = voice;
    status.textContent = voice ? 'Playing' : (isArabic ? 'No Arabic voice installed' : 'Playing');
    utterance.onend = () => {{ status.textContent = 'Finished'; }};
    utterance.onerror = (event) => {{ status.textContent = 'Playback error: ' + event.error; }};
    window.speechSynthesis.speak(utterance);
  }});

  stopButton.addEventListener('click', () => {{
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    status.textContent = 'Stopped';
  }});
}})();
</script>
</body>
</html>"""
    components.html(component_html, height=38, scrolling=False)
