// SPDX-License-Identifier: Apache-2.0
/**
 * Express + StreamableHTTP entrypoint for the Cymbal Coffee Roasters
 * Compliance & Packaging Workbench MCP App Server.
 *
 * Security model:
 * - Layer 1: Cloud Run IAM (--no-allow-unauthenticated + roles/run.invoker for Discovery Engine SA)
 * - Layer 2: Optional Google OAuth 2.0 Bearer verification via tokeninfo with 5-minute TTL cache.
 *   When DEMO_ALLOW_NO_OAUTH !== "false", Layer-1-only requests run in clean demo mode while
 *   still populating actor_email whenever a valid Google Bearer token is supplied.
 */

import { SURFACES, RESOURCE_URIS, buildSurface, type SurfaceName } from "../a2ui/surfaces.js";
import { CYMBAL_CATALOG_ID } from "../a2ui/catalog.js";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createMcpExpressApp } from "@modelcontextprotocol/express";
import { NodeStreamableHTTPServerTransport } from "@modelcontextprotocol/node";
import cors from "cors";
import type { Express, NextFunction, Request, Response } from "express";
import { TOOL_NAMES, type ToolName } from "../data/types.js";
import {
  createComplianceMcpServer,
  dispatchComplianceTool,
  loadWorkbenchHtml,
} from "./mcpServer.js";
import {
  complianceStore,
  type ActorContext,
  type ComplianceStore,
} from "./store.js";

interface CachedTokenIdentity {
  email: string;
  expiresAt: number;
}

const TOKEN_CACHE_TTL_MS = 5 * 60 * 1000;
const tokenIdentityCache = new Map<string, CachedTokenIdentity>();

declare global {
  // eslint-disable-next-line @typescript-eslint/no-namespace
  namespace Express {
    interface Request {
      complianceActor?: ActorContext;
    }
  }
}

async function verifyGoogleBearerToken(token: string): Promise<string | null> {
  const cached = tokenIdentityCache.get(token);
  if (cached && cached.expiresAt > Date.now()) {
    return cached.email;
  }

  const isJwt = token.split(".").length === 3;
  const endpoints = isJwt
    ? [
        `https://oauth2.googleapis.com/tokeninfo?id_token=${encodeURIComponent(token)}`,
        `https://oauth2.googleapis.com/tokeninfo?access_token=${encodeURIComponent(token)}`,
      ]
    : [
        `https://oauth2.googleapis.com/tokeninfo?access_token=${encodeURIComponent(token)}`,
      ];

  for (const url of endpoints) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 3000);
    try {
      const resp = await fetch(url, { signal: controller.signal });
      clearTimeout(timer);
      if (!resp.ok) continue;
      const body = (await resp.json()) as { email?: string; sub?: string };
      if (body.email && typeof body.email === "string") {
        tokenIdentityCache.set(token, {
          email: body.email,
          expiresAt: Date.now() + TOKEN_CACHE_TTL_MS,
        });
        return body.email;
      }
    } catch {
      clearTimeout(timer);
    }
  }

  return null;
}

function createAuthMiddleware() {
  return async (
    req: Request,
    res: Response,
    next: NextFunction,
  ): Promise<void> => {
    const allowNoOAuth = process.env.DEMO_ALLOW_NO_OAUTH !== "false";
    const authHeader = req.header("authorization") ?? "";
    const bearerMatch = /^Bearer\s+(.+)$/i.exec(authHeader.trim());

    if (!bearerMatch) {
      if (!allowNoOAuth) {
        res.status(401).json({
          jsonrpc: "2.0",
          error: {
            code: -32001,
            message:
              "Missing OAuth 2.0 Bearer token (DEMO_ALLOW_NO_OAUTH=false).",
          },
          id: null,
        });
        return;
      }
      req.complianceActor = { actorEmail: null, authMode: "iam_demo" };
      next();
      return;
    }

    const token = bearerMatch[1].trim();
    const verifiedEmail = await verifyGoogleBearerToken(token);

    if (verifiedEmail) {
      req.complianceActor = {
        actorEmail: verifiedEmail,
        authMode: "oauth_verified",
      };
      next();
      return;
    }

    if (!allowNoOAuth) {
      res.status(401).json({
        jsonrpc: "2.0",
        error: {
          code: -32001,
          message: "Invalid or expired Google OAuth 2.0 Bearer token.",
        },
        id: null,
      });
      return;
    }

    // Layer-1 Cloud Run IAM token or local dev token: proceed in IAM demo mode.
    req.complianceActor = { actorEmail: null, authMode: "iam_demo" };
    next();
  };
}

