import type { Metadata } from "next";
import "./globals.css";
import "./production.css";
import "./reader.css";
import "./story-quiz.css";
import "./maths-quiz.css";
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
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link
          href="https://fonts.googleapis.com/css2?family=Eczar:wght@700;800&family=Noto+Sans+Devanagari:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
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
