export type ApiErrorBody = {
  detail?: unknown;
  message?: unknown;
  [key: string]: unknown;
};

const statusMessages: Record<number, string> = {
  401: "Your session has expired. Sign in again to continue.",
  403: "You do not have access to this page.",
  422: "Some submitted fields are invalid. Review the form and try again.",
  429: "Too many requests. Please wait a moment.",
};

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly body: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ApiRequestOptions = RequestInit & {
  accessToken?: string;
};

function getErrorMessage(status: number): string {
  if (statusMessages[status]) {
    return statusMessages[status];
  }
  if (status >= 500) {
    return "The service is temporarily unavailable. Please try again.";
  }
  return `The request could not be completed (HTTP ${status}).`;
}

export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const { accessToken, headers: requestHeaders, ...requestOptions } = options;
  if (process.env.NEXT_PUBLIC_STATIC_DEMO === "true") {
    throw new ApiError("Backend offline on this static demo.", 503, null);
  }
  const defaultBaseUrl =
    typeof window === "undefined"
      ? "http://localhost:8000"
      : `${window.location.protocol}//${window.location.hostname}:8000`;
  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? defaultBaseUrl;
  const origin = typeof window === "undefined" ? defaultBaseUrl : window.location.origin;
  const absoluteBase = new URL(baseUrl, origin);
  const url = new URL(path.replace(/^\//, ""), `${absoluteBase.href.replace(/\/+$/, "")}/`);
  const headers = new Headers(requestHeaders);

  headers.set("Accept", "application/json");
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }
  if (
    requestOptions.body &&
    !(requestOptions.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(url, {
    ...requestOptions,
    headers,
    credentials: requestOptions.credentials ?? "include",
    cache: "no-store",
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const responseText = await response.text();
  let body: unknown;
  if (responseText) {
    try {
      body = JSON.parse(responseText) as unknown;
    } catch {
      body = responseText;
    }
  }

  if (!response.ok) {
    throw new ApiError(getErrorMessage(response.status), response.status, body);
  }

  if (!responseText) {
    throw new ApiError(
      "The service returned an empty response.",
      response.status,
      body,
    );
  }

  if (typeof body === "string") {
    throw new ApiError(
      "The service returned an unexpected response.",
      response.status,
      body,
    );
  }

  return body as T;
}
