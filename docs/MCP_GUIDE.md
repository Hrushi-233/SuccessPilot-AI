# Local MCP integration

Start in the repository root after migration and seeding. Run `.venv/Scripts/python -m mcp_server.client_demo` for actual stdio initialization, discovery and risk calculation. In AI Copilot select **Use local MCP tools** and ask for the high-risk portfolio. Supported calls launch the client and record MCP stdio as the transport.

For MCP Inspector use this command from the repository root:

```powershell
npx.cmd @modelcontextprotocol/inspector .\.venv\Scripts\python.exe -m mcp_server.server
```

Choose stdio, connect, list tools and invoke calculate_customer_risk with customer_id 1. Use a positive integer. The local client configuration below uses an absolute Python executable and import path. Replace both paths with your checkout.

```json
{"mcpServers":{"successpilot":{"command":"C:/workspace/SuccessPilot-AI/.venv/Scripts/python.exe","args":["-m","mcp_server.server"],"env":{"PYTHONPATH":"C:/workspace/SuccessPilot-AI"}}}}
```

MCP standardizes discovery and invocation across processes. Claude's native tool interface determines which schema to call. LangGraph determines when selection, execution, review and completion can occur. The local server filters account records to synthetic data and omits contact email. Playbook search sees the workspace index, including manager uploads. Give stdio access only to trusted local processes and use a dedicated demo database and index for demonstrations.
