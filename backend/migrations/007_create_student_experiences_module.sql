-- ==============================================================================
-- Migration 007: Student Experiences Module (Hardened Security Revision)
-- Project: MingalarMate V2 (Existing Supabase Cloud Database)
-- ==============================================================================
-- SAFETY GUARANTEES:
--   - Additive only: does NOT modify migrations 001-006, existing tables,
--     public.is_admin(), or existing storage bucket 'avatars'.
--   - Idempotent: safe to re-run without altering existing objects destructively.
--   - Zero custom GUC bypasses; all SECURITY DEFINER functions use SET search_path = ''
--     with fully qualified identifiers and strict EXECUTE revocations.
--   - Atomic delta counter triggers (concurrency-safe & cascade-safe).
--   - Explicit least-privilege table/column grants paired with strict RLS policies.
--   - Do NOT execute without explicit project owner approval.
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Main Table: public.experiences
--    Separate from official Information Center (public.articles).
--    Supports Draft -> Pending Review -> Published / Rejected / Archived,
--    plus safe pending revisions of published stories via parent_experience_id.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.experiences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    author_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    parent_experience_id UUID NULL REFERENCES public.experiences(id) ON DELETE CASCADE,

    title TEXT NOT NULL CHECK (char_length(btrim(title)) BETWEEN 1 AND 150),
    summary TEXT NOT NULL CHECK (char_length(btrim(summary)) BETWEEN 1 AND 300),
    content TEXT NOT NULL CHECK (char_length(btrim(content)) BETWEEN 1 AND 20000),

    category TEXT NOT NULL CHECK (category IN (
        'University Life',
        'Scholarships',
        'University Applications',
        'Part-time Jobs',
        'Accommodation',
        'Learning Chinese',
        'Taiwan Culture',
        'Daily Life',
        'Student Activities',
        'Personal Journey',
        'Other'
    )),
    language TEXT NOT NULL DEFAULT 'en' CHECK (language IN ('en', 'my', 'zh-TW')),

    cover_image_url TEXT NULL,
    cover_image_path TEXT NULL,
    additional_images JSONB NOT NULL DEFAULT '[]'::jsonb,

    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN (
        'draft',
        'pending_review',
        'published',
        'rejected',
        'archived'
    )),
    is_featured BOOLEAN NOT NULL DEFAULT FALSE,
    author_confirmed BOOLEAN NOT NULL DEFAULT FALSE,

    rejection_reason TEXT NULL,
    reviewer_id UUID NULL REFERENCES public.profiles(id) ON DELETE SET NULL,
    published_at TIMESTAMPTZ NULL,

    likes_count INT NOT NULL DEFAULT 0 CHECK (likes_count >= 0),
    comments_count INT NOT NULL DEFAULT 0 CHECK (comments_count >= 0),

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Revisions of published stories can never themselves be directly published
    CONSTRAINT chk_revision_not_published CHECK (
        parent_experience_id IS NULL OR status <> 'published'
    ),
    -- Rejections must include an administrator explanation
    CONSTRAINT chk_rejection_reason_required CHECK (
        status <> 'rejected' OR (rejection_reason IS NOT NULL AND char_length(btrim(rejection_reason)) >= 3)
    )
);

-- Pagination, discovery, moderation, and author dashboard indexes
CREATE INDEX IF NOT EXISTS idx_experiences_public_latest
    ON public.experiences (published_at DESC, created_at DESC)
    WHERE status = 'published' AND parent_experience_id IS NULL;

CREATE INDEX IF NOT EXISTS idx_experiences_public_popular
    ON public.experiences (likes_count DESC, published_at DESC)
    WHERE status = 'published' AND parent_experience_id IS NULL;

CREATE INDEX IF NOT EXISTS idx_experiences_public_commented
    ON public.experiences (comments_count DESC, published_at DESC)
    WHERE status = 'published' AND parent_experience_id IS NULL;

CREATE INDEX IF NOT EXISTS idx_experiences_category_status
    ON public.experiences (category, status, published_at DESC);

CREATE INDEX IF NOT EXISTS idx_experiences_language_status
    ON public.experiences (language, status, published_at DESC);

CREATE INDEX IF NOT EXISTS idx_experiences_author_status
    ON public.experiences (author_id, status, updated_at DESC);

CREATE INDEX IF NOT EXISTS idx_experiences_parent_id
    ON public.experiences (parent_experience_id)
    WHERE parent_experience_id IS NOT NULL;

