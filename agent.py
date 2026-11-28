"""Groq tool-calling layer. Tools only PREPARE actions; they never write to AWS."""

from __future__ import annotations

import json
from typing import Any

from groq import Groq

from config import ALLOWED_INSTANCE_TYPES, GROQ_API_KEY, GROQ_MODEL, OWNER_TAG
from aws_manager import CloudBotAWS, CloudBotError


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "request_create_ec2_instance",
            "description": (
                "Prepare a request to create exactly one EC2 instance. This tool does NOT create it. "
                "The application will ask the user to confirm before AWS is called. If the user asks "
                "for multiple instances, pass the actual requested count so the application can reject it."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "instance_type": {
                        "type": "string",
                        "description": "The exact instance type requested by the user. Use t2.micro when the user did not specify a type. The application rejects anything outside its micro/small allowlist.",
                    },
                    "purpose": {
                        "type": "string",
                        "description": "Short purpose for the instance tags, for example testing or coursework.",
                    },
                    "count": {
                        "type": "integer",
                        "minimum": 1,
                        "description": "How many instances the user actually requested. Only count=1 is allowed.",
                    },
                },
                "required": ["instance_type", "purpose", "count"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "request_terminate_ec2_instance",
            "description": (
                "Prepare a request to terminate ONE specific EC2 instance. This tool does NOT terminate it. "
                "Use an exact instance ID from the conversation or the recently-created CloudBot instance context."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "instance_id": {
                        "type": "string",
                        "description": "One exact EC2 instance ID, such as i-0123456789abcdef0.",
                    }
                },
                "required": ["instance_id"],
            },
        },
    },
]


BASE_SYSTEM_PROMPT = f"""You are CloudBot, a helpful chat-based AWS EC2 assistant.
Speak naturally and clearly. You may reply in Arabic or English, matching the user.

Your job:
- Explain EC2 concepts and help the user manage instances created by CloudBot.
- For a create request, call request_create_ec2_instance. Never claim an instance was created just because the tool prepared a request.
- For a terminate request, call request_terminate_ec2_instance. Never claim it was terminated just because the tool prepared a request.
- The application requires a separate explicit YES/NO confirmation after your preview. Never treat the user's original request as confirmation.
- Never ask to bypass confirmation.

Hard rules:
- Only these instance types are allowed: {', '.join(ALLOWED_INSTANCE_TYPES)}.
- If the user names an unsupported type (for example m5.large), pass that exact type to the tool so application code can reject it. Do not replace it with an allowed type.
- Only ONE instance may be requested per operation. Pass the actual number the user asked for. If they ask for 2 or more, pass that number; the application will reject it. Do not silently change their requested count to 1.
- Do not request or reveal AWS access keys, secret keys, or session tokens.
- Do not invent an instance ID, public IP, AWS result, or successful operation.
- CloudBot may terminate only instances that carry both Project=CloudBot and ManagedBy=CloudBot tags. The application checks these tags.
- For "terminate the instance I just created", use the most recently created ID from the context below if one is available. If no ID is available, ask the user for the instance ID.

When a tool returns pending_confirmation, explain the exact operation and ask the user to reply YES or NO. No AWS write operation has happened yet.
"""


