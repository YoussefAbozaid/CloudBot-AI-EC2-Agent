"""ChatGPT-style Streamlit interface for CloudBot with an integrated microphone composer."""

from __future__ import annotations

import html
import re
import streamlit as st

from agent import run_agent
from aws_manager import CloudBotAWS, CloudBotError
from config import AWS_REGION, GROQ_MODEL, GROQ_STT_MODEL
from voice import VoiceInputError, render_speech_player, transcribe_audio


st.set_page_config(
    page_title="CloudBot",
    page_icon="☁️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# -----------------------------------------------------------------------------
# ChatGPT-inspired dark interface. The microphone is part of st.chat_input itself
# (accept_audio=True), rather than a separate large recording panel.
# -----------------------------------------------------------------------------
st.markdown(
    """
    <style>
      :root { color-scheme: dark; }
      html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
        background: #212121 !important;
        color: #ececec !important;
      }
      [data-testid="stHeader"] {
        background: rgba(33, 33, 33, .92) !important;
        border-bottom: 1px solid rgba(255,255,255,.035);
      }
      [data-testid="stMainBlockContainer"] {
        max-width: 870px !important;
        padding: 18px 22px 120px !important;
      }
      [data-testid="stSidebar"] {
        background: #171717 !important;
        border-right: 1px solid #303030;
      }
      [data-testid="stSidebar"] * { color: #e8e8e8; }
      #MainMenu, footer { visibility: hidden; }
      .block-container { padding-top: 1.2rem; }

      .cb-topbar {
        display: flex; align-items: center; gap: 11px;
        padding: 4px 0 17px; margin-bottom: 12px;
        border-bottom: 1px solid rgba(255,255,255,.07);
      }
      .cb-brand-icon {
        width: 35px; height: 35px; border-radius: 12px;
        display: flex; align-items: center; justify-content: center;
        background: linear-gradient(145deg, #3b82f6, #7c3aed);
        box-shadow: 0 0 22px rgba(95,117,255,.24);
        font-size: 19px; animation: cb-float 4s ease-in-out infinite;
      }
      .cb-brand-name { color: #f7f7f7; font-size: 17px; font-weight: 650; letter-spacing: -.3px; }
      .cb-brand-sub { color: #929292; font-size: 11px; margin-top: 1px; }
      .cb-top-status {
        margin-left: auto; font-size: 11px; color: #a6e3b1;
        background: rgba(46,160,90,.12); border: 1px solid rgba(46,160,90,.22);
        padding: 5px 9px; border-radius: 30px;
      }

      .cb-welcome {
        min-height: 47vh; display: flex; flex-direction: column;
        align-items: center; justify-content: center; text-align: center;
        padding: 30px 12px 55px;
      }
      .cb-welcome-logo {
        width: 66px; height: 66px; border-radius: 23px;
        display: flex; align-items: center; justify-content: center;
        font-size: 31px; margin-bottom: 22px;
        background: linear-gradient(145deg, #333b50, #29263d);
        border: 1px solid rgba(255,255,255,.10);
        box-shadow: 0 10px 40px rgba(0,0,0,.22);
      }
      .cb-welcome h1 {
        color: #f3f3f3; font-size: clamp(25px, 4vw, 34px);
        line-height: 1.2; font-weight: 600; letter-spacing: -.8px;
        margin: 0 0 11px;
      }
      .cb-welcome p { color: #a0a0a0; font-size: 14px; max-width: 540px; line-height: 1.65; }
      .cb-suggestions {
        display: flex; flex-wrap: wrap; justify-content: center;
        gap: 8px; margin-top: 18px;
      }
      .cb-suggestion {
        color: #c9c9c9; border: 1px solid #414141; background: #2b2b2b;
        border-radius: 20px; padding: 8px 12px; font-size: 12px;
      }

      [data-testid="stChatMessage"] {
        background: transparent !important; border: 0 !important;
        padding: 13px 0 !important; gap: 13px !important;
      }
      .cb-user-row { display: flex; justify-content: flex-end; width: 100%; margin: 13px 0 18px; }
      .cb-user-bubble {
        max-width: min(78%, 680px); color: #f1f1f1; background: #303030;
        border: 1px solid rgba(255,255,255,.055); border-radius: 22px;
        padding: 11px 16px; line-height: 1.65; font-size: 15px;
        white-space: pre-wrap; overflow-wrap: anywhere;
      }
      [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p {
        color: #e8e8e8; line-height: 1.68;
      }
      [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] code {
        color: #e5c07b; background: #303030; border-radius: 5px;
      }
      [data-testid="stChatMessage"] [data-testid="stChatMessageAvatar"] {
        background: #303030; border: 1px solid #454545;
      }

      /* Native Streamlit chat composer, including the built-in microphone button. */
      [data-testid="stChatInput"] {
        max-width: 870px !important; margin: 0 auto !important;
        background: #303030 !important; border: 1px solid #4a4a4a !important;
        border-radius: 26px !important; box-shadow: 0 8px 30px rgba(0,0,0,.24) !important;
        padding: 5px 8px !important;
      }
      [data-testid="stChatInput"]:focus-within {
        border-color: #666 !important; box-shadow: 0 0 0 1px rgba(255,255,255,.07), 0 8px 30px rgba(0,0,0,.28) !important;
      }
      [data-testid="stChatInput"] textarea {
        color: #f4f4f4 !important; font-size: 15px !important;
      }
      [data-testid="stChatInput"] textarea::placeholder { color: #999 !important; }
      [data-testid="stChatInput"] button {
        border-radius: 50% !important; transition: transform .15s ease, background .15s ease;
      }
      [data-testid="stChatInput"] button:hover { transform: scale(1.06); }
      [data-testid="stBottomBlockContainer"] {
        background: linear-gradient(180deg, rgba(33,33,33,0), #212121 26%) !important;
        padding-top: 20px !important; padding-bottom: 18px !important;
      }
      [data-testid="stBottomBlockContainer"] > div { max-width: 870px !important; }

      .cb-activity {
        display: flex; align-items: center; gap: 12px;
        padding: 9px 0 13px; animation: cb-fade-in .28s ease both;
      }
      .cb-thinking-orb {
        width: 38px; height: 38px; flex: 0 0 38px; position: relative;
        border-radius: 14px; display: flex; align-items: center; justify-content: center;
        background: linear-gradient(145deg, #343d53, #352b4e);
        border: 1px solid rgba(169,160,255,.25); font-size: 19px;
      }
      .cb-thinking-orb:after {
        content: ""; position: absolute; inset: -4px; border-radius: 17px;
        border: 1px solid rgba(139,130,255,.38);
        animation: cb-orbit 2.2s ease-out infinite;
      }
      .cb-activity-title { font-size: 13px; color: #e7e7e7; font-weight: 600; }
      .cb-activity-sub { color: #9b9b9b; font-size: 12px; margin-top: 3px; }
      .cb-dots { display: inline-flex; gap: 3px; margin-left: 5px; vertical-align: middle; }
      .cb-dots i {
        width: 4px; height: 4px; border-radius: 50%; background: #b7aaff;
        display: inline-block; animation: cb-dot 1.05s infinite ease-in-out;
      }
      .cb-dots i:nth-child(2) { animation-delay: .15s; }
      .cb-dots i:nth-child(3) { animation-delay: .30s; }
      .cb-answer { animation: cb-fade-in .32s ease both; }
      .cb-muted { color: #969696; font-size: 12px; }

      @keyframes cb-dot { 0%, 60%, 100% { opacity: .28; transform: translateY(0); } 30% { opacity: 1; transform: translateY(-4px); } }
      @keyframes cb-orbit { 0% { transform: scale(.92); opacity: .7; } 100% { transform: scale(1.24); opacity: 0; } }
      @keyframes cb-float { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-3px); } }
      @keyframes cb-fade-in { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: translateY(0); } }

      @media (max-width: 650px) {
        [data-testid="stMainBlockContainer"] { padding-left: 13px !important; padding-right: 13px !important; }
        .cb-top-status { display: none; }
        .cb-welcome { min-height: 42vh; }
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# -----------------------------------------------------------------------------
# Session state
# -----------------------------------------------------------------------------
if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
# Remove the greeting from the previous UI version so the new welcome screen appears.
if (
    len(st.session_state.chat_messages) == 1
    and st.session_state.chat_messages[0].get("role") == "assistant"
    and str(st.session_state.chat_messages[0].get("content", "")).startswith("Hi! I'm CloudBot")
):
    st.session_state.chat_messages = []
if "pending_action" not in st.session_state:
    st.session_state.pending_action = None
if "recent_instance_ids" not in st.session_state:
    st.session_state.recent_instance_ids = []


@st.cache_resource
def get_aws_manager() -> CloudBotAWS:
    return CloudBotAWS()


aws = get_aws_manager()


def _activity_html(subtitle: str) -> str:
    safe_subtitle = html.escape(subtitle)
    return f"""
    <div class="cb-activity" role="status" aria-live="polite">
      <div class="cb-thinking-orb">🤖</div>
      <div>
        <div class="cb-activity-title">CloudBot</div>
        <div class="cb-activity-sub">{safe_subtitle}<span class="cb-dots"><i></i><i></i><i></i></span></div>
      </div>
    </div>
    """


def normalize_confirmation(text: str) -> str:
    text = text.strip().lower()
    text = text.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
    text = re.sub(r"[\u064B-\u065F\u0670]", "", text)
    text = re.sub(r"[^\w\s]", "", text).strip()
    return re.sub(r"\s+", " ", text)


def classify_confirmation(text: str) -> str:
    normalized = normalize_confirmation(text)
    yes_words = {
        "yes", "y", "confirm", "confirmed", "approve", "approved",
        "نعم", "ايوه", "ايوا", "اه", "موافق", "موافقه", "اوافق", "اكد", "تاكيد", "نفذ",
        "اه نفذ", "ايوه نفذ", "ايوا نفذ", "ماشي", "ماشي نفذ", "تمام", "تمام نفذ",
        "موافق نفذ", "ايوه موافق", "اه موافق", "اعملها", "نفذها", "توكل", "توكل على الله",
    }
    no_words = {
        "no", "n", "cancel", "رفض", "لا", "الغاء", "الغيه", "مش موافق", "مش موافقه",
        "لا تلغي", "الغيه من فضلك",
    }
    if normalized in yes_words:
        return "yes"
    if normalized in no_words:
        return "no"
    return "other"


def perform_confirmed_action(action: dict) -> str:
    """Perform the pending AWS write only after an explicit confirmation."""
    try:
        if action["action"] == "create":
            result = aws.create_instance(
                instance_type=action["instance_type"],
                purpose=action["purpose"],
            )
            instance_id = result["instance_id"]
            st.session_state.recent_instance_ids.insert(0, instance_id)
            st.session_state.recent_instance_ids = st.session_state.recent_instance_ids[:5]
            return (
                "### ✅ EC2 instance created successfully\n\n"
                f"- **Instance ID:** `{instance_id}`\n"
                f"- **Instance type:** `{result['instance_type']}`\n"
                f"- **State:** `{result['state']}`\n"
                f"- **Public IP:** `{result['public_ip']}`\n"
                f"- **Private IP:** `{result['private_ip']}`\n"
                f"- **AMI:** `{result['ami_id']}`\n"
                f"- **Region:** `{result['region']}`\n\n"
                "CloudBot tags were applied to the EC2 instance and its root volume."
            )

        if action["action"] == "terminate":
            result = aws.terminate_instance(action["instance_id"])
            return (
                "### 🛑 Termination request sent to AWS\n\n"
                f"- **Instance ID:** `{result['instance_id']}`\n"
                f"- **Previous state:** `{result['previous_state']}`\n"
                f"- **Current state:** `{result['current_state']}`\n\n"
                f"{result['message']}"
            )

        return "Unknown pending operation. No AWS action was performed."
    except (CloudBotError, KeyError) as exc:
        return f"### ❌ AWS operation failed\n\n{exc}"


def handle_text_message(user_text: str) -> None:
    """Append a user message, show a live activity animation, and handle the turn."""
    cleaned_prompt = user_text.strip()
    if not cleaned_prompt:
        return

    st.session_state.chat_messages.append({"role": "user", "content": cleaned_prompt})

    with st.chat_message("assistant", avatar="🤖"):
        activity = st.empty()
        if st.session_state.pending_action:
            activity.markdown(_activity_html("Checking your confirmation..."), unsafe_allow_html=True)
            decision = classify_confirmation(cleaned_prompt)
            if decision == "yes":
                confirmed_action = st.session_state.pending_action
                # Clear first to ensure the same pending request cannot run twice.
                st.session_state.pending_action = None
                activity.markdown(_activity_html("Executing the approved AWS operation..."), unsafe_allow_html=True)
                answer = perform_confirmed_action(confirmed_action)
            elif decision == "no":
                st.session_state.pending_action = None
                answer = "Operation cancelled. No create or terminate request was sent to AWS."
            else:
                answer = (
                    "A confirmation is pending. Reply **YES** (or **أيوه**) to execute the exact operation shown, "
                    "or **NO** (or **لأ**) to cancel it."
                )
        else:
            activity.markdown(_activity_html("Thinking"), unsafe_allow_html=True)
            previous_history = st.session_state.chat_messages[:-1]
            answer, pending_action = run_agent(
                user_text=cleaned_prompt,
                history=previous_history,
                aws=aws,
                recent_instance_ids=st.session_state.recent_instance_ids,
            )
            st.session_state.pending_action = pending_action

        activity.empty()
        st.markdown(answer)

    st.session_state.chat_messages.append({"role": "assistant", "content": answer})
    st.rerun()


# -----------------------------------------------------------------------------
# Sidebar: settings and safety information
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### ☁️ CloudBot")
    st.caption("EC2 automation assistant")
    st.divider()
    st.markdown("**Project settings**")
    st.write(f"AWS Region: `{AWS_REGION}`")
    st.write(f"Groq model: `{GROQ_MODEL}`")
    st.write(f"Speech-to-text: `{GROQ_STT_MODEL}`")
    st.caption("AWS credentials are read from your environment; they are not stored in this app.")

    if st.button("Test AWS connection", use_container_width=True):
        try:
            identity = aws.get_identity()
            st.success("AWS credentials are working.")
            st.write(f"Account: `{identity['account']}`")
            st.caption(identity["arn"])
        except CloudBotError as exc:
            st.error(str(exc))

    if st.button("New chat / cancel pending action", use_container_width=True):
        st.session_state.chat_messages = []
        st.session_state.pending_action = None
        st.session_state.recent_instance_ids = []
        st.rerun()

    st.divider()
    st.markdown("**Built-in guardrails**")
    st.markdown(
        "- Micro/small instance types only\n"
        "- Exactly one instance per request\n"
        "- YES confirmation before create/terminate\n"
        "- CloudBot tags required\n"
        "- Terminate CloudBot-managed instances only"
    )
    st.divider()
    st.caption("Voice input: Groq Whisper. Voice playback: browser-installed speech voices.")


# -----------------------------------------------------------------------------
# Header and conversation history
# -----------------------------------------------------------------------------
st.markdown(
    """
    <div class="cb-topbar">
      <div class="cb-brand-icon">☁️</div>
      <div>
        <div class="cb-brand-name">CloudBot</div>
        <div class="cb-brand-sub">Your AI assistant for Amazon EC2</div>
      </div>
      <div class="cb-top-status">● AWS assistant</div>
    </div>
    """,
    unsafe_allow_html=True,
)

if not st.session_state.chat_messages:
    st.markdown(
        """
        <div class="cb-welcome">
          <div class="cb-welcome-logo">🤖</div>
          <h1>What can I help you with?</h1>
          <p>Talk to CloudBot or type a message to create and manage your CloudBot EC2 instances.
             Arabic and English are supported. Every create or terminate action requires your confirmation.</p>
          <div class="cb-suggestions">
            <span class="cb-suggestion">Create one t2.micro for testing</span>
            <span class="cb-suggestion">Show my recent instance</span>
            <span class="cb-suggestion">Terminate my last instance</span>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

assistant_message_indexes = [
    index for index, item in enumerate(st.session_state.chat_messages) if item.get("role") == "assistant"
]
latest_assistant_index = assistant_message_indexes[-1] if assistant_message_indexes else None

for index, message in enumerate(st.session_state.chat_messages):
    role = message.get("role", "assistant")
    content = message.get("content", "")
    if role == "user":
        safe_content = html.escape(content).replace("\n", "<br>")
        st.markdown(
            f'<div class="cb-user-row"><div class="cb-user-bubble">{safe_content}</div></div>',
            unsafe_allow_html=True,
        )
    else:
        with st.chat_message("assistant", avatar="🤖"):
            st.markdown(content)
            if index == latest_assistant_index:
                render_speech_player(content)


# -----------------------------------------------------------------------------
# Single integrated composer: text + built-in microphone in the same control.
# -----------------------------------------------------------------------------
chat_event = st.chat_input(
    "Message CloudBot... (type or use the microphone)",
    key="cloudbot_chat_composer",
    accept_audio=True,
    audio_sample_rate=16000,
    submit_mode="disable",
)

if chat_event is not None:
    typed_text = (getattr(chat_event, "text", "") or "").strip()
    audio_recording = getattr(chat_event, "audio", None)
    audio_transcript = ""

    if audio_recording is not None:
        with st.chat_message("assistant", avatar="🤖"):
            transcribing = st.empty()
            transcribing.markdown(_activity_html("Listening to your voice message and transcribing it"), unsafe_allow_html=True)
            try:
                audio_transcript = transcribe_audio(
                    audio_bytes=audio_recording.getvalue(),
                    filename=getattr(audio_recording, "name", "cloudbot-recording.wav"),
                    language=None,  # Auto-detect Arabic or English.
                )
                transcribing.empty()
                st.caption("Voice recognized")
                st.markdown(f"> {audio_transcript}")
            except VoiceInputError as exc:
                transcribing.empty()
                st.error(str(exc))
                audio_transcript = ""

    if typed_text and audio_transcript:
        submitted_text = f"{typed_text}\n{audio_transcript}"
    else:
        submitted_text = typed_text or audio_transcript

    if submitted_text:
        handle_text_message(submitted_text)
