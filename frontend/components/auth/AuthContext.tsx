"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { api } from "@/lib/api";
import type { GenderCode, UserProfile } from "@/types/contracts";

export function getUserAvatarUrl(gender?: GenderCode | null): string {
  return gender === "female"
    ? "/avatars/vidyaverse/female-user.png"
    : "/avatars/vidyaverse/male-user.png";
}

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  refreshSession: () => Promise<void>;
  login: (
    username: string,
    password: string,
    portal: "student" | "faculty",
    gender?: GenderCode | null
  ) => Promise<UserProfile>;
  register: (payload: {
    username: string;
    display_name: string;
    password: string;
    gender: GenderCode;
    standard?: number;
  }) => Promise<UserProfile>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const res = await api.getSession();
      setUser(res.authenticated && res.user ? res.user : null);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api
      .getSession()
      .then((res) => {
        if (active) setUser(res.authenticated && res.user ? res.user : null);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(
    async (
      username: string,
      password: string,
      portal: "student" | "faculty",
      gender?: GenderCode | null
    ) => {
      const res = await api.login(username, password, portal, gender);
      if (!res.authenticated || !res.user) {
        throw new Error("Sign-in failed.");
      }
      setUser(res.user);
      return res.user;
    },
    []
  );

  const register = useCallback(
    async (payload: {
      username: string;
      display_name: string;
      password: string;
      gender: GenderCode;
      standard?: number;
    }) => {
      const res = await api.register(payload);
      if (!res.authenticated || !res.user) {
        throw new Error("Registration failed.");
      }
      setUser(res.user);
      return res.user;
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      await api.logout();
      window.location.replace("/login");
    } finally {
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, refreshSession, login, register, logout }}>
      <React.Suspense fallback={<p className="p-6">Opening VidyaVerse…</p>}><PortalGuard user={user} loading={loading}>{children}</PortalGuard></React.Suspense>
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

function PortalGuard({user, loading, children}: {user: UserProfile | null; loading: boolean; children: React.ReactNode}) {
  const path = usePathname();
  const restricted = /^\/(faculty|student|chat|subjects)(\/|$)/.test(path);
  const denied = restricted && (!user || (path.startsWith("/faculty") ? user.role === "student" : user.role !== "student"));
  useEffect(() => {
    if (!loading && denied) window.location.replace(!user ? "/login" : user.role === "student" ? "/student/dashboard" : "/faculty");
    const restore = (event: PageTransitionEvent) => { if (event.persisted) window.location.reload(); };
    window.addEventListener("pageshow", restore);
    return () => window.removeEventListener("pageshow", restore);
  }, [loading, denied, user]);
  return restricted && (loading || denied) ? <p className="p-6">Checking your session…</p> : children;
}
