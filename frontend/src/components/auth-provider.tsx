"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
  useSyncExternalStore,
} from "react";
import { ApiError, apiRequest } from "@/lib/api-client";

export type AuthenticatedUser = {
  id: string;
  email: string;
  role: string;
  must_change_password: boolean;
};

type TokenResponse = {
  access_token: string;
  token_type: "Bearer";
  expires_in: number;
  must_change_password: boolean;
};

type AuthContextValue = {
  accessToken: string | null;
  user: AuthenticatedUser | null;
  isLoading: boolean;
  sessionError: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  changePassword: (
    currentPassword: string,
    newPassword: string,
  ) => Promise<void>;
  refreshSession: () => Promise<string>;
};

const AuthContext = createContext<AuthContextValue | null>(null);
let refreshRequest: Promise<TokenResponse> | null = null;

function subscribeToHydration(): () => void {
  return () => {};
}

export function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribeToHydration,
    () => true,
    () => false,
  );
}

function refreshWithCookie(): Promise<TokenResponse> {
  if (!refreshRequest) {
    refreshRequest = apiRequest<TokenResponse>("/auth/refresh", {
      method: "POST",
    }).finally(() => {
      refreshRequest = null;
    });
  }
  return refreshRequest;
}

function getUser(token: string): Promise<AuthenticatedUser> {
  return apiRequest<AuthenticatedUser>("/auth/me", { accessToken: token });
}

async function restoreSession(): Promise<{
  accessToken: string;
  user: AuthenticatedUser;
}> {
  const token = await refreshWithCookie();
  return {
    accessToken: token.access_token,
    user: await getUser(token.access_token),
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionError, setSessionError] = useState<string | null>(null);

  const clearSession = useCallback(() => {
    setAccessToken(null);
    setUser(null);
  }, []);

  const refreshSession = useCallback(async () => {
    try {
      const token = await refreshWithCookie();
      const currentUser = await getUser(token.access_token);
      setAccessToken(token.access_token);
      setUser(currentUser);
      setSessionError(null);
      return token.access_token;
    } catch (error) {
      clearSession();
      throw error;
    }
  }, [clearSession]);

  useEffect(() => {
    let active = true;

    void restoreSession()
      .then((session) => {
        if (active) {
          setAccessToken(session.accessToken);
          setUser(session.user);
          setSessionError(null);
        }
      })
      .catch((error: unknown) => {
        if (active && !(error instanceof ApiError && error.status === 401)) {
          setSessionError(
            error instanceof ApiError
              ? error.message
              : "The API could not be reached while restoring your session.",
          );
        }
      })
      .finally(() => {
        if (active) {
          setIsLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [refreshSession]);

  const signIn = useCallback(async (email: string, password: string) => {
    const token = await apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    const currentUser = await getUser(token.access_token);
    setAccessToken(token.access_token);
    setUser(currentUser);
    setSessionError(null);
  }, []);

  const signUp = useCallback(async (email: string, password: string) => {
    const token = await apiRequest<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    const currentUser = await getUser(token.access_token);
    setAccessToken(token.access_token);
    setUser(currentUser);
    setSessionError(null);
  }, []);

  const signOut = useCallback(async () => {
    try {
      await apiRequest<void>("/auth/logout", { method: "POST" });
    } finally {
      clearSession();
      setSessionError(null);
    }
  }, [clearSession]);

  const changePassword = useCallback(
    async (currentPassword: string, newPassword: string) => {
      if (!accessToken) {
        throw new Error("Sign in before changing your password.");
      }
      await apiRequest<void>("/auth/change-password", {
        method: "POST",
        accessToken,
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      clearSession();
      setSessionError(null);
    },
    [accessToken, clearSession],
  );

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        user,
        isLoading,
        sessionError,
        signIn,
        signUp,
        signOut,
        changePassword,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const auth = useContext(AuthContext);
  if (!auth) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return auth;
}
