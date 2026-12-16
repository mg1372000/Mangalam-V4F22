-- F20: per user, the processes (and Column / Flaker) the user may only look at (comma list, subset of the access list)
ALTER TABLE app_users ADD COLUMN IF NOT EXISTS view_only TEXT NOT NULL DEFAULT '';
