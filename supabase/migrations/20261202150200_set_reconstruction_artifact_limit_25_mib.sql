-- Allow larger generated OBJ files while remaining within Supabase Free's
-- documented 50 MB per-file upload limit. This changes only this
-- private bucket's per-object limit; bucket privacy, MIME restrictions and
-- Storage ownership policies are unchanged.
UPDATE storage.buckets
SET file_size_limit = 26214400
WHERE id = 'reconstruction-artifacts'
  AND file_size_limit = 12582912;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM storage.buckets
    WHERE id = 'reconstruction-artifacts'
      AND file_size_limit = 26214400
  ) THEN
    RAISE EXCEPTION 'Expected reconstruction-artifacts bucket limit to be 25 MiB';
  END IF;
END $$;
