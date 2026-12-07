import type { Metadata } from "next";
import "./ui.css";
import "./home.css";
import { CompareTray, SiteFooter, SiteHeader } from "./components/Site";

export const metadata: Metadata = {
  title: "KUI CAR (คุยคาร์) — Your Vibe. Your Ride. | AI Car Advisor โดยน้องรูม",
  description: "KUI CAR (คุยคาร์) ผู้ช่วยเลือกรถยนต์ AI ส่วนบุคคล — เราไม่ได้แค่รู้เรื่องรถ แต่เราเข้าใจคุณ ให้ VROOMI (น้องรูม) ช่วยจับคู่รถที่ใช่กับไลฟ์สไตล์และงบของคุณ พร้อมเหตุผลและที่มาของคะแนน",
  viewport: { width: "device-width", initialScale: 1 },
  themeColor: "#F3F5F7",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="th">
      <body className="site-body">
        <SiteHeader />
        <main id="main">{children}</main>
        <SiteFooter />
        <CompareTray />
      </body>
    </html>
  );
}
