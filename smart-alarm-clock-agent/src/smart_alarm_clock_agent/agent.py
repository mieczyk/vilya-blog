import asyncio
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    Message,
    ResultMessage,
    query,
)


SYSTEM_PROMPT = """You are a senior Python developer.
Always remember to name things meaningfully.
DO ONLY THINGS YOU WERE ASKED IN THE PROMPT AND NOTHING MORE!"""


def extract_message_text(msg: Message) -> str:
    if isinstance(msg, AssistantMessage):
        for block in msg.content:
            if hasattr(block, "text"):
                return f"[*] REASONING: {block.text}"
            elif hasattr(block, "name"):
                return f"[*] TOOL: {block.name}"
    elif isinstance(msg, ResultMessage):
        return f"[*] FINAL RESULT: {msg.subtype}"


async def run_agent(
    prompt: str, allowed_tools: list[str], permission_mode: str
) -> None:
    print(f"[*] PROMPT: {prompt}")

    claude_options = ClaudeAgentOptions(
        # Auto-approve these tools.
        # Available tools reference: https://code.claude.com/docs/en/tools-reference.
        allowed_tools=allowed_tools,
        # Auto-approve file edits.
        # https://code.claude.com/docs/en/permissions
        permission_mode=permission_mode,
        system_prompt=SYSTEM_PROMPT,
    )

    # The main entry point that creates the agentic loop. It returns an async iterator.
    query_async = query(prompt=prompt, options=claude_options)

    # Agentic loop (it stops as soon as Claude finishes the task or hits an error).
    async for message in query_async:
        output = extract_message_text(message)
        if output:
            print(output)


async def main():
    await run_agent(
        prompt="Review utils.py for bugs that would cause crashes. Fix any issues you find.",
        allowed_tools=["Read", "Glob"],
        permission_mode="acceptEdits",
    )

    await run_agent(
        prompt="Add docstrings to all functions in utils.py.",
        allowed_tools=["Read", "Glob"],
        permission_mode="acceptEdits",
    )

    await run_agent(
        prompt="Verify if the utils.py file's code is complaint with the official online PEP8 document and refactor it if necessary.",
        allowed_tools=["Read", "Glob", "WebFetch"],
        permission_mode="acceptEdits",
    )

    await run_agent(
        prompt="Use the `ruff` tool against the `utils.py` file to lint the code.",
        allowed_tools=["Bash"],
        permission_mode="acceptEdits",
    )


asyncio.run(main())
