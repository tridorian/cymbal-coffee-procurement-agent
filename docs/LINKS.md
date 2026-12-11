# Live Links & Environment Identifiers

Canonical reference for deployed **Cymbal Coffee Roasters** endpoints, Google Cloud resources, and Gemini Enterprise IDs (mirrored in [deployment_metadata.json](../deployment_metadata.json)).

> **Access Note:** Live Cloud Run and Gemini Enterprise URLs require Google Cloud Workforce / IAP access inside the `gemini-ent-playground` organization. External contributors and offline evaluators can run every UI, agent card, MCP server, and flow replay locally with zero cloud credentials using [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md).

---

## Gemini Enterprise (`gemini-ent-playground`)

| Resource | Identifier / Link |
| :--- | :--- |
| **GCP Project** | `gemini-ent-playground` (`536372737225`, `us-central1`) |
| **GE Engine ID** | `cymbal-coffee-ge_1795523894616` |
| **GE App Home** | [Open Cymbal Coffee App Home](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229?hl=en_US) |
| **Act 1 Procurement Agent Chat** | [Open Agent `12250896375263118891`](https://vertexaisearch.cloud.google.com/home/cid/c89d9d0a-808a-4b72-8a6f-6240d8882229/r/agent/12250896375263118891) |
| **GE Agents Console** | [Open GE Agents Console](https://console.cloud.google.com/gemini-enterprise/locations/global/engines/cymbal-coffee-ge_1795523894616/agentic/agents?project=gemini-ent-playground) |

---

## Cloud Run Services

| Service | Auth Mode | Live URL |
| :--- | :--- | :--- |
| **Showcase Portal (5-Tab Hub + Flow Visualizer)** | IAP Workforce SSO | [Open Portal (`/dashboard`)](https://cymbal-coffee-procurement-dashboard-536372737225.us-central1.run.app/dashboard) |
| **Act 1 Procurement Agent (ADK + A2A)** | IAM-only (`--no-iap`) | `https://cymbal-coffee-procurement-agent-awfzrlz27a-uc.a.run.app` |
| **Act 2 Compliance & Skills MCP App** | IAM-only (`--no-iap`) | `https://cymbal-compliance-mcp-awfzrlz27a-uc.a.run.app/mcp` |
