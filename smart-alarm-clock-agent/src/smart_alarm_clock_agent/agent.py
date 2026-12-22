import asyncio
from claude_agent_sdk import AssistantMessage, ClaudeAgentOptions, Message, ResultMessage, query


def extract_message_text(msg: Message) -> str:
    if isinstance(msg, AssistantMessage):
        for block in msg.content:
            if hasattr(block, "text"):
                return f"REASONING: {block.text}"
            elif hasattr(block, "name"):
                return f"TOOL: {block.name}"
    elif isinstance(msg, ResultMessage):
        return f"FINAL RESULT: {msg.subtype}"


async def main():
    claude_options = ClaudeAgentOptions(
        # Auto-approve these tools.
        # Available tools reference: https://code.claude.com/docs/en/tools-reference.
        allowed_tools=["Read", "Glob"],
        # Auto-approve file edits.
        # https://code.claude.com/docs/en/permissions
        permission_mode="acceptEdits"
    )
    
    # The main entry point that creates the agentic loop. It returns an async iterator.
    query_async = query(
        prompt="Review utils.py for bugs that would cause crashes. Fix any issues you find.",
        options = claude_options
    )

    # Agentic loop (it stops as soon as Claude finishes the task or hits an error).
    async for message in query_async:
        output = extract_message_text(message)
        if output:
            print(output)


asyncio.run(main())