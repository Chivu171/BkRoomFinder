export const BK_CENTER = [105.8445, 21.0026] as [number, number];

// Shown for listings with no photo so cards/modals never look empty.
export const DEFAULT_IMG = '/room-placeholder.jpg';

export const DISTRICTS = ['Hai Bà Trưng', 'Đống Đa', 'Hoàng Mai', 'Cầu Giấy', 'Thanh Xuân', 'Long Biên', 'Ba Đình'];

export const AMENITIES = ['điều hòa', 'máy lạnh', 'nóng lạnh', 'máy giặt', 'bếp', 'bảo vệ', 'camera', 'tủ lạnh', 'gửi xe', 'ban công', 'thang máy'];

export const QUICK_SUGGESTIONS = [
  'phòng dưới 3 triệu gần BK',
  'có điều hòa, gần BK trong 3km',
  'phòng khép kín có nóng lạnh',
  'phòng trọ quận Đống Đa',
  'phòng có máy giặt điều hòa',
];

export const REPORT_REASONS = ['Giá không đúng', 'Đã hết phòng', 'Thông tin sai', 'Lừa đảo', 'Khác'];

export const PRICE_OPTIONS = [2000000, 3000000, 4000000, 5000000];
export const DISTANCE_OPTIONS = [1000, 3000, 5000];

export interface Filters {
  price_max: number | null;
  max_distance_to_bk_m: number | null;
  district: string | null;
  amenities: string[];
}

export const DEFAULT_FILTERS: Filters = {
  price_max: null,
  max_distance_to_bk_m: null,
  district: null,
  amenities: [],
};

export type SortOption = 'relevance' | 'price_asc' | 'price_desc' | 'distance';

export const SORT_LABELS: Record<SortOption, string> = {
  relevance: 'Phù hợp nhất',
  price_asc: 'Giá thấp → cao',
  price_desc: 'Giá cao → thấp',
  distance: 'Gần BK nhất',
};
