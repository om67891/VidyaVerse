"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  ClipboardList,
  GraduationCap,
  Home,
  LayoutDashboard,
  Megaphone,
  PanelLeftClose,
  PanelLeftOpen,
  Sparkles,
  UploadCloud,
  X,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthContext";
import {Frame} from "@/components/std4/Learning";
import { api } from "@/lib/api";

interface SidebarContextValue {
  mobileOpen: boolean;
  setMobileOpen: React.Dispatch<React.SetStateAction<boolean>>;
  toggleMobile: () => void;
}

const SidebarContext = createContext<SidebarContextValue>({
  mobileOpen: false,
  setMobileOpen: () => {},
  toggleMobile: () => {},
});

export function useGlobalSidebar() {
  return useContext(SidebarContext);
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [pendingCount, setPendingCount] = useState<number>(0);

  const isAuthPage = pathname === "/login";
  const isChatRoute = pathname.startsWith("/chat");
  const showSidebar = Boolean(!loading && user && !isAuthPage);

  // Auto-collapse to sleek icon rail on /chat/* so chat workspace stays spacious
  const effectiveCollapsed = collapsed || isChatRoute;

  useEffect(() => {
    if (!user || user.role !== "student") return;
    let active = true;
    api
      .request<{ assigned_assessments?: Array<{ attempt_status?: string | null }> }>("/api/student/dashboard")
      .then((res) => {
        if (!active) return;
        const cnt = (res.assigned_assessments || []).filter(
          (a) => !a.attempt_status || a.attempt_status === "in_progress"
        ).length;
        setPendingCount(cnt);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [user, pathname]);

  const studentItems = [
    { href: "/student/dashboard", label: "Dashboard", Icon: Home, match: (p: string) => p === "/student/dashboard" },
    { href: "/subjects", label: "Subjects", Icon: BookOpen, match: (p: string) => p.startsWith("/subjects") },
    {
      href: "/student/tests",
      label: "Tests & Work",
      Icon: ClipboardList,
      badge: pendingCount > 0 ? pendingCount : undefined,
      match: (p: string) => p.startsWith("/student/tests") || p.startsWith("/student/assessments"),
    },
    {
      href: "/student/dashboard#feedback",
      label: "Teacher Notes",
      Icon: Sparkles,
      match: () => false,
    },
    {
      href: "/student/dashboard#announcements",
      label: "Announcements",
      Icon: Megaphone,
      match: () => false,
    },
  ];

  const facultyItems = [
    { href: "/faculty", label: "Workspace", Icon: LayoutDashboard, match: (p: string) => p === "/faculty" },
    { href: "/faculty/assessments", label: "Assessments", Icon: ClipboardList, match: (p: string) => p.startsWith("/faculty/assessments") },
    { href: "/faculty/upload", label: "Upload Material", Icon: UploadCloud, match: (p: string) => p.startsWith("/faculty/upload") },
  ];

  const items = user?.role === "student" ? studentItems : facultyItems;
  const homeHref = user?.role === "student" ? "/student/dashboard" : "/faculty";

  const renderLinks = (isRail: boolean, closeDrawer?: () => void) => (
    <nav aria-label="Global sidebar navigation" className="flex-1 p-3 space-y-1.5 overflow-y-auto">
      {items.map(({ href, label, Icon, badge, match }: { href: string; label: string; Icon: React.ComponentType<{ size?: number }>; badge?: number; match: (p: string) => boolean }) => {
        const active = match(pathname);
        return (
          <Link
            key={href}
            href={href}
            title={isRail ? label : undefined}
            onClick={closeDrawer}
            className={`flex items-center ${
              isRail ? "justify-center px-2" : "justify-between px-3"
            } py-2.5 rounded-xl text-sm font-semibold transition-colors ${
              active
                ? "bg-[#FEF3C7] text-[#92400E] border border-[#FCD34D]/60"
                : "text-[#5C4A33] hover:bg-[#EFE6D5] hover:text-[#2A2118] border border-transparent"
            }`}
          >
            <span className={`flex items-center ${isRail ? "justify-center" : "gap-2.5"} min-w-0 relative`}>
              <Icon size={18} />
              {!isRail && <span className="truncate">{label}</span>}
              {isRail && badge !== undefined && (
                <span className="absolute -top-1.5 -right-2 min-w-[16px] h-[16px] px-1 rounded-full bg-[#B45309] text-white text-[9px] font-bold flex items-center justify-center">
                  {badge}
                </span>
              )}
            </span>
            {!isRail && badge !== undefined && (
              <span className="px-2 py-0.5 rounded-full bg-[#B45309] text-white text-[10px] font-bold shrink-0">
                {badge}
              </span>
            )}
          </Link>
        );
      })}
    </nav>
  );

  if(!isAuthPage && (pathname.startsWith("/subjects") || pathname==="/student/dashboard" || pathname==="/student/notes" || pathname==="/student/news" || pathname==="/student/tests"))return <Frame>{children}</Frame>;
  return (
    <SidebarContext.Provider
      value={{
        mobileOpen,
        setMobileOpen,
        toggleMobile: () => setMobileOpen((v) => !v),
      }}
    >
      <div className="school-dark min-h-screen flex w-full bg-[#FAF7F0]">
        {showSidebar && (
          <>
            {/* Desktop Global Sidebar */}
            <aside
              data-testid="global-sidebar"
              className={`hidden lg:flex flex-col shrink-0 bg-[#F6F0E4] border-r border-[#E7DEC8] sticky top-0 h-screen z-40 transition-[width] duration-200 ${
                effectiveCollapsed ? "w-16" : "w-60"
              }`}
            >
              <div
                className={`h-16 border-b border-[#E7DEC8] flex items-center ${
                  effectiveCollapsed ? "justify-center px-2" : "justify-between px-4"
                }`}
              >
                {!effectiveCollapsed && (
                  <Link href={homeHref} className="flex items-center gap-2.5 min-w-0">
                    <div className="w-8 h-8 rounded-xl bg-[#B45309] text-white flex items-center justify-center shrink-0">
                      <GraduationCap size={18} />
                    </div>
                    <span className="font-extrabold text-base text-[#2A2118] truncate">VidyaVerse</span>
                  </Link>
                )}
                <button
                  type="button"
                  aria-label={effectiveCollapsed ? "Expand sidebar" : "Collapse sidebar"}
                  onClick={() => setCollapsed((v) => !v)}
                  className="p-1.5 rounded-lg text-[#6E5F4E] hover:text-[#2A2118] hover:bg-[#EFE6D5] transition-colors cursor-pointer"
                >
                  {effectiveCollapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
                </button>
              </div>
              {renderLinks(effectiveCollapsed)}
            </aside>

            {/* Mobile Drawer */}
            {mobileOpen && (
              <div className="fixed inset-0 z-[70] lg:hidden flex">
                <div className="w-64 max-w-[82vw] bg-[#F6F0E4] border-r border-[#E7DEC8] h-full flex flex-col shadow-2xl">
                  <div className="h-16 px-4 border-b border-[#E7DEC8] flex items-center justify-between">
                    <Link
                      href={homeHref}
                      onClick={() => setMobileOpen(false)}
                      className="flex items-center gap-2.5"
                    >
                      <div className="w-8 h-8 rounded-xl bg-[#B45309] text-white flex items-center justify-center">
                        <GraduationCap size={18} />
                      </div>
                      <span className="font-extrabold text-base text-[#2A2118]">VidyaVerse</span>
                    </Link>
                    <button
                      type="button"
                      aria-label="Close navigation menu"
                      onClick={() => setMobileOpen(false)}
                      className="p-1.5 rounded-lg text-[#5C4A33] hover:bg-[#EFE6D5] cursor-pointer"
                    >
                      <X size={18} />
                    </button>
                  </div>
                  {renderLinks(false, () => setMobileOpen(false))}
                </div>
                <button
                  type="button"
                  aria-label="Close menu backdrop"
                  onClick={() => setMobileOpen(false)}
                  className="flex-1 bg-[#2A2118]/40 cursor-pointer"
                />
              </div>
            )}
          </>
        )}

        <div className="flex-1 min-w-0 flex flex-col">{children}</div>
      </div>
    </SidebarContext.Provider>
  );
}
