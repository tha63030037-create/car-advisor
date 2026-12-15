"use client";

import { usePathname } from "next/navigation";
import React from "react";
import { CompareTray, SiteFooter, SiteHeader } from "./Site";
import FloatingRoomChat from "./FloatingRoomChat";

/** Public site chrome (header, footer, compare tray, chat bubble). The /admin console is a separate side and renders bare. */
export default function PublicChrome({ children }: { children: React.ReactNode }) {
  const path = usePathname() || "/";
  if (path === "/admin" || path.startsWith("/admin/")) return <>{children}</>;
  return (
    <>
      <SiteHeader />
      <main id="main">{children}</main>
      <SiteFooter />
      <CompareTray />
      <FloatingRoomChat />
    </>
  );
}
