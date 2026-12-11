-- ==============================================================================
-- Migration 004: Event Deadlines, Creator Registration Privacy,
--                Threaded Forum Replies, and Unique Post Likes
-- Project: MingalarMate (Existing Supabase Cloud Database)
-- Safe & Idempotent: Additive changes only; preserves all existing tables & data.
-- Run AFTER 001, 002, and 003.
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Extend public.events with End Date, Registration Deadline, Cover Image,
--    and Optional Capacity
-- ------------------------------------------------------------------------------
ALTER TABLE public.events
    ADD COLUMN IF NOT EXISTS end_date TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS registration_deadline TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS cover_image_url TEXT;

-- Allow capacity to be NULL (unlimited participants)
ALTER TABLE public.events
    ALTER COLUMN capacity DROP NOT NULL;

ALTER TABLE public.events
    ALTER COLUMN capacity DROP DEFAULT;

-- Add date validation constraints safely
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_events_end_after_start'
    ) THEN
        ALTER TABLE public.events
            ADD CONSTRAINT chk_events_end_after_start
            CHECK (end_date IS NULL OR end_date >= event_date);
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_events_deadline_before_start'
    ) THEN
        ALTER TABLE public.events
            ADD CONSTRAINT chk_events_deadline_before_start
            CHECK (registration_deadline IS NULL OR registration_deadline <= event_date);
    END IF;
END $$;

-- ------------------------------------------------------------------------------
-- 2. Extend public.event_registrations with Status & Strict Creator/Admin RLS
-- ------------------------------------------------------------------------------
ALTER TABLE public.event_registrations
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'registered'
        CHECK (status IN ('registered', 'cancelled')),
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();

CREATE INDEX IF NOT EXISTS idx_event_registrations_user_id
    ON public.event_registrations(user_id);
CREATE INDEX IF NOT EXISTS idx_event_registrations_status
    ON public.event_registrations(event_id, status);

-- Tighten RLS on event_registrations:
-- Only the registered participant, the event creator, or an admin can view rows.
DROP POLICY IF EXISTS "Registrations viewable by attendees" ON public.event_registrations;
DROP POLICY IF EXISTS "Users view own registrations; creators view own events; admins view all" ON public.event_registrations;
CREATE POLICY "Users view own registrations; creators view own events; admins view all"
    ON public.event_registrations FOR SELECT
    TO authenticated
    USING (
        auth.uid() = user_id
        OR public.is_admin()
        OR EXISTS (
            SELECT 1 FROM public.events e
            WHERE e.id = event_registrations.event_id
              AND e.created_by = auth.uid()
        )
    );

DROP POLICY IF EXISTS "Students can register for events" ON public.event_registrations;
DROP POLICY IF EXISTS "Authenticated users can register themselves" ON public.event_registrations;
CREATE POLICY "Authenticated users can register themselves"
    ON public.event_registrations FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update own registration or admins manage" ON public.event_registrations;
CREATE POLICY "Users can update own registration or admins manage"
    ON public.event_registrations FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Users can delete own registration or admins delete" ON public.event_registrations;
CREATE POLICY "Users can delete own registration or admins delete"
    ON public.event_registrations FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

-- Exact registration counter sync function (SECURITY DEFINER)
CREATE OR REPLACE FUNCTION public.sync_event_registered_count(target_event_id UUID)
RETURNS INT AS $$
DECLARE
    active_count INT;
BEGIN
    SELECT COUNT(*)::INT INTO active_count
    FROM public.event_registrations
    WHERE event_id = target_event_id AND status = 'registered';

    UPDATE public.events
    SET registered_count = active_count
    WHERE id = target_event_id;

    RETURN active_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- ------------------------------------------------------------------------------
-- 3. Extend public.forum_comments for Threaded Nested Replies
-- ------------------------------------------------------------------------------
ALTER TABLE public.forum_comments
    ADD COLUMN IF NOT EXISTS parent_comment_id UUID REFERENCES public.forum_comments(id) ON DELETE CASCADE;

CREATE INDEX IF NOT EXISTS idx_forum_comments_parent_id
    ON public.forum_comments(parent_comment_id);

-- ------------------------------------------------------------------------------
-- 4. Create public.forum_post_likes for Unique Per-User Likes & Popular Ranking
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.forum_post_likes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    post_id UUID NOT NULL REFERENCES public.forum_posts(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (post_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_forum_post_likes_post_id ON public.forum_post_likes(post_id);
CREATE INDEX IF NOT EXISTS idx_forum_post_likes_user_id ON public.forum_post_likes(user_id);

ALTER TABLE public.forum_post_likes ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Post likes viewable by everyone" ON public.forum_post_likes;
CREATE POLICY "Post likes viewable by everyone"
    ON public.forum_post_likes FOR SELECT
    USING (true);

DROP POLICY IF EXISTS "Authenticated users can like posts" ON public.forum_post_likes;
CREATE POLICY "Authenticated users can like posts"
    ON public.forum_post_likes FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can unlike their own likes" ON public.forum_post_likes;
CREATE POLICY "Users can unlike their own likes"
    ON public.forum_post_likes FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

-- Exact post likes counter sync function (SECURITY DEFINER)
CREATE OR REPLACE FUNCTION public.sync_post_likes_count(target_post_id UUID)
RETURNS INT AS $$
DECLARE
    total_likes INT;
BEGIN
    SELECT COUNT(*)::INT INTO total_likes
    FROM public.forum_post_likes
    WHERE post_id = target_post_id;

    UPDATE public.forum_posts
    SET likes_count = total_likes
    WHERE id = target_post_id;

    RETURN total_likes;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
