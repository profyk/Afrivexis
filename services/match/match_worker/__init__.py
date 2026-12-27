"""The feed worker: decides which posts fit which person, with our own rules and no outside service.

It is a program of its own. It shares nothing with the backend except the database, see supabase/migrations/20261224000320_feed_personal.sql:

  the backend writes   feed_signals (what someone did), feed_queue (who needs a list), feed_shown (what was on the page)
  the worker writes    feed_index (what each post is about), feed_tastes (what someone likes), feed_crowds, feed_ready (the list), feed_notices

If it stops, nothing breaks: the backend shows the newest posts first."""
