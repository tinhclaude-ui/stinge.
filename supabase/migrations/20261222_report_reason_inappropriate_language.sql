-- Adds "Inappropriate language" as a report reason.
-- NOT applied yet: the backend is on hold. Run this once in the Supabase SQL
-- editor (or ask Claude to apply it) before switching live mode back on.
alter table public.reports drop constraint if exists reports_reason_check;
alter table public.reports add constraint reports_reason_check
  check (reason in ('fake_profile','false_information','harassment','inappropriate_language','scam','spam','other'));
