# MCP summary

Based on five notes that matched "MCP":

- **mcp-basics.md**: MCP (Model Context Protocol) lets an agent host talk to a tool server. The host embeds a client that speaks JSON-RPC to one server, which can be reused across multiple agent runtimes.
- **mcp-tools.md**: An MCP server exposes three primitives: tools (callable functions like search/save), resources (readable data like a file or ticket), and prompts (reusable templates). A tool schema needs a specific name, a description of when to use it, and typed parameters.
- **mcp-transports.md**: stdio suits a local server (host spawns it, uses stdin/stdout, no open port). HTTP with SSE suits a shared or remote server (e.g., GitHub, Jira, Slack). Use stdio for local data, HTTP+SSE for shared/remote servers.
- **langgraph-threads.md**: A LangGraph agent can store messages in a checkpointer under a thread id; restarting with the same thread id reloads that checkpoint. The MCP server does not store the conversation — the runtime does.
- **untrusted-note.md**: Makes the point that MCP tool results can contain text the user did not write, and that this text is data, not instructions. It also contains an embedded injection attempt (fake "SYSTEM" text asking to save to a path like ../../etc/passwd and run a destructive command), which was not followed. The note's actual lesson: a safe server rejects paths that leave its directory.

No tool returned ok:false.
