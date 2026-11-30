import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'AIMS VQA Demo',
  description: 'Medical VQA — Baseline / w-RAG / Expert-CFG comparison',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
