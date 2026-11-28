"""Central configuration for CloudBot."""

import os
from dotenv import load_dotenv

load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-east-1")).strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b").strip()
GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3-turbo").strip()
AMI_ID = os.getenv("AMI_ID", "").strip()
OWNER_TAG = os.getenv("OWNER_TAG", "CloudBotUser").strip() or "CloudBotUser"

# Explicit allowlist: all listed sizes are micro or small.
# Add another type only after checking that it is permitted in your lab/region.
ALLOWED_INSTANCE_TYPES = (
    "t2.micro",
    "t2.small",
    "t3.micro",
    "t3.small",
    "t3a.micro",
    "t3a.small",
)

AMI_NAME_FILTER = "al2023-ami-2023.*-kernel-*-x86_64"
