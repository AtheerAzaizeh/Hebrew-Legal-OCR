import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "מערכת משפטית — עוזר חכם",
  description: "Israeli legal assistant (Phase 0+1)",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="he" dir="rtl">
      <body>{children}</body>
    </html>
  );
}
