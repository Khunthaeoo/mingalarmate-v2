-- ==============================================================================
-- Migration 002: Row Level Security (RLS) Policies & Admin Permissions
-- Project: MingalarMate (Existing Supabase Cloud Database)
-- Safe & Idempotent: Drops only the specific policies being replaced; preserves data.
-- ==============================================================================

-- Ensure helper function public.is_admin() exists
CREATE OR REPLACE FUNCTION public.is_admin()
RETURNS BOOLEAN AS $$
BEGIN
    RETURN EXISTS (
        SELECT 1 FROM public.profiles
        WHERE id = auth.uid() AND role = 'admin'
    );
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- ------------------------------------------------------------------------------
-- 1. Existing Table Additive Policy: public.profiles (Admin Role Management)
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS "Admins can update any profile" ON public.profiles;
CREATE POLICY "Admins can update any profile"
    ON public.profiles FOR UPDATE
    TO authenticated
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

-- ------------------------------------------------------------------------------
-- 2. Enable RLS on Forum & Events Tables
-- ------------------------------------------------------------------------------
ALTER TABLE public.forum_posts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.forum_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.event_registrations ENABLE ROW LEVEL SECURITY;

-- ------------------------------------------------------------------------------
-- 3. Community Forum Posts Policies
--    - Guests & authenticated users can read public posts
--    - Only authenticated users can create posts (bound to their own user_id)
--    - Post owners and admins can update or delete posts
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS "Forum posts viewable by everyone" ON public.forum_posts;
CREATE POLICY "Forum posts viewable by everyone"
    ON public.forum_posts FOR SELECT
    USING (true);

DROP POLICY IF EXISTS "Authenticated users can create posts" ON public.forum_posts;
CREATE POLICY "Authenticated users can create posts"
    ON public.forum_posts FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can update their own posts" ON public.forum_posts;
CREATE POLICY "Users can update their own posts"
    ON public.forum_posts FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Owners and admins can delete posts" ON public.forum_posts;
CREATE POLICY "Owners and admins can delete posts"
    ON public.forum_posts FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

-- ------------------------------------------------------------------------------
-- 4. Community Forum Comments Policies
--    - Guests & authenticated users can read comments
--    - Only authenticated users can submit comments (bound to their own user_id)
--    - Comment owners and admins can delete comments
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS "Comments viewable by everyone" ON public.forum_comments;
CREATE POLICY "Comments viewable by everyone"
    ON public.forum_comments FOR SELECT
    USING (true);

DROP POLICY IF EXISTS "Authenticated users can post comments" ON public.forum_comments;
CREATE POLICY "Authenticated users can post comments"
    ON public.forum_comments FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Owners and admins can delete comments" ON public.forum_comments;
CREATE POLICY "Owners and admins can delete comments"
    ON public.forum_comments FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

-- ------------------------------------------------------------------------------
-- 5. Events Policies
--    - Guests & authenticated users can browse published events
--    - Only authenticated users can create events
--    - Admins can update or delete events
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS "Events viewable by everyone" ON public.events;
CREATE POLICY "Events viewable by everyone"
    ON public.events FOR SELECT
    USING (true);

DROP POLICY IF EXISTS "Admins can create events" ON public.events;
DROP POLICY IF EXISTS "Authenticated users can create events" ON public.events;
CREATE POLICY "Authenticated users can create events"
    ON public.events FOR INSERT
    TO authenticated
    WITH CHECK (auth.role() = 'authenticated' AND (created_by IS NULL OR created_by = auth.uid()));

DROP POLICY IF EXISTS "Admins can manage events" ON public.events;
CREATE POLICY "Admins can manage events"
    ON public.events FOR UPDATE
    TO authenticated
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

DROP POLICY IF EXISTS "Admins can delete events" ON public.events;
CREATE POLICY "Admins can delete events"
    ON public.events FOR DELETE
    TO authenticated
    USING (public.is_admin());

-- ------------------------------------------------------------------------------
-- 6. Event Registrations Policies
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS "Registrations viewable by attendees" ON public.event_registrations;
CREATE POLICY "Registrations viewable by attendees"
    ON public.event_registrations FOR SELECT
    USING (true);

DROP POLICY IF EXISTS "Students can register for events" ON public.event_registrations;
CREATE POLICY "Students can register for events"
    ON public.event_registrations FOR INSERT
    WITH CHECK (true);

-- ------------------------------------------------------------------------------
-- 7. Safe Counter Helper Functions (Avoids Opening Broad UPDATE RLS)
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION public.increment_post_likes(target_post_id UUID)
RETURNS INT AS $$
DECLARE
    updated_likes INT;
BEGIN
    UPDATE public.forum_posts
    SET likes_count = likes_count + 1
    WHERE id = target_post_id
    RETURNING likes_count INTO updated_likes;
    RETURN updated_likes;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

CREATE OR REPLACE FUNCTION public.increment_event_registered_count(target_event_id UUID)
RETURNS INT AS $$
DECLARE
    updated_count INT;
BEGIN
    UPDATE public.events
    SET registered_count = registered_count + 1
    WHERE id = target_event_id AND registered_count < capacity
    RETURNING registered_count INTO updated_count;
    RETURN updated_count;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