-- ------------------------------------------------------------------------------
-- 2. Likes Table: public.experience_likes
--    One like per authenticated user per published story.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.experience_likes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experience_id UUID NOT NULL REFERENCES public.experiences(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_experience_likes_user UNIQUE (experience_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_experience_likes_experience_id
    ON public.experience_likes (experience_id);

CREATE INDEX IF NOT EXISTS idx_experience_likes_user_id
    ON public.experience_likes (user_id);

-- ------------------------------------------------------------------------------
-- 3. Comments Table: public.experience_comments
--    Supports top-level comments and optional 1-level replies (parent_comment_id).
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.experience_comments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experience_id UUID NOT NULL REFERENCES public.experiences(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    parent_comment_id UUID NULL REFERENCES public.experience_comments(id) ON DELETE CASCADE,
    content TEXT NOT NULL CHECK (char_length(btrim(content)) BETWEEN 1 AND 2000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT chk_comment_not_self_parent CHECK (
        parent_comment_id IS NULL OR parent_comment_id <> id
    )
);

CREATE INDEX IF NOT EXISTS idx_experience_comments_exp_created
    ON public.experience_comments (experience_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_experience_comments_parent
    ON public.experience_comments (parent_comment_id)
    WHERE parent_comment_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_experience_comments_user_id
    ON public.experience_comments (user_id);

-- ------------------------------------------------------------------------------
-- 4. Content Reports Table: public.experience_reports
--    Prevents duplicate reports per user/target and validates target existence.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.experience_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reporter_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    target_type TEXT NOT NULL CHECK (target_type IN ('story', 'comment')),
    target_id UUID NOT NULL,
    reason TEXT NOT NULL CHECK (reason IN (
        'Spam',
        'Inaccurate or misleading information',
        'Offensive content',
        'Privacy violation',
        'Copyright concern',
        'Other'
    )),
    description TEXT NULL CHECK (description IS NULL OR char_length(description) <= 1000),
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'reviewed', 'dismissed', 'action_taken')),
    admin_note TEXT NULL CHECK (admin_note IS NULL OR char_length(admin_note) <= 1000),
    reviewed_by UUID NULL REFERENCES public.profiles(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_experience_reports_user_target UNIQUE (reporter_id, target_type, target_id)
);

CREATE INDEX IF NOT EXISTS idx_experience_reports_status_created
    ON public.experience_reports (status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_experience_reports_target
    ON public.experience_reports (target_type, target_id);

-- ------------------------------------------------------------------------------
-- 5. Notifications Table: public.experience_notifications
--    Created exclusively by trusted SECURITY DEFINER triggers/functions.
-- ------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.experience_notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    type TEXT NOT NULL CHECK (type IN (
        'story_approved',
        'story_rejected',
        'new_comment',
        'comment_reply',
        'report_reviewed'
    )),
    experience_id UUID NULL REFERENCES public.experiences(id) ON DELETE CASCADE,
    message TEXT NOT NULL CHECK (char_length(btrim(message)) BETWEEN 1 AND 500),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    dedupe_key TEXT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_experience_notifications_user_unread
    ON public.experience_notifications (user_id, is_read, created_at DESC);

-- ==============================================================================
-- 6. SECURITY TRIGGERS & ATOMIC REVISION APPROVAL RPC
--    - Zero custom GUC bypasses: relies on PostgreSQL current_user role separation
--      (PostgREST sessions execute as 'authenticated'/'anon'; SECURITY DEFINER
--      triggers/RPCs execute as their owner role, which cannot be spoofed).
--    - All SECURITY DEFINER functions set search_path = '' and fully qualify names.
-- ==============================================================================

-- 6A. Protect server-managed & moderation-only columns on public.experiences
CREATE OR REPLACE FUNCTION public.guard_experience_protected_columns()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    -- Trusted internal SECURITY DEFINER triggers/RPCs and DB owner roles execute
    -- with current_user NOT IN ('authenticated', 'anon'). Ordinary API sessions
    -- always execute as 'authenticated' or 'anon' and cannot spoof current_user.
    IF current_user NOT IN ('authenticated', 'anon') THEN
        RETURN NEW;
    END IF;

    NEW.updated_at := pg_catalog.now();

    IF TG_OP = 'INSERT' THEN
        IF NOT public.is_admin() THEN
            NEW.likes_count := 0;
            NEW.comments_count := 0;
            NEW.is_featured := FALSE;
            NEW.reviewer_id := NULL;
            NEW.rejection_reason := NULL;
            NEW.published_at := NULL;

            -- Revisions must target the caller's own existing published top-level story
            IF NEW.parent_experience_id IS NOT NULL THEN
                IF NOT EXISTS (
                    SELECT 1 FROM public.experiences p
                    WHERE p.id = NEW.parent_experience_id
                      AND p.author_id = auth.uid()
                      AND p.status = 'published'
                      AND p.parent_experience_id IS NULL
                ) THEN
                    RAISE EXCEPTION 'Revisions can only target your own published story.'
                        USING ERRCODE = '42501';
                END IF;
            END IF;
        END IF;
        RETURN NEW;
    END IF;

    IF TG_OP = 'UPDATE' THEN
        -- Prevent anyone (even via API) from mutating row identity or counters directly
        NEW.id := OLD.id;
        NEW.created_at := OLD.created_at;
        NEW.likes_count := OLD.likes_count;
        NEW.comments_count := OLD.comments_count;

        IF NOT public.is_admin() THEN
            NEW.author_id := OLD.author_id;
            NEW.parent_experience_id := OLD.parent_experience_id;
            NEW.is_featured := OLD.is_featured;
            NEW.reviewer_id := OLD.reviewer_id;
            NEW.rejection_reason := OLD.rejection_reason;
            NEW.published_at := OLD.published_at;
        END IF;
        RETURN NEW;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_guard_experience_protected_columns ON public.experiences;
CREATE TRIGGER trg_guard_experience_protected_columns
    BEFORE INSERT OR UPDATE ON public.experiences
    FOR EACH ROW
    EXECUTE FUNCTION public.guard_experience_protected_columns();

-- 6B. Concurrency-safe & cascade-safe atomic likes_count trigger
CREATE OR REPLACE FUNCTION public.sync_experience_likes_count()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE public.experiences
        SET likes_count = likes_count + 1
        WHERE id = NEW.experience_id;
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        -- Safe during ON DELETE CASCADE: updates 0 rows if parent experience is already deleted
        UPDATE public.experiences
        SET likes_count = GREATEST(0, likes_count - 1)
        WHERE id = OLD.experience_id;
        RETURN OLD;
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_sync_experience_likes_count ON public.experience_likes;
CREATE TRIGGER trg_sync_experience_likes_count
    AFTER INSERT OR DELETE ON public.experience_likes
    FOR EACH ROW
    EXECUTE FUNCTION public.sync_experience_likes_count();

-- 6C. Comment ownership, immutability, self-reference, and 1-level reply validation
CREATE OR REPLACE FUNCTION public.validate_experience_comment()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
    parent_row RECORD;
BEGIN
    NEW.updated_at := pg_catalog.now();

    IF TG_OP = 'UPDATE' THEN
        NEW.id := OLD.id;
        NEW.created_at := OLD.created_at;

        IF current_user IN ('authenticated', 'anon') AND NOT public.is_admin() THEN
            IF NEW.user_id IS DISTINCT FROM OLD.user_id
               OR NEW.experience_id IS DISTINCT FROM OLD.experience_id
               OR NEW.parent_comment_id IS DISTINCT FROM OLD.parent_comment_id THEN
                RAISE EXCEPTION 'Forbidden: Comment ownership, target story, and parent comment cannot be changed.'
                    USING ERRCODE = '42501';
            END IF;
        END IF;
    END IF;

    IF NEW.parent_comment_id IS NOT NULL THEN
        IF NEW.parent_comment_id = NEW.id THEN
            RAISE EXCEPTION 'A comment cannot reference itself as its parent.'
                USING ERRCODE = '23514';
        END IF;

        SELECT id, experience_id, parent_comment_id INTO parent_row
        FROM public.experience_comments
        WHERE id = NEW.parent_comment_id;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Parent comment does not exist.' USING ERRCODE = '23503';
        END IF;

        IF parent_row.experience_id <> NEW.experience_id THEN
            RAISE EXCEPTION 'Parent comment belongs to a different story.' USING ERRCODE = '23514';
        END IF;

        IF parent_row.parent_comment_id IS NOT NULL THEN
            RAISE EXCEPTION 'Only one level of nested replies is allowed.' USING ERRCODE = '23514';
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_validate_experience_comment ON public.experience_comments;
CREATE TRIGGER trg_validate_experience_comment
    BEFORE INSERT OR UPDATE ON public.experience_comments
    FOR EACH ROW
    EXECUTE FUNCTION public.validate_experience_comment();

-- Concurrency-safe & cascade-safe atomic comments_count trigger (handles INSERT, DELETE, and admin story move)
CREATE OR REPLACE FUNCTION public.sync_experience_comments_count()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE public.experiences
        SET comments_count = comments_count + 1
        WHERE id = NEW.experience_id;
        RETURN NEW;
    ELSIF TG_OP = 'DELETE' THEN
        UPDATE public.experiences
        SET comments_count = GREATEST(0, comments_count - 1)
        WHERE id = OLD.experience_id;
        RETURN OLD;
    ELSIF TG_OP = 'UPDATE' AND OLD.experience_id IS DISTINCT FROM NEW.experience_id THEN
        UPDATE public.experiences
        SET comments_count = GREATEST(0, comments_count - 1)
        WHERE id = OLD.experience_id;

        UPDATE public.experiences
        SET comments_count = comments_count + 1
        WHERE id = NEW.experience_id;
        RETURN NEW;
    END IF;
    RETURN COALESCE(NEW, OLD);
END;
$$;

DROP TRIGGER IF EXISTS trg_sync_experience_comments_count ON public.experience_comments;
CREATE TRIGGER trg_sync_experience_comments_count
    AFTER INSERT OR DELETE OR UPDATE OF experience_id ON public.experience_comments
    FOR EACH ROW
    EXECUTE FUNCTION public.sync_experience_comments_count();

-- 6D. Validate report targets (only published stories or comments on published stories)
CREATE OR REPLACE FUNCTION public.validate_experience_report_target()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF NEW.target_type = 'story' THEN
        IF NOT EXISTS (
            SELECT 1 FROM public.experiences e
            WHERE e.id = NEW.target_id
              AND e.status = 'published'
              AND e.parent_experience_id IS NULL
        ) THEN
            RAISE EXCEPTION 'Target story does not exist or is not eligible for reporting.'
                USING ERRCODE = '23503';
        END IF;
    ELSIF NEW.target_type = 'comment' THEN
        IF NOT EXISTS (
            SELECT 1
            FROM public.experience_comments c
            JOIN public.experiences e ON e.id = c.experience_id
            WHERE c.id = NEW.target_id
              AND e.status = 'published'
              AND e.parent_experience_id IS NULL
        ) THEN
            RAISE EXCEPTION 'Target comment does not exist or is not eligible for reporting.'
                USING ERRCODE = '23503';
        END IF;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_validate_experience_report_target ON public.experience_reports;
CREATE TRIGGER trg_validate_experience_report_target
    BEFORE INSERT ON public.experience_reports
    FOR EACH ROW
    EXECUTE FUNCTION public.validate_experience_report_target();

-- 6E. Atomic Admin RPC: Approve Published Story Revision
--     - Verifies public.is_admin()
--     - Locks both revision and parent published row (FOR UPDATE)
--     - Verifies revision is pending_review, parent is published top-level, AND same author_id
--     - Preserves original story ID, public URL, published_at, likes_count, comments_count
CREATE OR REPLACE FUNCTION public.approve_experience_revision(target_revision_id UUID)
RETURNS UUID
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    rev public.experiences%ROWTYPE;
    parent_exp public.experiences%ROWTYPE;
BEGIN
    IF NOT public.is_admin() THEN
        RAISE EXCEPTION 'Forbidden: Only administrators can approve story revisions.'
            USING ERRCODE = '42501';
    END IF;

    SELECT * INTO rev
    FROM public.experiences
    WHERE id = target_revision_id
    FOR UPDATE;

    IF NOT FOUND OR rev.parent_experience_id IS NULL THEN
        RAISE EXCEPTION 'Revision not found or is not a revision of a published story.'
            USING ERRCODE = 'P0002';
    END IF;

    IF rev.status <> 'pending_review' THEN
        RAISE EXCEPTION 'Only pending_review revisions can be approved.'
            USING ERRCODE = '23514';
    END IF;

    SELECT * INTO parent_exp
    FROM public.experiences
    WHERE id = rev.parent_experience_id
    FOR UPDATE;

    IF NOT FOUND OR parent_exp.status <> 'published' OR parent_exp.parent_experience_id IS NOT NULL THEN
        RAISE EXCEPTION 'Parent published story not found or is no longer published.'
            USING ERRCODE = 'P0002';
    END IF;

    IF rev.author_id <> parent_exp.author_id THEN
        RAISE EXCEPTION 'Revision author does not match original published story author.'
            USING ERRCODE = '42501';
    END IF;

    -- Apply approved content onto original published story (preserving id, published_at, likes, comments)
    UPDATE public.experiences
    SET title = rev.title,
        summary = rev.summary,
        content = rev.content,
        category = rev.category,
        language = rev.language,
        cover_image_url = rev.cover_image_url,
        cover_image_path = rev.cover_image_path,
        additional_images = rev.additional_images,
        reviewer_id = auth.uid(),
        updated_at = pg_catalog.now()
    WHERE id = parent_exp.id;

    -- Archive revision row so it is never shown publicly
    UPDATE public.experiences
    SET status = 'archived',
        reviewer_id = auth.uid(),
        updated_at = pg_catalog.now()
    WHERE id = rev.id;

    -- Create deduplicated notification for the author
    INSERT INTO public.experience_notifications (user_id, type, experience_id, message, dedupe_key)
    VALUES (
        parent_exp.author_id,
        'story_approved',
        parent_exp.id,
        'Your revision to "' || pg_catalog.left(rev.title, 80) || '" has been approved and is now live.',
        'rev_approved:' || rev.id::text
    )
    ON CONFLICT (dedupe_key) DO NOTHING;

    RETURN parent_exp.id;
END;
$$;

-- 6F. Trusted Notification Triggers (SECURITY DEFINER, empty search_path)
CREATE OR REPLACE FUNCTION public.notify_on_experience_moderation()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF OLD.status IS DISTINCT FROM NEW.status AND NEW.parent_experience_id IS NULL THEN
        IF NEW.status = 'published' THEN
            INSERT INTO public.experience_notifications (user_id, type, experience_id, message, dedupe_key)
            VALUES (
                NEW.author_id,
                'story_approved',
                NEW.id,
                'Your story "' || pg_catalog.left(NEW.title, 80) || '" has been approved and published!',
                'story_approved:' || NEW.id::text || ':' || COALESCE(NEW.published_at, pg_catalog.now())::text
            )
            ON CONFLICT (dedupe_key) DO NOTHING;
        ELSIF NEW.status = 'rejected' THEN
            INSERT INTO public.experience_notifications (user_id, type, experience_id, message, dedupe_key)
            VALUES (
                NEW.author_id,
                'story_rejected',
                NEW.id,
                'Your story "' || pg_catalog.left(NEW.title, 80) || '" needs changes: ' || pg_catalog.left(COALESCE(NEW.rejection_reason, 'Please review admin feedback.'), 250),
                'story_rejected:' || NEW.id::text || ':' || NEW.updated_at::text
            )
            ON CONFLICT (dedupe_key) DO NOTHING;
        END IF;
    ELSIF OLD.status IS DISTINCT FROM NEW.status AND NEW.parent_experience_id IS NOT NULL AND NEW.status = 'rejected' THEN
        INSERT INTO public.experience_notifications (user_id, type, experience_id, message, dedupe_key)
        VALUES (
            NEW.author_id,
            'story_rejected',
            NEW.parent_experience_id,
            'Your proposed revision to "' || pg_catalog.left(NEW.title, 80) || '" was rejected: ' || pg_catalog.left(COALESCE(NEW.rejection_reason, 'Please review admin feedback.'), 250),
            'rev_rejected:' || NEW.id::text || ':' || NEW.updated_at::text
        )
        ON CONFLICT (dedupe_key) DO NOTHING;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_notify_on_experience_moderation ON public.experiences;
CREATE TRIGGER trg_notify_on_experience_moderation
    AFTER UPDATE OF status ON public.experiences
    FOR EACH ROW
    EXECUTE FUNCTION public.notify_on_experience_moderation();

CREATE OR REPLACE FUNCTION public.notify_on_experience_comment()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    story_author UUID;
    story_title TEXT;
    parent_author UUID;
BEGIN
    SELECT author_id, title INTO story_author, story_title
    FROM public.experiences
    WHERE id = NEW.experience_id;

    IF story_author IS NOT NULL AND story_author <> NEW.user_id THEN
        INSERT INTO public.experience_notifications (user_id, type, experience_id, message, dedupe_key)
        VALUES (
            story_author,
            'new_comment',
            NEW.experience_id,
            'Someone commented on your story "' || pg_catalog.left(story_title, 80) || '".',
            'comment:' || NEW.id::text || ':' || story_author::text
        )
        ON CONFLICT (dedupe_key) DO NOTHING;
    END IF;

    IF NEW.parent_comment_id IS NOT NULL THEN
        SELECT user_id INTO parent_author
        FROM public.experience_comments
        WHERE id = NEW.parent_comment_id;

        IF parent_author IS NOT NULL AND parent_author <> NEW.user_id AND parent_author IS DISTINCT FROM story_author THEN
            INSERT INTO public.experience_notifications (user_id, type, experience_id, message, dedupe_key)
            VALUES (
                parent_author,
                'comment_reply',
                NEW.experience_id,
                'Someone replied to your comment on "' || pg_catalog.left(story_title, 80) || '".',
                'reply:' || NEW.id::text || ':' || parent_author::text
            )
            ON CONFLICT (dedupe_key) DO NOTHING;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_notify_on_experience_comment ON public.experience_comments;
CREATE TRIGGER trg_notify_on_experience_comment
    AFTER INSERT ON public.experience_comments
    FOR EACH ROW
    EXECUTE FUNCTION public.notify_on_experience_comment();

CREATE OR REPLACE FUNCTION public.notify_on_report_reviewed()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF OLD.status = 'open' AND NEW.status IN ('reviewed', 'dismissed', 'action_taken') THEN
        INSERT INTO public.experience_notifications (user_id, type, experience_id, message, dedupe_key)
        VALUES (
            NEW.reporter_id,
            'report_reviewed',
            CASE WHEN NEW.target_type = 'story' THEN NEW.target_id ELSE NULL END,
            'An administrator has reviewed your content report (status: ' || NEW.status || ').',
            'report_reviewed:' || NEW.id::text || ':' || NEW.status
        )
        ON CONFLICT (dedupe_key) DO NOTHING;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_notify_on_report_reviewed ON public.experience_reports;
CREATE TRIGGER trg_notify_on_report_reviewed
    AFTER UPDATE OF status ON public.experience_reports
    FOR EACH ROW
    EXECUTE FUNCTION public.notify_on_report_reviewed();

-- Protect notification identity and all fields other than is_read for non-admins
CREATE OR REPLACE FUNCTION public.guard_notification_update()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    IF current_user IN ('authenticated', 'anon') AND NOT public.is_admin() THEN
        NEW.id := OLD.id;
        NEW.user_id := OLD.user_id;
        NEW.type := OLD.type;
        NEW.experience_id := OLD.experience_id;
        NEW.message := OLD.message;
        NEW.dedupe_key := OLD.dedupe_key;
        NEW.created_at := OLD.created_at;
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_guard_notification_update ON public.experience_notifications;
CREATE TRIGGER trg_guard_notification_update
    BEFORE UPDATE ON public.experience_notifications
    FOR EACH ROW
    EXECUTE FUNCTION public.guard_notification_update();

-- 6G. Strict Function Execution Privileges (Revoke unnecessary EXECUTE from PUBLIC/anon/authenticated)
REVOKE ALL ON FUNCTION public.guard_experience_protected_columns() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.sync_experience_likes_count() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.validate_experience_comment() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.sync_experience_comments_count() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.validate_experience_report_target() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.notify_on_experience_moderation() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.notify_on_experience_comment() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.notify_on_report_reviewed() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.guard_notification_update() FROM PUBLIC, anon, authenticated;

-- Revision approval RPC: only authenticated callers (checked by public.is_admin() inside) and service_role
REVOKE ALL ON FUNCTION public.approve_experience_revision(UUID) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.approve_experience_revision(UUID) TO authenticated, service_role;

-- ==============================================================================
-- 7. LEAST-PRIVILEGE TABLE GRANTS & ROW LEVEL SECURITY (RLS)
-- ==============================================================================

-- Explicit least-privilege table grants
REVOKE ALL ON TABLE public.experiences FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.experiences TO anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.experiences TO authenticated;
GRANT ALL ON TABLE public.experiences TO service_role;

REVOKE ALL ON TABLE public.experience_likes FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.experience_likes TO anon;
GRANT SELECT, INSERT, DELETE ON TABLE public.experience_likes TO authenticated;
GRANT ALL ON TABLE public.experience_likes TO service_role;

REVOKE ALL ON TABLE public.experience_comments FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.experience_comments TO anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.experience_comments TO authenticated;
GRANT ALL ON TABLE public.experience_comments TO service_role;

REVOKE ALL ON TABLE public.experience_reports FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.experience_reports TO authenticated;
GRANT ALL ON TABLE public.experience_reports TO service_role;

REVOKE ALL ON TABLE public.experience_notifications FROM PUBLIC, anon, authenticated;
GRANT SELECT, UPDATE (is_read) ON TABLE public.experience_notifications TO authenticated;
GRANT ALL ON TABLE public.experience_notifications TO service_role;

-- Enable RLS on all 5 new tables
ALTER TABLE public.experiences ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.experience_likes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.experience_comments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.experience_reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.experience_notifications ENABLE ROW LEVEL SECURITY;

-- --- 7A. public.experiences ---
DROP POLICY IF EXISTS "Public can read published experiences" ON public.experiences;
CREATE POLICY "Public can read published experiences"
    ON public.experiences FOR SELECT
    USING (
        (status = 'published' AND parent_experience_id IS NULL)
        OR auth.uid() = author_id
        OR public.is_admin()
    );

DROP POLICY IF EXISTS "Authenticated users can submit own drafts or pending stories" ON public.experiences;
CREATE POLICY "Authenticated users can submit own drafts or pending stories"
    ON public.experiences FOR INSERT
    TO authenticated
    WITH CHECK (
        auth.uid() = author_id
        AND status IN ('draft', 'pending_review')
    );

DROP POLICY IF EXISTS "Authors can update own drafts or rejected stories" ON public.experiences;
CREATE POLICY "Authors can update own drafts or rejected stories"
    ON public.experiences FOR UPDATE
    TO authenticated
    USING (
        (auth.uid() = author_id AND status IN ('draft', 'rejected'))
        OR public.is_admin()
    )
    WITH CHECK (
        (auth.uid() = author_id AND status IN ('draft', 'pending_review'))
        OR public.is_admin()
    );

DROP POLICY IF EXISTS "Authors can delete own drafts; admins can delete any" ON public.experiences;
CREATE POLICY "Authors can delete own drafts; admins can delete any"
    ON public.experiences FOR DELETE
    TO authenticated
    USING (
        (auth.uid() = author_id AND status = 'draft')
        OR public.is_admin()
    );

-- --- 7B. public.experience_likes ---
DROP POLICY IF EXISTS "Public can view likes on published experiences" ON public.experience_likes;
CREATE POLICY "Public can view likes on published experiences"
    ON public.experience_likes FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.experiences e
            WHERE e.id = experience_likes.experience_id
              AND e.status = 'published'
              AND e.parent_experience_id IS NULL
        )
        OR public.is_admin()
    );

DROP POLICY IF EXISTS "Authenticated users can like published experiences" ON public.experience_likes;
CREATE POLICY "Authenticated users can like published experiences"
    ON public.experience_likes FOR INSERT
    TO authenticated
    WITH CHECK (
        auth.uid() = user_id
        AND EXISTS (
            SELECT 1 FROM public.experiences e
            WHERE e.id = experience_likes.experience_id
              AND e.status = 'published'
              AND e.parent_experience_id IS NULL
        )
    );

DROP POLICY IF EXISTS "Users can remove own likes" ON public.experience_likes;
CREATE POLICY "Users can remove own likes"
    ON public.experience_likes FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

-- --- 7C. public.experience_comments ---
DROP POLICY IF EXISTS "Public can read comments on published experiences" ON public.experience_comments;
CREATE POLICY "Public can read comments on published experiences"
    ON public.experience_comments FOR SELECT
    USING (
        EXISTS (
            SELECT 1 FROM public.experiences e
            WHERE e.id = experience_comments.experience_id
              AND e.status = 'published'
              AND e.parent_experience_id IS NULL
        )
        OR public.is_admin()
    );

DROP POLICY IF EXISTS "Authenticated users can comment on published experiences" ON public.experience_comments;
CREATE POLICY "Authenticated users can comment on published experiences"
    ON public.experience_comments FOR INSERT
    TO authenticated
    WITH CHECK (
        auth.uid() = user_id
        AND EXISTS (
            SELECT 1 FROM public.experiences e
            WHERE e.id = experience_comments.experience_id
              AND e.status = 'published'
              AND e.parent_experience_id IS NULL
        )
    );

DROP POLICY IF EXISTS "Users can update own experience comments" ON public.experience_comments;
CREATE POLICY "Users can update own experience comments"
    ON public.experience_comments FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Users can delete own experience comments or admins moderate" ON public.experience_comments;
CREATE POLICY "Users can delete own experience comments or admins moderate"
    ON public.experience_comments FOR DELETE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

-- --- 7D. public.experience_reports ---
DROP POLICY IF EXISTS "Reporters view own reports; admins view all" ON public.experience_reports;
CREATE POLICY "Reporters view own reports; admins view all"
    ON public.experience_reports FOR SELECT
    TO authenticated
    USING (auth.uid() = reporter_id OR public.is_admin());

DROP POLICY IF EXISTS "Authenticated users can submit reports" ON public.experience_reports;
CREATE POLICY "Authenticated users can submit reports"
    ON public.experience_reports FOR INSERT
    TO authenticated
    WITH CHECK (
        auth.uid() = reporter_id
        AND status = 'open'
        AND reviewed_by IS NULL
        AND reviewed_at IS NULL
    );

DROP POLICY IF EXISTS "Only admins can update reports" ON public.experience_reports;
CREATE POLICY "Only admins can update reports"
    ON public.experience_reports FOR UPDATE
    TO authenticated
    USING (public.is_admin())
    WITH CHECK (public.is_admin());

-- --- 7E. public.experience_notifications ---
DROP POLICY IF EXISTS "Users can read own notifications" ON public.experience_notifications;
CREATE POLICY "Users can read own notifications"
    ON public.experience_notifications FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin());

