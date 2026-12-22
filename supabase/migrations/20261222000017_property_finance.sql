-- Investors look for property and financial services by name, so both stand on their own instead of under another sector.
update app.sectors set parent_id = null, name = 'Property and real estate', featured = true, sort = 90 where code = 'property';
update app.sectors set parent_id = null, sort = 91 where code = 'finance_services';

-- The home page names everyone Afrivexis serves. Staff can change this list in the admin panel.
do $$
declare v jsonb := '[
  {"url":"/start","title":"Starting from nothing","text":"Short lessons on money, papers and your first business."},
  {"url":"/youth","title":"Young people","text":"Bursaries, learnerships, first jobs and first businesses."},
  {"url":"/opportunities","title":"Small businesses","text":"Find work you qualify for and get ready to bid."},
  {"url":"/companies","title":"Buyers","text":"Compare suppliers and ask several for quotations at once."},
  {"url":"/investment","title":"Investors and incubators","text":"Run your own page and meet checked businesses."},
  {"url":"/governments","title":"Governments and institutions","text":"Help your official notices reach more people."}]';
begin
  update app.site_fields set value = v where key = 'home.audiences';
  update app.site_changes set value = v where key = 'home.audiences';
end $$;
