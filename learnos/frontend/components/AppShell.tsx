"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Bookmark,
  BookOpen,
  ClipboardCheck,
  Compass,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Shield,
  Sparkles,
  Sun,
  Target,
  X,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { useTheme } from "./ThemeProvider";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/subjects", label: "Subjects", icon: Compass },
  { href: "/practice", label: "Practice", icon: Target },
  { href: "/assessments", label: "Assessments", icon: ClipboardCheck },
  { href: "/progress", label: "Progress", icon: BarChart3 },
  { href: "/bookmarks", label: "Bookmarks", icon: Bookmark },
  { href: "/profile", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, loading, logout, setLearningMode } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  if (loading) {
    const isCourseWorkspace =
    (pathname.startsWith("/subjects/") && pathname.includes("/topics/")) ||
    pathname.startsWith("/learn/");

  return (
      <div className="min-h-screen flex items-center justify-center bg-white dark:bg-zinc-950">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
      </div>
    );
  }

  if (!user) {
    return <>{children}</>;
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between py-4 px-3">
      <div className="space-y-6">
        <div className="flex items-center justify-between px-2">
          {!collapsed && (
            <Link href="/dashboard" className="flex items-center gap-2 font-semibold text-base tracking-tight">
              <BookOpen className="w-5 h-5 text-indigo-500" />
              <span>LearnOS</span>
            </Link>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="hidden lg:inline-flex p-1.5 rounded-md text-slate-500 hover:bg-slate-100 dark:hover:bg-zinc-800"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
          </button>
        </div>

        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            const isCourseWorkspace =
    (pathname.startsWith("/subjects/") && pathname.includes("/topics/")) ||
    pathname.startsWith("/learn/");

  return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors ${
                  active
                    ? "bg-indigo-50 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400"
                    : "text-slate-600 hover:bg-slate-100 dark:text-zinc-400 dark:hover:bg-zinc-800/70"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!collapsed && <span>{item.label}</span>}
              </Link>
            );
          })}

          {user.role === "admin" && (
            <div className="pt-4 mt-4 border-t border-slate-200 dark:border-zinc-800">
              <Link
                href="/admin"
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors ${
                  pathname.startsWith("/admin")
                    ? "bg-amber-50 text-amber-700 dark:bg-amber-500/10 dark:text-amber-400"
                    : "text-slate-600 hover:bg-slate-100 dark:text-zinc-400 dark:hover:bg-zinc-800/70"
                }`}
              >
                <Shield className="w-4 h-4 shrink-0" />
                {!collapsed && <span>Admin CMS</span>}
              </Link>
            </div>
          )}
        </nav>
      </div>

      <div className="space-y-2 border-t border-slate-200 dark:border-zinc-800 pt-3">
        {!collapsed && (
          <div className="px-2 py-1">
            <p className="text-xs font-medium truncate">{user.name}</p>
            <p className="text-[11px] text-slate-500 dark:text-zinc-400 truncate">{user.email}</p>
          </div>
        )}
        <button
          type="button"
          onClick={logout}
          className="w-full flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm text-slate-600 hover:bg-slate-100 dark:text-zinc-400 dark:hover:bg-zinc-800/70"
        >
          <LogOut className="w-4 h-4 shrink-0" />
          {!collapsed && <span>Log out</span>}
        </button>
      </div>
    </div>
  );

  const isCourseWorkspace =
    (pathname.startsWith("/subjects/") && pathname.includes("/topics/")) ||
    pathname.startsWith("/learn/");

  return (
    <div className="min-h-screen flex bg-white dark:bg-zinc-950 text-slate-900 dark:text-zinc-100">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 border-r border-slate-200 dark:border-zinc-800 bg-slate-50/70 dark:bg-zinc-900/40 transition-all duration-200 ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative w-64 bg-white dark:bg-zinc-900 border-r border-slate-200 dark:border-zinc-800 z-10">
            <button
              type="button"
              onClick={() => setMobileOpen(false)}
              className="absolute top-3 right-3 p-1.5 rounded-md text-slate-500"
              aria-label="Close menu"
            >
              <X className="w-4 h-4" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 border-b border-slate-200 dark:border-zinc-800 px-4 sm:px-6 flex items-center justify-between bg-white/80 dark:bg-zinc-950/80 backdrop-blur sticky top-0 z-30">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-md text-slate-500 hover:bg-slate-100 dark:hover:bg-zinc-800"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="inline-flex items-center rounded-lg border border-slate-200 dark:border-zinc-800 p-0.5 bg-slate-100 dark:bg-zinc-900 text-xs">
              <button
                type="button"
                onClick={() => setLearningMode("scratch")}
                className={`px-2.5 py-1 rounded-md font-medium transition-colors ${
                  user.preferred_learning_mode === "scratch"
                    ? "bg-white dark:bg-zinc-800 text-indigo-600 dark:text-indigo-400 shadow-sm"
                    : "text-slate-600 dark:text-zinc-400"
                }`}
              >
                Learn from Scratch
              </button>
              <button
                type="button"
                onClick={() => setLearningMode("revision")}
                className={`px-2.5 py-1 rounded-md font-medium transition-colors inline-flex items-center gap-1 ${
                  user.preferred_learning_mode === "revision"
                    ? "bg-white dark:bg-zinc-800 text-emerald-600 dark:text-emerald-400 shadow-sm"
                    : "text-slate-600 dark:text-zinc-400"
                }`}
              >
                <Sparkles className="w-3 h-3" />
                Revision Mode
              </button>
            </div>
          </div>

          <button
            type="button"
            onClick={toggleTheme}
            className="p-2 rounded-lg border border-slate-200 dark:border-zinc-800 text-slate-600 dark:text-zinc-400 hover:bg-slate-100 dark:hover:bg-zinc-800"
            aria-label="Toggle theme"
          >
            {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </header>

        <main
          className={
            isCourseWorkspace
              ? "flex-1 w-full min-w-0"
              : "flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto"
          }
        >
          {children}
        </main>
      </div>
    </div>
  );
}

