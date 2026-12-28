import type { Metadata } from "next";
import "./globals.css";
import "./production.css";
import "./reader.css";
import { AuthProvider } from "@/components/auth/AuthContext";
import { ToastProvider } from "@/components/ui/ToastContext";
import { AppShell } from "@/components/GlobalSidebar";

export const metadata: Metadata = {
  title: "VidyaVerse — Interactive Learning Hub",
  description:
    "Persona-driven, curriculum-grounded teaching, learning, and assessment platform for Standard IV.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <head>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="manifest" href="/manifest.webmanifest" />
        <meta name="theme-color" content="#B45309" />
      </head>
      <body className="bg-[#FAF7F0] text-[#2A2118]">
        <ToastProvider>
          <AuthProvider>
            <AppShell>{children}</AppShell>
          </AuthProvider>
        </ToastProvider>
      </body>
    </html>
  );
}
