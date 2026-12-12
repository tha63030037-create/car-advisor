import type { Metadata } from "next";
import "./kui-car-design-tokens.css";
import "./ui.css";
import "./home.css";
import { CompareTray, SiteFooter, SiteHeader } from "./components/Site";
import FloatingRoomChat from "./components/FloatingRoomChat";

export const metadata: Metadata = {
  title: "KUI CAR (คุยคาร์) — Your Vibe. Your Ride. | AI Car Advisor",
  description: "KUI CAR (คุยคาร์) แพลตฟอร์ม AI Car Advisor — เราไม่ได้แค่รู้เรื่องรถ แต่เราเข้าใจคุณ ให้ VROOMI (น้องรูม) ช่วยจับคู่รถที่ใช่กับไลฟ์สไตล์และงบของคุณ พร้อมเหตุผลและที่มาของคะแนน",
  viewport: { width: "device-width", initialScale: 1 },
  themeColor: "#0B1B3B",
  icons: {
    icon: [
      { url: "/brand/kui-car-symbol.svg", type: "image/svg+xml" },
      { url: "/brand/kui-car-app-icon.png", type: "image/png" },
    ],
    apple: "/brand/kui-car-app-icon.png",
    shortcut: "/brand/kui-car-symbol.svg",
  },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="th">
      <body className="site-body">
        <SiteHeader />
        <main id="main">{children}</main>
        <SiteFooter />
        <CompareTray />
        <FloatingRoomChat />
      </body>
    </html>
  );
}
