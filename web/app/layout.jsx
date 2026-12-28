import "@livekit/components-styles";
import "./globals.css";

export const metadata = {
  title: "Aria — Aura Skincare AI Voice Support",
  description: "Real-time multilingual voice support agent and manager control panel for Aura Skincare.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
