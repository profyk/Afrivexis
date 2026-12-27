-- The charts of the admin panel, and four roles for work that had no role of its own.
insert into app.permissions (code, scope, description, regional, owner_only, area) values
  ('insights.read','staff','See every chart about members, listings and the help desk. No names and no money', true, false, 'team')
on conflict (code) do nothing;
insert into app.roles (code, scope, name, description, sort, needs_office) values
  ('data_analyst','staff','Data analyst','Reads the charts and reports. Sees no names, contact details or money',27,false),
  ('verification_officer','staff','Verification officer','Checks companies and their papers against official registers, and nothing else',28,false),
  ('fraud_officer','staff','Fraud and safety officer','Follows up reports of scams, reads cases and suspends accounts with a reason',29,false),
  ('learning_manager','staff','Learning manager','Writes lessons and guides, and records what members reach with them',30,false)
on conflict (code) do nothing;
insert into app.role_permissions (role_code, permission_code)
select r, p from (values
  ('chief_executive', array['insights.read']), ('operations_manager', array['insights.read']),
  ('data_analyst', array['workforce.read','dashboard.read','insights.read']),
  ('verification_officer', array['workforce.read','dashboard.read','orgs.find','verify.decide']),
  ('fraud_officer', array['workforce.read','dashboard.read','orgs.find','users.find','reports.handle','cases.read','suspend']),
  ('learning_manager', array['workforce.read','dashboard.read','content.edit','impact.record'])) x(r, ps), unnest(ps) p
on conflict do nothing;