DROP POLICY IF EXISTS "Users can mark own notifications read" ON public.experience_notifications;
CREATE POLICY "Users can mark own notifications read"
    ON public.experience_notifications FOR UPDATE
    TO authenticated
    USING (auth.uid() = user_id OR public.is_admin())
    WITH CHECK (auth.uid() = user_id OR public.is_admin());

-- ==============================================================================
-- 8. SUPABASE STORAGE BUCKET: experience-images
--    Idempotent without altering existing bucket settings (ON CONFLICT DO NOTHING).
--    Preserves existing 'avatars' bucket and its policies untouched.
-- ==============================================================================
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'experience-images',
    'experience-images',
    true,
    5242880, -- 5 MB
    ARRAY['image/jpeg', 'image/png', 'image/webp']
)
ON CONFLICT (id) DO NOTHING;

DROP POLICY IF EXISTS "Experience images are publicly viewable" ON storage.objects;
CREATE POLICY "Experience images are publicly viewable"
    ON storage.objects FOR SELECT
    USING (bucket_id = 'experience-images');

DROP POLICY IF EXISTS "Users can upload own experience images" ON storage.objects;
CREATE POLICY "Users can upload own experience images"
    ON storage.objects FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'experience-images'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "Users can update own experience images" ON storage.objects;
