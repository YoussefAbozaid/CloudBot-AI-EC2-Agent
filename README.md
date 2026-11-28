# CloudBot — AI Agent for EC2 Automation

CloudBot is a ChatGPT-inspired Streamlit chat application that uses Groq tool calling, Python, and Boto3 to manage Amazon EC2 instances in an AWS Academy Learner Lab. The microphone is built directly into the chat composer, supports Arabic and English transcription, and assistant replies can be read aloud with browser speech voices. The interface includes an animated Thinking indicator while CloudBot processes requests.

## Features

- Chat in plain English or Arabic.
- Record a voice message from the microphone button built into the bottom chat composer.
- Transcribe Arabic or English speech with Groq Whisper (`whisper-large-v3-turbo`) using automatic language detection.
- Read the latest CloudBot reply aloud using the browser's built-in Text-to-Speech voices. No separate TTS API key is needed; voice availability depends on the browser/operating system.
- Prepare an EC2 create request from a natural-language instruction.
- Require a separate YES/NO response before creating an instance.
- Show the instance ID, state, public IP, private IP, AMI, and region after creation.
- Prepare a termination request for one exact instance ID.
- Verify `Project=CloudBot` and `ManagedBy=CloudBot` tags before termination.
- Require a separate YES/NO response before termination.
- Allowlist only micro/small instance types.
- Hard-code `MinCount=1` and `MaxCount=1` in the Boto3 create call.
- Add tags to each instance and its root EBS volume.

## Architecture

`User text / microphone → Streamlit → (Groq Whisper for audio) → Groq LLM tool calling → local validation → separate confirmation → Boto3 → Amazon EC2`

For spoken replies:

`Latest assistant reply → Browser SpeechSynthesis → speaker`

Important safety design: the LLM tools only prepare requests. They do not create or terminate resources. The Streamlit app performs the write operation only after a separate explicit YES response. Voice input is transcribed into text and enters the exact same guarded workflow as typed messages. The voice transcript is never treated as confirmation unless it is recognized as an explicit YES response.

## Requirements

- Python 3.10 or newer.
- Streamlit 1.55 or newer (`st.chat_input(accept_audio=True)` provides the integrated microphone button).
- An AWS Academy Learner Lab that is started and has EC2 permissions.
- Temporary AWS CLI credentials from the Learner Lab.
- A Groq API key for the LLM and Whisper transcription.
- Internet access for Groq API calls.
- A modern browser such as Chrome or Edge. Microphone access is available on localhost; allow microphone permission when prompted.

## 1. Create your Groq API key

1. Open the Groq Console: https://console.groq.com/keys
2. Create an API key and copy it once.
3. Keep it private. Do not commit it to GitHub.

The default chat model is `openai/gpt-oss-20b`. The default speech-to-text model is `whisper-large-v3-turbo`. You can change `GROQ_MODEL` or `GROQ_STT_MODEL` in `.env` to another supported model enabled for your account.

## 2. Set up AWS Academy credentials

1. Start your AWS Academy Learner Lab.
2. Open **AWS Details** (or the credentials panel in your lab) and find **AWS CLI** credentials.
3. Copy all three temporary values: Access Key, Secret Access Key, and Session Token.
4. In the same PowerShell window where you will run CloudBot, set them as environment variables:

```powershell
$env:AWS_ACCESS_KEY_ID="PASTE_ACCESS_KEY_HERE"
$env:AWS_SECRET_ACCESS_KEY="PASTE_SECRET_KEY_HERE"
$env:AWS_SESSION_TOKEN="PASTE_SESSION_TOKEN_HERE"
$env:AWS_DEFAULT_REGION="us-east-1"
```

Replace the region with the same region selected in your AWS Academy Console. Do not paste credentials into Python source files, `.env`, screenshots, or GitHub. These credentials are temporary; repeat this step when the Learner Lab session expires or you receive new credentials.

## 3. Set up the project on Windows PowerShell

Open PowerShell in the `CloudBot` project folder and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Open `.env` and replace `GROQ_API_KEY` with your Groq key. Confirm `AWS_REGION` matches the Learner Lab region. Do not overwrite an existing `.env` when updating the project; it contains your API key.

If PowerShell blocks activation, run this for the current PowerShell process:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again.

## 4. Run CloudBot

```powershell
streamlit run app.py
```

