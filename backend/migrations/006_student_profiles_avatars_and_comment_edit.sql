-- ==============================================================================
-- Migration 006: Student Profiles, Supabase Storage Avatars Bucket & Comment Edit
-- Project: MingalarMate (Existing Supabase Cloud Database)
-- Safe & Idempotent: Additive changes only; reuses existing public.profiles table
-- and preserves all existing accounts, roles, posts, comments, and events.
-- Run AFTER 001 through 005.
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Extend existing public.profiles table with rich student profile columns
-- ------------------------------------------------------------------------------
ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS avatar_url TEXT,
    ADD COLUMN IF NOT EXISTS avatar_path TEXT,
    ADD COLUMN IF NOT EXISTS nationality TEXT,
    ADD COLUMN IF NOT EXISTS department TEXT,
    ADD COLUMN IF NOT EXISTS academic_year TEXT,
    ADD COLUMN IF NOT EXISTS bio TEXT,
    ADD COLUMN IF NOT EXISTS languages TEXT[] DEFAULT ARRAY['English']::TEXT[],
    ADD COLUMN IF NOT EXISTS social_links JSONB DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS privacy_settings JSONB DEFAULT '{"show_bio": true, "show_nationality": true, "show_social_links": true, "show_university": true}'::jsonb;

-- ------------------------------------------------------------------------------
-- 2. Allow comment owners (and admins) to edit their own forum comments/replies
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS "Users can update own comments" ON public.forum_comments;
CREATE POLICY "Users can update own comments"
    ON public.forum_comments FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

-- ------------------------------------------------------------------------------
-- 3. Create Supabase Storage bucket 'avatars' (2MB limit, JPG/PNG/WebP only)
-- ------------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'avatars',
    'avatars',
    true,
    2097152,
    ARRAY['image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- ------------------------------------------------------------------------------
-- 4. Strict Owner-Only Storage RLS Policies on storage.objects for 'avatars'
--    Each user's avatar is stored under path: <auth.uid()>/avatar.<ext>
--    Users can ONLY upload, replace, or delete files inside their own folder.
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS "Avatar images are publicly viewable" ON storage.objects;
CREATE POLICY "Avatar images are publicly viewable"
    ON storage.objects FOR SELECT
    USING (bucket_id = 'avatars');

DROP POLICY IF EXISTS "Users can upload their own avatar" ON storage.objects;
CREATE POLICY "Users can upload their own avatar"
    ON storage.objects FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "Users can update their own avatar" ON storage.objects;
CREATE POLICY "Users can update their own avatar"
    ON storage.objects FOR UPDATE
    TO authenticated
    USING (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    )
    WITH CHECK (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "Users can delete their own avatar" ON storage.objects;
CREATE POLICY "Users can delete their own avatar"
    ON storage.objects FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'avatars'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );
