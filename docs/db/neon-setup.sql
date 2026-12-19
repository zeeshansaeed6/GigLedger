-- Run as the project owner role on Neon branch "dev", then again on "main" before production.
CREATE ROLE ai_svc LOGIN PASSWORD '<generate-a-long-random-password>';
CREATE ROLE portal_svc LOGIN PASSWORD '<generate-a-long-random-password>';

CREATE SCHEMA IF NOT EXISTS ai;
CREATE SCHEMA IF NOT EXISTS portal;
GRANT ALL ON SCHEMA ai TO ai_svc;
GRANT ALL ON SCHEMA portal TO portal_svc;
ALTER ROLE ai_svc SET search_path = ai;
ALTER ROLE portal_svc SET search_path = portal, public;
GRANT USAGE ON SCHEMA public TO portal_svc;

-- After the first Prisma migration creates the views:
GRANT SELECT ON public.v_earnings_confirmed, public.v_expenses,
                public.v_pool_contributors TO portal_svc;
