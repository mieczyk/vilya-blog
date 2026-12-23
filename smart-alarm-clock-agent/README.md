#ai #python #claude #linux

# Build a smart alarm clock with Claude Agent SDK (EN)
My first agent:
1. Create a new Python project managed by `uv` and install the Agent SDK package:
```bash
uv init --python 3.12 smart-alarm-clock-agent
cd smart-alarm-clock-agent
uv add claude-agent-sdk
```
2. The Python SDK bundles a native Claude Code binary so I don't need to have a separate Claude Code application in my system. However, if I want to use the my Claude Pro subscription instead of the Claude API (using the `ANTHROPIC_API_KEY` environment variable and billed separately), I must be signed in with my current Claude Plan. 
3. **Using the Claude plan is for personal use only!** If other people will use my agent I must switch to an API key.
4. Run the agent: `uv run agent.py`.
5. We can see that with Claud Agent SDK uses its built-in tools directly instead of implementing them on the fly.
6. `WebSearch` tool is for running a search-engine query and returning ranked results and the `WebFetch` tool is for retrieving the contents of a specific URL.
5. On Linux, Claude doesn't use the `Glob` and `Grep` tools by default for searching unless explicitly instructed to do so. Instead, it uses the `find` and `grep` commands through its `Bash` tool.
6. If we pass a set of tools as the `allowed_tools` parameter to the `ClaudeAgentOptions` object, we only **pre-approve these tools** (Claude can invoke them without requesting permission). Other tools remain available and can still be invoked, subject to the configured permission rules (the `permission_mode` parameter). If we want to **restrict the tools Claude can use**, we should use the `tools` parameter instead.

# References
- [Building agents with the Claude Agent SDK](https://claude.com/resources/articles/building-agents-with-the-claude-agent-sdk#testing-and-improving-your-agent) - general view of best practices for building AI agents based on Claude Code.
- [Claude: Agent SDK overview](https://code.claude.com/docs/en/agent-sdk/overview)