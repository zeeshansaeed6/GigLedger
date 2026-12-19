-- Contract with portal (Mayank). Add columns freely; rename/remove only after telling him.
-- TODO: apply via a Prisma migration once the first migration exists.
CREATE VIEW public.v_earnings_confirmed AS
  SELECT id, user_id, platform, period_type, date_from, date_to, amount_inr,
         trips, online_hours, incentives_inr
  FROM public.earnings WHERE confirmed_at IS NOT NULL;

CREATE VIEW public.v_expenses AS
  SELECT id, user_id, category, amount_inr, spent_on
  FROM public.expenses;

CREATE VIEW public.v_pool_contributors AS
  SELECT e.user_id, e.platform, u.area_code, e.date_from, e.amount_inr, e.online_hours
  FROM public.earnings e JOIN public.users u ON u.id = e.user_id
  WHERE u.pool_opt_in AND u.deleted_at IS NULL AND e.confirmed_at IS NOT NULL;
