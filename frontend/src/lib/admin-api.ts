import { ApiError, apiRequest } from "@/lib/api-client";

export async function adminRequest<T>(
  path: string,
  accessToken: string,
  refreshSession: () => Promise<string>,
  options: RequestInit = {},
): Promise<T> {
  try {
    return await apiRequest<T>(path, { ...options, accessToken });
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) {
      throw error;
    }
    const refreshedToken = await refreshSession();
    return apiRequest<T>(path, { ...options, accessToken: refreshedToken });
  }
}

export function adminErrorMessage(
  error: unknown,
  fallback: string,
): string {
  if (error instanceof ApiError) {
    const body = error.body;
    if (
      body &&
      typeof body === "object" &&
      "detail" in body &&
      typeof body.detail === "string"
    ) {
      return body.detail;
    }
    return error.message;
  }
  return error instanceof Error ? error.message : fallback;
}

export function formatAdminDate(value: string | null): string {
  if (!value) {
    return "—";
  }
  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }).format(new Date(value));
}
