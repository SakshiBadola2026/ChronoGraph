import type { Metadata } from "next";
import "./globals.css";

// Page metadata shown in the browser tab
export const metadata: Metadata = {
  title: "ChronoGraph — Enterprise Forensics Explorer",
  description: "Temporal GraphRAG Explorer for Enterprise Engineering Forensics.",
};

// RootLayout wraps every page in our Next.js App Router app
export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
