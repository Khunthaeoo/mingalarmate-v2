-- ==============================================================================
-- Migration 003: Non-Destructive Starter Seed Data for Events & Forum
-- Project: MingalarMate (Existing Supabase Cloud Database)
-- Safe & Idempotent: Only inserts starter rows if the target table is empty.
-- Never deletes, overwrites, or duplicates existing records.
-- ==============================================================================

DO $$
BEGIN
    -- Seed baseline campus events ONLY if public.events is currently empty
    IF NOT EXISTS (SELECT 1 FROM public.events LIMIT 1) THEN
        INSERT INTO public.events (title, description, location, event_date, organizer, category, capacity, registered_count)
        VALUES
            (
                'Myanmar Traditional Thingyan & Water Festival Gathering',
                'Celebrate the new year with international and local students! Includes traditional Myanmar snacks, cultural performances, and networking.',
                'NCNU Student Activity Center Plaza, Puli',
                now() + interval '14 days',
                'NCNU Myanmar Student Association',
                'cultural',
                80,
                34
            ),
            (
                'Foreign Student Work Permit & Employment Law Workshop',
                'Detailed seminar explaining Ministry of Labor student work permits, hour limitations, ARC extensions, and post-graduation contact point scoring system.',
                'International Conference Hall B1, NCNU',
                now() + interval '7 days',
                'Office of International Affairs (OIA)',
                'career',
                100,
                68
            ),
            (
                'TOCFL Chinese Language Exam Study Group & Practice',
                'Free weekly peer study session for students preparing for TOCFL Band B (Level 3 & 4) certification required for graduation and scholarships.',
                'Campus Library 3F Discussion Room 4',
                now() + interval '3 days',
                'MingalarMate Peer Mentors',
                'academic',
                30,
                18
            );
    END IF;

    -- Seed baseline forum discussions ONLY if public.forum_posts is currently empty
    IF NOT EXISTS (SELECT 1 FROM public.forum_posts LIMIT 1) THEN
        INSERT INTO public.forum_posts (author_name, category, title, content, language, likes_count)
        VALUES
            (
                'Kyaw Swar (NCNU Senior)',
                'academics',
                'Tips for applying for the Taiwan MOE Scholarship renewal at NCNU',
                'Make sure to submit your official semester transcripts before the July 15 deadline to the OIA. You need a GPA of at least 80 or ranking in top 30% of your class. Let me know if you need help preparing your recommendation letters!',
                'en',
                12
            ),
            (
                'Htet Htet',
                'life',
                'Where to find authentic Myanmar tea leaf (Laphet) in Taichung & Puli?',
                'Mingalarba everyone! Does anyone know Asian grocery stores near Puli or Taichung train station that carry fresh laphet and fried beans? Craving tea leaf salad before midterm exams!',
                'en',
                9
            ),
            (
                'Thura Aung',
                'jobs',
                'EZ Work Taiwan portal permit approval timeframe update',
                'Applied last Tuesday via the online EZ Work Taiwan system. OIA approved in 2 days and the Ministry of Labor issued the electronic permit in 5 working days. Make sure your postal fee slip is scanned clearly.',
                'en',
                15
            );
    END IF;
END $$;
