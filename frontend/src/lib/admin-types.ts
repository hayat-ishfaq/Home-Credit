export type AdminUserRole = "admin" | "risk_manager" | "analyst";

export type AdminUser = {
  id: string;
  email: string;
  role: AdminUserRole;
  is_active: boolean;
  must_change_password: boolean;
  created_at: string;
};

export type AdminPage<T> = {
  items: T[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
};

export type AdminApiKey = {
  id: string;
  user_id: string;
  name: string;
  scopes: string[];
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
};

export type AdminAuditLog = {
  id: string;
  user_id: string | null;
  action: string;
  target: string;
  ip_address: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
};
