# ASI01: Agent Goal Hijack (EN)

#security #ai #owasp

- The most important rules for securing AI agents:
	- *OWASP Top 10 for Agentic Applications* is a good starting point for securing AI-based agentic systems, as it identifies the **10 major security risks** associated with AI agents and provides mitigation recommendations.
	- We must remember that AI agents can significantly expand the attack surface. Therefore, it's recommended to **avoid giving the AI agents unnecessary autonomy**. The OWASP document calls this the ***Least Agency*** principle, extending the traditional *Least Privilege* principle to address the risks of *Excessive Agency*  (LLM03:2026).
	- **Strong observability is critical in highly autonomous systems.** We need clear visibility into what agents are doing, why they are doing it, and which tools they are invoking. The ability to reconstruct and audit the decision-making process is also important.
- **The *Agent Goal Hijack* threat**.
	- This threat involves **manipulating an AI agent's intended objectives, task selection, planning, decision-making pathways to redirect its behavior towards an unintended goal** (e.g. attacker-controlled).
	- It can be achieved through **malicious instruction injection**, including direct or indirect prompt injection, deceptive tool output, forged agent-to-agent messages, and poisoned external data.
	- The underlying vulnerability stems from how LLMs process natural-language instructions and contextual information. They cannot reliably distinguish legitimate and trusted instructions from attacker-controlled instructions smuggled within otherwise valid content.
	- Popular examples:
		- **Indirect prompt injection:** AI agents that browse external web pages or process documents can encounter malicious instructions embedded in their content and inadvertently follow them.
		- **Indirect prompt injection:** AI agents with access to email or messaging platforms can receive messages containing malicious instructions from external senders.

# References
- [OWASP Top 10 For Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/)