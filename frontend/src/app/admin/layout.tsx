import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "KUI CAR Console — ระบบหลังบ้าน",
  robots: { index: false, follow: false },
};

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return children;
}
