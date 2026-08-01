import { Snowflake, Wifi, Ruler, CookingPot, ShieldCheck, Camera, Car, Refrigerator, Trees, ArrowUpDown } from 'lucide-react';

export function getAmenityIcon(amenity: string) {
  const a = amenity.toLowerCase();
  if (a.includes('điều hòa') || a.includes('máy lạnh')) return Snowflake;
  if (a.includes('wifi')) return Wifi;
  if (a.includes('nóng lạnh') || a.includes('bình nóng')) return ArrowUpDown;
  if (a.includes('bếp')) return CookingPot;
  if (a.includes('bảo vệ')) return ShieldCheck;
  if (a.includes('camera')) return Camera;
  if (a.includes('gửi xe')) return Car;
  if (a.includes('tủ lạnh')) return Refrigerator;
  if (a.includes('ban công')) return Trees;
  if (a.includes('thang máy')) return ArrowUpDown;
  return Ruler;
}

export function escapeHtml(str: string): string {
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}
