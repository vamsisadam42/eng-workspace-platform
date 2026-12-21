export type UserRole = "employee" | "app_owner" | "platform_admin";

export interface PlatformUser {
  user_id: string;
  username: string;
  display_name: string;
  platform_role: UserRole;
}

export interface CatalogApp {
  app_slug: string;
  display_name: string;
  route_prefix: string;
  owner_team: string;
  version: string;
  allowed_roles: UserRole[];
  status: string;
  category?: string;
  description?: string;
}

export interface PrivateTask {
  task_id: string;
  owner_user_id: string;
  title: string;
  status: "todo" | "in_progress" | "done" | "blocked";
  progress_pct: number;
  due_date: string | null;
  private_notes: string;
  updated_at: string;
}

export interface PrivateDraft {
  draft_id: string;
  owner_user_id: string;
  kind: "estimate" | "schedule" | "compliance_note" | "general";
  title: string;
  body_json: Record<string, unknown>;
  revision: number;
  updated_at: string;
}

export interface ReviewDecision {
  decision_id: string;
  snapshot_id: string;
  reviewer_user_id: string;
  reviewer_name?: string;
  disposition: "accepted" | "changes_requested" | "rejected" | "comment";
  comment: string;
  decided_at: string;
}

export interface ReviewSnapshot {
  snapshot_id: string;
  source_draft_id: string;
  owner_user_id: string;
  owner_name?: string;
  designated_reviewer_id: string;
  reviewer_name?: string;
  title: string;
  frozen_body_json: Record<string, unknown>;
  content_sha256: string;
  submitted_at: string;
  revoked_at: string | null;
  decisions: ReviewDecision[];
}

export interface AuditEvent {
  event_id: string;
  occurred_at: string;
  actor_user_id: string | null;
  action: string;
  target_type: string;
  target_id: string | null;
  outcome: "allow" | "deny" | "error";
  safe_metadata: Record<string, unknown>;
}

let cachedCsrfToken = "";

export function setCsrfToken(token: string) {
  cachedCsrfToken = token;
}

export function getCsrfToken(): string {
  return cachedCsrfToken;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && cachedCsrfToken) {
    headers.set("X-CSRF-Token", cachedCsrfToken);
  }
  const resp = await fetch(path, {
    ...options,
    method,
    headers,
    credentials: "same-origin",
    cache: "no-store",
  });
  const text = await resp.text();
  let data: unknown = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!resp.ok) {
    const errObj = data as { detail?: string; error?: string };
    const err = new Error(errObj.detail || errObj.error || `Request failed (${resp.status})`);
    (err as Error & { status?: number }).status = resp.status;
    throw err;
  }
  return data as T;
}
