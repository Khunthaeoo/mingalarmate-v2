-- ==============================================================================
-- Migration 005: Admin Event Status (Cancelled) & Website Feedback Extension
-- Project: MingalarMate (Existing Supabase Cloud Database)
-- Safe & Idempotent: Additive changes only; reuses existing events & feedback
-- tables without overwriting or deleting any existing records.
-- Run AFTER 001, 002, 003, and 004.
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Add status column to public.events (supports active / cancelled)
--    Preserves all existing events (defaulting to 'active') and registrations.
-- ------------------------------------------------------------------------------
ALTER TABLE public.events
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'active';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_events_status'
    ) THEN
        ALTER TABLE public.events
            ADD CONSTRAINT chk_events_status
            CHECK (status IN ('active', 'cancelled'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_events_status ON public.events(status);
CREATE INDEX IF NOT EXISTS idx_events_created_by ON public.events(created_by);

-- ------------------------------------------------------------------------------
-- 2. Extend existing public.feedback table to support Website Feedback Form
--    (Reuses public.feedback without creating a duplicate table; existing AI
--     chat rating rows remain completely intact.)
-- ------------------------------------------------------------------------------
ALTER TABLE public.feedback
    ADD COLUMN IF NOT EXISTS name TEXT,
    ADD COLUMN IF NOT EXISTS email TEXT,
    ADD COLUMN IF NOT EXISTS category TEXT DEFAULT 'general',
    ADD COLUMN IF NOT EXISTS message TEXT,
    ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'new';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_feedback_category'
    ) THEN
        ALTER TABLE public.feedback
            ADD CONSTRAINT chk_feedback_category
            CHECK (category IS NULL OR category IN ('suggestion', 'bug_report', 'general', 'other', 'ai_chat'));
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_feedback_status'
    ) THEN
        ALTER TABLE public.feedback
            ADD CONSTRAINT chk_feedback_status
            CHECK (status IN ('new', 'reviewed', 'resolved'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_feedback_created_at ON public.feedback(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_feedback_status ON public.feedback(status);
CREATE INDEX IF NOT EXISTS idx_feedback_category ON public.feedback(category);

-- ------------------------------------------------------------------------------
-- 3. Tighten & Update RLS Policies on public.feedback
--    - Guests (user_id IS NULL) and signed-in users (user_id = auth.uid())
--      can submit feedback.
--    - Guests CANNOT read any feedback.
--    - Signed-in users can ONLY read their own feedback.
--    - Admins can read and update ALL feedback submissions.
-- ------------------------------------------------------------------------------
ALTER TABLE public.feedback ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can create feedback" ON public.feedback;
DROP POLICY IF EXISTS "Anyone can submit feedback" ON public.feedback;
CREATE POLICY "Anyone can submit feedback"
    ON public.feedback FOR INSERT
    WITH CHECK (user_id IS NULL OR auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can view their own feedback, admins view all" ON public.feedback;
CREATE POLICY "Users can view their own feedback, admins view all"
    ON public.feedback FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Admins can update feedback status" ON public.feedback;
CREATE POLICY "Admins can update feedback status"
    ON public.feedback FOR UPDATE
    TO authenticated
    USING (public.is_admin())
    WITH CHECK (public.is_admin());