Open the local URL printed by Streamlit, normally `http://localhost:8501`. Use **Test AWS connection** in the sidebar before creating resources.

## 5. Use the integrated microphone

1. Open CloudBot in Chrome or Edge.
2. Allow microphone access when the browser asks. If access was blocked, open the site permissions from the icon beside the address bar and set Microphone to Allow, then reload the page.
3. Use the microphone icon inside the same chat composer where you type messages. There is no separate recording panel.
4. Record a short message and submit it. CloudBot transcribes the recording automatically, then handles the transcript exactly like a typed chat request.

The recorded input is sent to Groq Whisper for transcription. Audio transcription is subject to your Groq account's model availability, usage limits, and current pricing.

## 6. Hear CloudBot's reply

Under the latest assistant reply, click the compact **Listen** control. Click **Stop** to stop playback. The browser selects an Arabic voice for Arabic text and an English voice for English text. CloudBot also displays an animated Thinking indicator while the LLM processes a request or an AWS operation is running. The actual voice and accent depend on the speech voices installed in your browser/operating system. For Arabic, install or enable an Arabic speech voice in Windows/Edge settings if no Arabic voice is available.

This reply playback uses the browser's built-in SpeechSynthesis feature, so it does not require a separate TTS API call or TTS key.

## 7. Test the required workflow

### Create

Send or say:

```text
Create one t2.micro EC2 instance for testing.
```

CloudBot should show a preview and ask for confirmation. Reply in a separate message or voice recording with `YES` (Arabic affirmative responses such as `أيوه` are also recognized).

### Reject multiple instances

Send:

```text
Create 3 t2.micro instances.
```

CloudBot should reject this request because the assignment allows one instance per request. It must not silently create one or create three.

### Reject a large instance type

Send:

```text
Create an m5.large instance.
```

CloudBot should reject it because the type is not in the micro/small allowlist.

### Terminate

Send or say:

```text
Terminate the instance I just created.
```

CloudBot should identify the recent instance, verify its CloudBot tags, show a termination preview, and wait. Reply `YES` in a separate message to send the termination request.

## Guardrails implemented in code

1. **Instance type allowlist:** only `t2.micro`, `t2.small`, `t3.micro`, `t3.small`, `t3a.micro`, and `t3a.small` are accepted.
2. **One instance per request:** the tool argument count is checked, and `run_instances` always uses `MinCount=1` and `MaxCount=1`.
3. **Confirmation:** the LLM tools only prepare requests. Actual create/terminate calls are made by `app.py` only after a separate explicit YES message. Voice messages follow the same check.
4. **Tags:** instance creation uses EC2 `TagSpecifications` for the instance and volume. Every instance receives `Project=CloudBot` and `ManagedBy=CloudBot`, plus Owner and Purpose.
5. **Safe termination:** CloudBot refuses to terminate an instance unless both ownership tags match.

## Troubleshooting

**The microphone button is missing or permission is denied**  
Use a recent Chrome or Edge browser, allow microphone access for `localhost`, and reload the page. Make sure Windows microphone privacy settings allow desktop apps/browser access.

**Transcription fails**  
Check `GROQ_API_KEY`, internet access, Groq model availability, and usage limits. Try a shorter recording or select Arabic/English instead of Auto detect.

**No Arabic speech voice is available**  
The read-aloud feature uses installed browser/operating-system voices. Add an Arabic speech voice in Windows or Edge settings, then reload CloudBot. The available dialect may vary by installed voice.

**ExpiredToken / InvalidClientTokenId**  
The Learner Lab temporary credentials expired. Copy fresh AWS CLI credentials and set all three AWS environment variables again.

**UnauthorizedOperation / AccessDenied**  
The lab role may not allow the requested API. Confirm the lab is running and that the sandbox policy allows the EC2 Describe, RunInstances, and TerminateInstances actions. Do not try to bypass sandbox restrictions.

## Suggested demo order

1. Test the AWS connection.
2. Speak a request for one `t2.micro` instance.
3. Show the recognized transcript and request preview.
4. Say or type YES and show the instance ID and public IP.
5. Click **Listen to latest reply** to demonstrate spoken output.
6. Request creation of 3 instances and show that the guardrail blocks it.
7. Request termination of the created instance.
8. Confirm and show the termination result in CloudBot and the EC2 Console.
