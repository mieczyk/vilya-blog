# ASI01: Agent Goal Hijack (EN)

#security #ai #owasp

- *OWASP Top 10 for Agentic Applications* is a good starting point for securing AI-based agenti systems, as it identifies the **10 major security risks** associated with AI agentrs and provides mitigation recommendations.
- We must remember that AI agents can significantly expand the attack surface. Therefore, it's recommended to **avoid giving the AI agents unnecessary autonomy**. The OWASP document calls this the ***Least Agency*** principle, extending the traditional *Least Privilege* principle to address the risks of *Excessive Agency*  (LLM03:2026).
- **Strong observability is critical in highly autonomous systems.** We need clear visibility into what agents are doing, why they are doing it, and which tools they are invoking. The ability to reconstruct and audit the decision-making process is also important.
# References
- [OWASP Top 10 For Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/)