CREATE POLICY "Users can update own experience images"
    ON storage.objects FOR UPDATE
    TO authenticated
    USING (
        bucket_id = 'experience-images'
        AND (storage.foldername(name))[1] = auth.uid()::text
    )
    WITH CHECK (
        bucket_id = 'experience-images'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

DROP POLICY IF EXISTS "Users can delete own experience images" ON storage.objects;
CREATE POLICY "Users can delete own experience images"
    ON storage.objects FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'experience-images'
        AND (storage.foldername(name))[1] = auth.uid()::text
    );

-- ==============================================================================
-- SAFE ROLLBACK SCRIPT (NO CASCADE — STRICT REVERSE DEPENDENCY ORDER)
-- Run ONLY manually if you want to remove Migration 007 completely.
-- ==============================================================================
-- -- Step 1: Empty any files inside bucket 'experience-images' via Supabase Storage UI first.
--
-- -- Step 2: Drop Storage policies & bucket for Migration 007 only
-- DROP POLICY IF EXISTS "Experience images are publicly viewable" ON storage.objects;
-- DROP POLICY IF EXISTS "Users can upload own experience images" ON storage.objects;
-- DROP POLICY IF EXISTS "Users can update own experience images" ON storage.objects;
-- DROP POLICY IF EXISTS "Users can delete own experience images" ON storage.objects;
-- DELETE FROM storage.buckets WHERE id = 'experience-images';
--
-- -- Step 3: Drop triggers introduced by Migration 007
-- DROP TRIGGER IF EXISTS trg_guard_notification_update ON public.experience_notifications;
-- DROP TRIGGER IF EXISTS trg_notify_on_report_reviewed ON public.experience_reports;
-- DROP TRIGGER IF EXISTS trg_validate_experience_report_target ON public.experience_reports;
-- DROP TRIGGER IF EXISTS trg_notify_on_experience_comment ON public.experience_comments;
-- DROP TRIGGER IF EXISTS trg_sync_experience_comments_count ON public.experience_comments;
-- DROP TRIGGER IF EXISTS trg_validate_experience_comment ON public.experience_comments;
-- DROP TRIGGER IF EXISTS trg_sync_experience_likes_count ON public.experience_likes;
-- DROP TRIGGER IF EXISTS trg_notify_on_experience_moderation ON public.experiences;
-- DROP TRIGGER IF EXISTS trg_guard_experience_protected_columns ON public.experiences;
--
-- -- Step 4: Drop RPC function
-- DROP FUNCTION IF EXISTS public.approve_experience_revision(UUID);
--
-- -- Step 5: Drop tables in reverse foreign-key dependency order (NO CASCADE)
-- DROP TABLE IF EXISTS public.experience_notifications;
-- DROP TABLE IF EXISTS public.experience_reports;
-- DROP TABLE IF EXISTS public.experience_comments;
-- DROP TABLE IF EXISTS public.experience_likes;
-- DROP TABLE IF EXISTS public.experiences;
--
-- -- Step 6: Drop trigger functions introduced by Migration 007
-- DROP FUNCTION IF EXISTS public.guard_notification_update();
-- DROP FUNCTION IF EXISTS public.notify_on_report_reviewed();
-- DROP FUNCTION IF EXISTS public.validate_experience_report_target();
-- DROP FUNCTION IF EXISTS public.notify_on_experience_comment();
-- DROP FUNCTION IF EXISTS public.sync_experience_comments_count();
-- DROP FUNCTION IF EXISTS public.validate_experience_comment();
-- DROP FUNCTION IF EXISTS public.sync_experience_likes_count();
-- DROP FUNCTION IF EXISTS public.notify_on_experience_moderation();
-- DROP FUNCTION IF EXISTS public.guard_experience_protected_columns();
