import "./globals.css";

export const metadata = {
  title: "SupportTriage · ข้อ 5 (CWN ID24)",
  description: "1 บรรทัดต่อ 1 คำขอ · ระบบจะจัดหมวด 11 กลุ่มและร่างคำตอบให้เจ้าหน้าที่อัตโนมัติ",
};

export default function RootLayout({ children }) {
  return (
    <html lang="th">
      <body>{children}</body>
    </html>
  );
}
