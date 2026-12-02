import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import Nav from "@/components/Nav";
import { meta } from "@/lib/data";
import "./globals.css";

const sans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const mono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Court Edge · NBA predictions",
  description: `NBA winner, line and total predictions compared with ${meta.odds_book ?? "Australian bookmaker"} odds.`,
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en-AU">
      <body className={`${sans.variable} ${mono.variable}`}>
        <header className="header">
          <div className="header-inner">
            <Link href="/" className="brand"><span className="brand-dot" />Court Edge</Link>
            <Nav />
          </div>
        </header>
        <main className="main">{children}</main>
        <footer className="footer">
          <div className="footer-inner">
            <div>Predictions are statistical estimates for information and entertainment, not betting or financial advice. Bookmaker lines are hard to beat over time.</div>
            <div>Gamble responsibly. Set a limit and stick to it. Free, confidential support: Gambling Help Online · 1800 858 858 · gamblinghelponline.org.au. 18+ only.</div>
            <div>Data: ESPN public feeds (schedule, scores, injuries, news) and The Odds API ({meta.odds_book ?? "Australian bookmakers"}).</div>
          </div>
        </footer>
      </body>
    </html>
  );
}
