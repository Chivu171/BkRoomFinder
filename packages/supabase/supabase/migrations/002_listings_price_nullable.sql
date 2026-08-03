-- Allow listings without a stated price (FB posts often omit price; show "Liên hệ")
ALTER TABLE listings ALTER COLUMN price_vnd DROP NOT NULL;
