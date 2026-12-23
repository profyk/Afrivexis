-- How many YouTube and Vimeo links one merchant may show. It counts once paid plans are on sale; until then everyone may add as many as fit. Staff change the numbers under Plans and prices.
insert into app.plan_entitlements (plan_code, key, value, label) values
  ('business_free', 'video_links', 1, 'Video links'), ('professional', 'video_links', 5, 'Video links'), ('business', 'video_links', 15, 'Video links'),
  ('corporate', 'video_links', 50, 'Video links'), ('institution', 'video_links', 50, 'Video links'), ('international', 'video_links', 5, 'Video links');
