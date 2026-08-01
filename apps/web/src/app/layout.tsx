import type { Metadata, Viewport } from 'next';
import { Inter, Space_Grotesk } from 'next/font/google';
import './globals.css';

const inter = Inter({
  subsets: ['latin', 'vietnamese'],
  variable: '--font-inter',
  display: 'swap',
});

const spaceGrotesk = Space_Grotesk({
  subsets: ['latin', 'vietnamese'],
  variable: '--font-space-grotesk',
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'BkRoomFinder - Tìm phòng trọ gần Bách Khoa chính xác, minh bạch',
  description: 'Aggregator tìm phòng trọ cho sinh viên Bách Khoa Hà Nội. AI search bằng ngôn ngữ tự nhiên, bộ lọc theo giá, khoảng cách, quận và tiện nghi, bản đồ vị trí thực, nút báo cáo tránh tin trùng/spam.',
  keywords: ['phòng trọ Bách Khoa', 'nhà trọ sinh viên Hà Nội', 'tìm phòng trọ gần BK', 'phòng trọ giá rẻ'],
  authors: [{ name: 'BkRoomFinder' }],
  openGraph: {
    type: 'website',
    locale: 'vi_VN',
    url: 'https://bkroomfinder.vercel.app',
    siteName: 'BkRoomFinder',
    title: 'BkRoomFinder - Tìm phòng trọ gần Bách Khoa',
    description: 'Tìm phòng gần BK, lọc theo giá/khoảng cách/quận, AI hiểu tiếng Việt',
    images: [{ url: '/og-image.png', width: 1200, height: 630 }],
  },
  twitter: {
    card: 'summary_large_image',
    title: 'BkRoomFinder',
    description: 'Tìm phòng trọ gần Bách Khoa chính xác, minh bạch',
  },
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  themeColor: '#001F45',
  width: 'device-width',
  initialScale: 1,
  maximumScale: 5,
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="vi"
      className={`${inter.variable} ${spaceGrotesk.variable} font-sans`}
    >
      <head>
        <link rel="preconnect" href="https://api.mapbox.com" />
        <link rel="preconnect" href="https://tiles.mapbox.com" />
      </head>
      <body className="min-h-screen bg-blueprint">{children}</body>
    </html>
  );
}
