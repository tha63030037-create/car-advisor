import Link from "next/link";

export const metadata = { title: "ไม่พบหน้านี้ · KUI CAR" };

export default function NotFound() {
  return (
    <div className="wrap page" style={{ textAlign: "center", padding: "64px 16px" }}>
      <h1 className="h2">ไม่พบหน้านี้</h1>
      <p className="muted">ลิงก์อาจพิมพ์ผิด หรือหน้านี้ถูกย้ายไปแล้ว</p>
      <p style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap", marginTop: 20 }}>
        <Link href="/" className="btn btn-primary">กลับหน้าแรก</Link>
        <Link href="/advisor" className="btn btn-ghost">เริ่มหารถ</Link>
      </p>
    </div>
  );
}