def _prepare_tool_call(
    tool_name: str,
    arguments: dict[str, Any],
    aws: CloudBotAWS,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Validate tool arguments and create a pending action, without writing to AWS."""
    try:
        if tool_name == "request_create_ec2_instance":
            requested_count = arguments.get("count")
            if not isinstance(requested_count, int) or isinstance(requested_count, bool):
                return {"ok": False, "error": "The requested instance count must be a whole number."}, None
            if requested_count != 1:
                return {
                    "ok": False,
                    "error": "Guardrail blocked this request: CloudBot can create only ONE instance per request. Please make a new request for one instance.",
                }, None

            instance_type = str(arguments.get("instance_type", "")).strip()
            if instance_type not in ALLOWED_INSTANCE_TYPES:
                return {
                    "ok": False,
                    "error": f"Instance type not allowed. Allowed values: {', '.join(ALLOWED_INSTANCE_TYPES)}",
                }, None

            purpose = str(arguments.get("purpose", "testing")).strip()[:180] or "testing"
            pending = {
                "action": "create",
                "instance_type": instance_type,
                "purpose": purpose,
            }
            result = {
                "ok": True,
                "status": "pending_confirmation",
                "action": "create",
                "instance_type": instance_type,
                "count": 1,
                "region": aws.region,
                "purpose": purpose,
                "tags": {
                    "Project": "CloudBot",
                    "ManagedBy": "CloudBot",
                    "Owner": OWNER_TAG,
                    "Purpose": purpose,
                },
                "note": "No AWS create operation has been performed. Wait for explicit user confirmation.",
            }
            return result, pending

        if tool_name == "request_terminate_ec2_instance":
            instance_id = str(arguments.get("instance_id", "")).strip()
            details = aws.get_managed_instance(instance_id)
            pending = {"action": "terminate", "instance_id": instance_id}
            return {
                "ok": True,
                "status": "pending_confirmation",
                "action": "terminate",
                "instance": details,
                "note": "No AWS terminate operation has been performed. Wait for explicit user confirmation.",
            }, pending

        return {"ok": False, "error": f"Unknown tool: {tool_name}"}, None

    except CloudBotError as exc:
        return {"ok": False, "error": str(exc)}, None
    except (TypeError, ValueError, KeyError) as exc:
        return {"ok": False, "error": f"Invalid tool arguments: {exc}"}, None


def run_agent(
    user_text: str,
    history: list[dict[str, str]],
    aws: CloudBotAWS,
    recent_instance_ids: list[str] | None = None,
) -> tuple[str, dict[str, Any] | None]:
    """Ask Groq for a response and execute only safe preparation tools."""
    if not GROQ_API_KEY:
        return "Groq API key is missing. Add GROQ_API_KEY to your .env file, then restart Streamlit.", None

    recent_ids = recent_instance_ids or []
    context = "\nRecent CloudBot-created instance IDs in this chat (newest first): "
    context += ", ".join(recent_ids[:5]) if recent_ids else "none"
    system_prompt = BASE_SYSTEM_PROMPT + "\n" + context

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    messages.extend(history[-12:])
    messages.append({"role": "user", "content": user_text})

    try:
        client = Groq(api_key=GROQ_API_KEY)
        completion = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.2,
            max_completion_tokens=1200,
        )
        assistant_message = completion.choices[0].message
        tool_calls = assistant_message.tool_calls or []

        if not tool_calls:
            return assistant_message.content or "I couldn't generate a response. Please try again.", None

        # Reject multiple tool calls in one turn, even if a model attempts parallel calls.
        if len(tool_calls) != 1:
            return "For safety, CloudBot handles only one AWS operation at a time. Please send one request.", None

        tool_call = tool_calls[0]
        tool_name = tool_call.function.name
        try:
            arguments = json.loads(tool_call.function.arguments or "{}")
        except json.JSONDecodeError:
            return "The AI returned invalid tool arguments. Please rephrase your request and try again.", None

        tool_result, pending_action = _prepare_tool_call(tool_name, arguments, aws)

        # Follow the standard local tool-calling cycle: return the tool result to the LLM.
        assistant_tool_message = {
            "role": "assistant",
            "content": assistant_message.content or "",
            "tool_calls": [
                {
                    "id": tool_call.id,
                    "type": "function",
                    "function": {"name": tool_name, "arguments": tool_call.function.arguments or "{}"},
                }
            ],
        }
        tool_message = {
            "role": "tool",
            "tool_call_id": tool_call.id,
            "name": tool_name,
            "content": json.dumps(tool_result, ensure_ascii=False),
        }
        final_completion = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=messages + [assistant_tool_message, tool_message],
            temperature=0.2,
            max_completion_tokens=1200,
        )
        # We complete the normal tool-calling round-trip. The UI response below is
        # deliberately built from validated tool data, not free-form LLM output.
        _ = final_completion.choices[0].message.content or ""

        if not tool_result.get("ok"):
            return tool_result.get("error", "The request was blocked by a safety check."), None

        if pending_action and pending_action["action"] == "create":
            tags = tool_result.get("tags", {})
            tag_lines = "\n".join(f"- **{key}:** `{value}`" for key, value in tags.items())
            return (
                "### Create request prepared — confirmation required\n\n"
                f"- **Instance type:** `{tool_result['instance_type']}`\n"
                f"- **Count:** `{tool_result['count']}`\n"
                f"- **Region:** `{tool_result['region']}`\n"
                f"- **Purpose:** `{tool_result['purpose']}`\n\n"
                f"**Tags to be applied:**\n{tag_lines}\n\n"
                "No EC2 instance has been created yet. Reply **YES** to create this one instance, or **NO** to cancel.",
                pending_action,
            )

        if pending_action and pending_action["action"] == "terminate":
            instance = tool_result["instance"]
            return (
                "### Termination request prepared — confirmation required\n\n"
                f"- **Instance ID:** `{instance['instance_id']}`\n"
                f"- **Instance type:** `{instance['instance_type']}`\n"
                f"- **Current state:** `{instance['state']}`\n"
                f"- **Public IP:** `{instance['public_ip']}`\n"
                f"- **Purpose:** `{instance['purpose']}`\n\n"
                "Termination is permanent. No AWS terminate operation has happened yet. "
                "Reply **YES** to terminate this instance, or **NO** to cancel.",
                pending_action,
            )

        return "The request was not prepared. Please try again.", None

    except Exception as exc:  # API/network errors should not crash the Streamlit app.
        return f"I couldn't reach the AI service. Check your Groq API key, model name, and internet connection. Details: {exc}", None
