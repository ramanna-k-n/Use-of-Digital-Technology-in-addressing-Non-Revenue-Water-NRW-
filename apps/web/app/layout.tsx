import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth-context";

export const metadata: Metadata = {
  title: "Use of Digital Technology in Addressing Non-Revenue Water (NRW)",
  description:
    "Final review project: Use of Digital Technology in Addressing Non-Revenue Water (NRW).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
