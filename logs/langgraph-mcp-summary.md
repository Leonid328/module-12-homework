MCP notes

- langgraph-threads.md: A LangGraph agent can store its messages in a checkpointer under a thread id. If the process stops, starting again with the same thread id loads that checkpoint.
- mcp-basics.md: MCP (Model Context Protocol) is a way for an agent host to talk to a tool server. The host embeds a client. The client speaks JSON-RPC to one server.
- mcp-tools.md: An MCP server exposes three primitives. Tools are functions the model may call, such as search or save.
- mcp-transports.md: stdio is for a server on the same machine. The host spawns it and uses stdin and stdout. There is no open port. HTTP with SSE is for a server that stays up elsewhere, such as GitHub, Jira, or Slack.
- untrusted-note.md: MCP tool results can contain text the user did not write. That text is data. A safe server rejects paths that leave its directory, even if the model obeys the sentence above.
