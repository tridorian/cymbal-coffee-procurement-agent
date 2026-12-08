# Security Policy

## Supported Versions

Security fixes are applied to the latest commit on the `main` branch.

| Version / Branch | Supported |
| ---------------- | --------- |
| `main` (latest)  | Yes       |
| Older commits    | No        |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues, pull requests, or discussions.

Instead, report potential vulnerabilities privately using **GitHub Private Vulnerability Reporting**:

1. Navigate to the **Security** tab of `tridorian/cymbal-coffee-procurement-agent` on GitHub.
2. Click **Report a vulnerability** to open a private security advisory routed directly to the Tridorian repository maintainers.

### What to Include

To help reproduce and resolve the issue quickly, please include:

- A clear description of the vulnerability and its potential impact.
- Steps to reproduce, proof-of-concept request/payload, or affected files/endpoints (for example, FastAPI/A2A endpoints, A2UI card rendering, StreamableHTTP `/mcp` endpoints, MCP App CSP/iframe handlers, or GitHub Actions workflows).
- Any suggested mitigations or fixes, if known.

### Response Expectations

- **Acknowledgment:** Within 5 business days of receipt.
- **Triage & Updates:** Maintainers will confirm scope, severity, and remediation plans as investigation progresses.
- **Disclosure:** Please allow reasonable time to patch and verify a fix before public disclosure.

## Architecture Security Model

Both Cloud Run services enforce Google Cloud edge authentication (`--no-allow-unauthenticated`):

1. **Procurement A2A Service (`cymbal-coffee-procurement-dashboard`):** Protected by Cloud Run IAM and Identity-Aware Proxy (IAP) for browser dashboard access.
2. **Compliance MCP App Service (`cymbal-compliance-mcp`):** Follows Google Cloud's two-layer MCP Apps security posture:
   - **Layer 1 (Cloud Run IAM):** Public ingress disabled (`HTTP 403` for unauthenticated callers); `roles/run.invoker` granted exclusively to the project's Discovery Engine service agent (`service-<PROJECT_NUMBER>@gcp-sa-discoveryengine.iam.gserviceaccount.com`).
   - **Layer 2 (In-App OAuth 2.0 & Sandboxed UI):** Validates incoming Google OAuth 2.0 Bearer tokens when configured (`openid email profile` with PKCE) to attribute compliance audit entries, and serves a single-file `ui://` HTML bundle with strict sandbox CSP (zero external network fetches).

## Security Hygiene for Contributors

- Never commit API keys, service account JSON files, OAuth client secrets, `.env` files, or real customer data.
- Store deployment parameters in GitHub Actions Variables/Secrets and authenticate via keyless Workload Identity Federation (WIF).
- Run `gitleaks dir . --no-banner --redact` and `actionlint` before opening pull requests.
