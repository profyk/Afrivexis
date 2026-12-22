-- Investors look for property and financial services by name, so both stand on their own instead of under another sector.
update app.sectors set parent_id = null, name = 'Property and real estate', featured = true, sort = 90 where code = 'property';
update app.sectors set parent_id = null, sort = 91 where code = 'finance_services';
