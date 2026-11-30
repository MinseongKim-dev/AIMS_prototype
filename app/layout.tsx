import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'AIMS VQA — Medical Visual QA',
  description: 'Baseline · w-RAG · Expert-CFG comparison for medical visual question answering',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