export interface CreateExpressAppOptions {
  store?: ComplianceStore;
  enableLocalPreview?: boolean;
}

export function createComplianceExpressApp(
  options: CreateExpressAppOptions = {},
): Express {
  const store = options.store ?? complianceStore;
  const enableLocalPreview =
    options.enableLocalPreview ?? process.env.ENABLE_LOCAL_PREVIEW === "true";

  const app = createMcpExpressApp({ host: "0.0.0.0" });
  app.use(cors());

  app.get("/health", (_req: Request, res: Response) => {
    const state = store.getState();
    res.status(200).json({
      status: "healthy",
      service: "cymbal-compliance-mcp",
      sopCount: state.kpis.active_sops,
      clauseCount: state.kpis.total_clauses,
      openFlags: state.kpis.open_flags,
      authMode:
        process.env.DEMO_ALLOW_NO_OAUTH === "false"
          ? "oauth_required"
          : "iam_demo_with_optional_oauth",
    });
  });

  if (enableLocalPreview) {
    app.get("/preview", async (_req: Request, res: Response) => {
      const html = await loadWorkbenchHtml();
      res.status(200).type("text/html; charset=utf-8").send(html);
    });

    app.get("/api/preview-state", (_req: Request, res: Response) => {
      res.status(200).json(store.getState());
    });

    app.post("/api/preview-tool", async (req: Request, res: Response) => {
      try {
        const body = (req.body ?? {}) as {
          name?: string;
          arguments?: Record<string, unknown>;
        };
        if (body.name === "render_a2ui_surface") {
          const a = (body.arguments ?? {}) as { surface?: string; storeId?: string; documentId?: string };
          if (!a.surface || !(SURFACES as readonly string[]).includes(a.surface)) {
            res.status(400).json({ error: `Unknown A2UI surface '${String(a.surface)}'` });
            return;
          }
          const surface = a.surface as SurfaceName;
          res.status(200).json({
            tool_name: "render_a2ui_surface",
            summary: `A2UI v1.0 surface ${surface}`,
            state: store.getState(),
            a2ui: { specVersion: "1.0", resourceUri: RESOURCE_URIS[surface], catalogId: CYMBAL_CATALOG_ID, messages: buildSurface(surface, a) },
          });
          return;
        }
        const validToolNames = new Set<string>(Object.values(TOOL_NAMES));
        if (!body.name || !validToolNames.has(body.name)) {
          res.status(400).json({ error: `Unknown tool '${String(body.name)}'` });
          return;
        }
        const payload = await dispatchComplianceTool(
          body.name as ToolName,
          body.arguments ?? {},
          store,
          { actorEmail: null, authMode: "iam_demo" },
        );
        res.status(200).json(payload);
      } catch (err) {
        res.status(400).json({
          error: err instanceof Error ? err.message : "Tool execution error",
        });
      }
    });
  }

  app.all("/mcp", createAuthMiddleware(), async (req: Request, res: Response) => {
    const server = createComplianceMcpServer({
      store,
      actorContext: req.complianceActor,
    });
    const transport = new NodeStreamableHTTPServerTransport({
      sessionIdGenerator: undefined,
    });

    res.on("close", () => {
      transport.close().catch(() => {});
      server.close().catch(() => {});
    });

    try {
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
    } catch (error) {
      console.error("MCP request error:", error);
      if (!res.headersSent) {
        res.status(500).json({
          jsonrpc: "2.0",
          error: { code: -32603, message: "Internal server error" },
          id: null,
        });
      }
    }
  });

  return app;
}

export async function startServer(): Promise<void> {
  const port = Number.parseInt(process.env.PORT ?? "8080", 10);
  const app = createComplianceExpressApp();

  const httpServer = app.listen(port, "0.0.0.0", () => {
    console.log(
      `Cymbal Compliance MCP App listening on http://0.0.0.0:${port}/mcp`,
    );
    if (process.env.ENABLE_LOCAL_PREVIEW === "true") {
      console.log(
        `Local UI preview enabled at http://localhost:${port}/preview`,
      );
    }
  });

  const shutdown = () => {
    console.log("Shutting down Cymbal Compliance MCP App...");
    httpServer.close(() => process.exit(0));
  };

  process.on("SIGINT", shutdown);
  process.on("SIGTERM", shutdown);
}

const THIS_FILE = path.resolve(fileURLToPath(import.meta.url));
const ENTRY_FILE = process.argv[1] ? path.resolve(process.argv[1]) : "";
if (THIS_FILE === ENTRY_FILE) {
  startServer().catch((err) => {
    console.error("Failed to start server:", err);
    process.exit(1);
  });
}
