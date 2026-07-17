import type { Metadata } from "next";
import { IBM_Plex_Sans, Literata } from "next/font/google";
import "./globals.css";

const sans = IBM_Plex_Sans({
  variable: "--font-sans",
  subsets: ["cyrillic", "latin"],
  weight: ["400", "500", "600"],
});

const serif = Literata({
  variable: "--font-serif",
  subsets: ["cyrillic", "latin"],
  weight: ["500", "600"],
});

export const metadata: Metadata = {
  title: "QADAM AI — проверка договора аренды",
  description:
    "Проверка договора аренды жилья в Казахстане: рискованные условия, официальные источники и понятные следующие шаги.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html data-scroll-behavior="smooth" lang="ru">
      <body className={`${sans.variable} ${serif.variable}`}>
        <a className="skip-link" href="#main-content">
          Перейти к содержанию
        </a>
        {children}
      </body>
    </html>
  );
}
