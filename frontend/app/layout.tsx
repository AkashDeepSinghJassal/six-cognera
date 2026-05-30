import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import Sidebar from "@/components/Sidebar";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "Intelligence Brain | SIX Financial",
  description: "AI-powered organizational knowledge platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full">
      <body className={`${inter.variable} font-sans h-full`} style={{ background: "#030712", color: "#e2e8f0" }}>
        <div className="flex h-full">
          <Sidebar />
          <main className="flex-1 overflow-hidden min-w-0">{children}</main>
        </div>
      </body>
    </html>
  );
}
