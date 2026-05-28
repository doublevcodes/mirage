import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Mirage — Semantic Fraud Firewall",
  description: "Real-time semantic fraud detection for AI-native advertising",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full overflow-hidden">
      <body className="scanlines grid-bg font-sans antialiased h-full overflow-hidden">
        {children}
      </body>
    </html>
  );
}
