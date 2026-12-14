import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { fetchAuthMe, logoutStudent, type ApiCurrentUser } from "../api/user";
import { MotionLogo } from "../components/brand/MotionLogo";

interface AuthContextValue {
  user: ApiCurrentUser | null;
  userLoading: boolean;
  refreshAuth: () => Promise<ApiCurrentUser | null>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<ApiCurrentUser | null>(null);
  const [userLoading, setUserLoading] = useState(true);

  const refreshAuth = useCallback(async (): Promise<ApiCurrentUser | null> => {
    setUserLoading(true);
    const me = await fetchAuthMe();
    setUser(me);
    setUserLoading(false);
    return me;
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setUserLoading(true);
    fetchAuthMe(controller.signal).then((me) => {
      if (controller.signal.aborted) return;
      setUser(me);
      setUserLoading(false);
    });
    return () => controller.abort();
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutStudent();
    } finally {
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider value={{ user, userLoading, refreshAuth, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

export function ProtectedStudentRoute({ children }: { children: ReactNode }) {
  const { user, userLoading, logout } = useAuth();

  if (userLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-bg-canvas)] text-sm text-[var(--color-text-secondary)]">
        Checking session...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.account_status === "pending_approval") {
    return <Navigate to="/pending-approval" replace />;
  }

  if (user.account_status === "rejected" || user.account_status === "suspended") {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[var(--color-bg-canvas)] px-4 text-center text-[var(--color-text-primary)]">
        <MotionLogo />
        <h1 className="mt-6 font-display text-xl font-bold">Account unavailable</h1>
        <p className="mt-2 max-w-md text-sm text-[var(--color-text-secondary)]">
          This account is currently {user.account_status}. Please contact your MOTION administrator for assistance.
        </p>
        <button
          type="button"
          onClick={() => void logout()}
          className="mt-6 rounded-[var(--radius-md)] border border-[var(--color-border-subtle)] px-4 py-2 text-xs font-medium hover:bg-[var(--color-bg-subtle)]"
        >
          Sign out
        </button>
      </div>
    );
  }

  return <>{children}</>;
}

export function ProtectedAdminRoute({
  children,
  allowedRoles = ["admin", "moderator"],
}: {
  children: ReactNode;
  allowedRoles?: string[];
}) {
  const { user, userLoading } = useAuth();

  if (userLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--color-bg-canvas)] text-sm text-[var(--color-text-secondary)]">
        Checking administrative session...
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.account_status === "pending_approval") {
    return <Navigate to="/pending-approval" replace />;
  }

  if (user.account_status !== "approved" || !allowedRoles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
}
