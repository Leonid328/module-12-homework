# Threads

A LangGraph agent can store its messages in a checkpointer under a thread id.
If the process stops, starting again with the same thread id loads that checkpoint.
The MCP server this agent calls does not store the conversation. The runtime does.
