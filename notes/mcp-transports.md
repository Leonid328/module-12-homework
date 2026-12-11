# MCP transports

stdio is for a server on the same machine. The host spawns it and uses stdin and stdout. There is no open port.
HTTP with SSE is for a server that stays up elsewhere, such as GitHub, Jira, or Slack.
Use stdio when the data is local. Use HTTP+SSE when the server is shared or remote.
