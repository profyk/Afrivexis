-- Local first: a need is met in its own country, then in Africa, and then by checked sellers from abroad. How near a seller is never changes how well it fits; it only decides who is shown first.

alter table app.business_needs add column look text not null default 'abroad' check (look in ('country','africa','abroad')); -- how far to look. "abroad" still means Africa first
alter table app.match_offers add column international boolean not null default false;
alter table app.business_matches add column near text not null default 'africa' check (near in ('country','africa','abroad'));

update app.match_offers m set international = o.international from app.organisations o where o.id = m.organisation_id and o.international;
update app.business_matches m set near = case when s.international then 'abroad' when s.country_code = n.country_code then 'country' else 'africa' end
  from app.business_needs n, app.organisations s where n.id = m.need_id and s.id = m.seller_org;

-- Finds quickly whether somebody in Africa already fits a need well.
create index business_matches_near on app.business_matches (need_id) where state = 'open' and closeness = 'close' and near <> 'abroad';
