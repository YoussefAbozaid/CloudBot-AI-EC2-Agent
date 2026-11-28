# CloudBot — AI-Powered EC2 Automation Agent

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=25&pause=1000&color=38BDF8&center=true&vCenter=true&width=750&lines=Meet+CloudBot+%F0%9F%A4%96;Your+AI+Agent+for+AWS+EC2+Automation;Talk+to+AWS+in+Natural+Language;Powered+by+Groq+%7C+Python+%7C+Boto3" alt="CloudBot Animated Header" />

<br/>

**An AI-powered conversational agent that makes Amazon EC2 management easier through natural language and voice commands.**

<br/>

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Framework-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![AWS](https://img.shields.io/badge/AWS-EC2-FF9900?style=for-the-badge&logo=amazonaws&logoColor=white)](https://aws.amazon.com/ec2/)
[![Groq](https://img.shields.io/badge/Groq-LLM%20%26%20Whisper-F55036?style=for-the-badge)](https://groq.com/)
[![Boto3](https://img.shields.io/badge/Boto3-AWS%20SDK-232F3E?style=for-the-badge&logo=amazonaws&logoColor=white)](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)

<br/>

[Features](#-features) •
[Architecture](#-architecture) •
[Installation](#-installation) •
[Usage](#-usage) •
[Security](#-security-guardrails) •
[Project Structure](#-project-structure)

</div>

---

## Overview

**CloudBot** is an AI-powered conversational application designed to simplify Amazon EC2 instance management.

Instead of navigating multiple AWS Console pages or writing commands manually, users can communicate with CloudBot using natural language in **Arabic or English**.

CloudBot interprets user requests through a Large Language Model (LLM), prepares the appropriate EC2 operation, and executes it through Python's Boto3 SDK only after receiving explicit user confirmation.

The application also supports voice input and spoken responses, providing a more interactive cloud-management experience.

## Features

### AI-Powered Interaction
- Natural-language conversations in Arabic and English.
- LLM-powered request understanding using Groq.
- Tool-calling workflow for preparing EC2 operations.
- ChatGPT-inspired conversational interface.

### Voice Interaction
- Integrated microphone inside the chat composer.
- Speech-to-text using Groq Whisper.
- Arabic and English automatic language detection.
- Browser-based Text-to-Speech for assistant responses.
- Animated Thinking indicator while processing requests.

### Amazon EC2 Automation
- Create one EC2 instance from a natural-language request.
- Terminate CloudBot-managed instances.
- Display instance ID, state, public IP, private IP, AMI, and AWS region.
- Automatically apply ownership and project tags.
- Support for selected micro and small instance types.

### Safety First
- Explicit YES/NO confirmation before creating instances.
- Explicit YES/NO confirmation before terminating instances.
- One instance per request.
- Instance-type allowlist.
- Ownership verification before termination.

---

## Architecture

CloudBot connects conversational AI with AWS infrastructure through a controlled execution workflow.

```mermaid
flowchart TD
    A["User"] --> B["Streamlit Chat Interface"]

    B --> C{"Input Type"}

    C -->|Text| D["Natural Language Request"]
    C -->|Voice| E["Groq Whisper STT"]

    E --> D

    D --> F["Groq LLM"]
    F --> G["Tool Calling"]
    G --> H["Request Validation"]

    H --> I["Confirmation Preview"]
    I --> J{"User Confirmation"}

    J -->|NO| K["Cancel Operation"]
    J -->|YES| L["Python Boto3 SDK"]

    L --> M["Amazon EC2"]
    M --> N["Operation Result"]

    N --> B
```

### Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| Streamlit | Interactive chat interface |
| Groq API | LLM inference and tool calling |
| GPT-OSS-20B | Default conversational model |
| Whisper Large V3 Turbo | Speech-to-text |
| Boto3 | AWS SDK for Python |
| Amazon EC2 | Cloud infrastructure |
| Browser SpeechSynthesis | Text-to-speech |
| HTML / CSS / JavaScript | UI customization |

---

## Security Guardrails

CloudBot is designed with safety restrictions to prevent unintended AWS operations.

| Guardrail | Implementation |
|---|---|
| Instance Types | Only approved micro/small types |
| Instance Count | Exactly one instance per request |
| Creation Confirmation | Separate explicit YES required |
| Termination Confirmation | Separate explicit YES required |
| Ownership Verification | Requires `Project=CloudBot` and `ManagedBy=CloudBot` |
| Resource Tagging | Applies project and ownership tags |
| Execution Control | LLM prepares operations; application executes them after confirmation |

**Important:** The LLM does not directly execute AWS operations. It prepares structured requests, while the application validates them and waits for explicit confirmation before making changes.

---

## Installation

### Prerequisites

Before running CloudBot, make sure you have:

- Python 3.10 or newer.
- An AWS Academy Learner Lab with EC2 permissions.
- A Groq API key.
- Git installed.
- A modern browser such as Chrome or Edge.

### 1. Clone the Repository

```bash
git clone https://github.com/YoussefAbozaid/CloudBot-AI-EC2-Agent.git

cd CloudBot-AI-EC2-Agent
```

### 2. Create a Virtual Environment

```powershell
py -m venv .venv

.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### 3. Install Dependencies

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create your local `.env` file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure your Groq API key:

```env
GROQ_API_KEY=your_groq_api_key

GROQ_MODEL=openai/gpt-oss-20b

GROQ_STT_MODEL=whisper-large-v3-turbo

AWS_REGION=us-east-1

AMI_ID=

OWNER_TAG=CloudBotUser
```

Never upload your `.env` file or API keys to GitHub.

### 5. Configure AWS Academy Credentials

Start your AWS Academy Learner Lab and obtain your temporary AWS CLI credentials.

In PowerShell, set:

```powershell
$env:AWS_ACCESS_KEY_ID="YOUR_ACCESS_KEY"

$env:AWS_SECRET_ACCESS_KEY="YOUR_SECRET_KEY"

$env:AWS_SESSION_TOKEN="YOUR_SESSION_TOKEN"

$env:AWS_DEFAULT_REGION="us-east-1"
```

Make sure the selected region matches your AWS Academy environment.

**Note:** AWS Academy credentials are temporary and must be refreshed when the Learner Lab session expires.

### 6. Run CloudBot

```bash
streamlit run app.py
```

Open the local URL displayed in your terminal, usually:

```text
http://localhost:8501
```

---

## Usage

### 1. Create an EC2 Instance

Send a natural-language request:

```text
Create one t2.micro EC2 instance for testing.
```

CloudBot will:

1. Understand the request.
2. Prepare the EC2 configuration.
3. Validate the requested instance type.
4. Display a confirmation preview.
5. Wait for your explicit YES response.
6. Create the instance using Boto3.
7. Display the instance details.

### 2. Reject Unsafe Requests

For example:

```text
Create 3 t2.micro instances.
```

CloudBot rejects the request because only one instance is allowed per request.

Another example:

```text
Create an m5.large instance.
```

CloudBot rejects the request because the instance type is outside the approved allowlist.

### 3. Terminate an EC2 Instance

Send:

```text
Terminate the instance I just created.
```

CloudBot identifies the target instance, verifies its ownership tags, displays a termination preview, and waits for your explicit confirmation.

### 4. Use Voice Commands

- Click the microphone inside the chat composer.
- Record your request in Arabic or English.
- Submit the recording.
- CloudBot transcribes it using Whisper.
- The request enters the same validation and confirmation workflow as typed messages.

You can also use the Listen control to hear CloudBot's latest response.

---

## Project Structure

```text
CloudBot-AI-EC2-Agent/
│
├── app.py              # Streamlit application and chat interface
├── agent.py            # AI agent and tool-calling workflow
├── aws_manager.py      # AWS EC2 operations using Boto3
├── config.py           # Application configuration
├── voice.py            # Voice transcription functionality
│
├── .env.example        # Environment variables template
├── .gitignore          # Files excluded from Git
├── requirements.txt    # Python dependencies
└── README.md           # Project documentation
```

---

## Troubleshooting

| Problem | Possible Solution |
|---|---|
| `ExpiredToken` | Refresh AWS Academy temporary credentials |
| `AccessDenied` | Check Learner Lab permissions |
| Microphone unavailable | Allow microphone access in your browser |
| Transcription failure | Verify Groq API key and model availability |
| Missing Arabic voice | Enable an Arabic speech voice in Windows or Edge |
| Streamlit startup error | Verify the virtual environment and dependencies |

---

## Future Improvements

Potential directions for future development:

- Support additional AWS services such as S3 and Lambda.
- Introduce a modular Skills system for reusable cloud workflows.
- Add execution history and audit logs.
- Improve infrastructure monitoring and reporting.
- Add more advanced agent planning and validation.

---

## About the Developer

**Youssef Abozaid**

Data Science & Artificial Intelligence Student | Aspiring AI Engineer

Interested in Artificial Intelligence, Machine Learning, Deep Learning, LLMs, and Cloud Technologies.

<div align="center">

[![GitHub](https://img.shields.io/badge/GitHub-YoussefAbozaid-181717?style=for-the-badge&logo=github)](https://github.com/YoussefAbozaid)

<br/>

**Built with Python, AI, and AWS.**

*Making cloud automation more accessible through natural language.*

</div>
