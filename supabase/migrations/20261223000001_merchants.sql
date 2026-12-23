-- Everyone who posts has a merchant account. It is an organisation, and it can now belong to one person who trades alone.
alter table app.organisations drop constraint organisations_kind_check;
alter table app.organisations add constraint organisations_kind_check check (kind in ('individual','informal','registered','institution'));
-- One person may later register a business. The API never lets this turn into an institution.
grant update (kind) on app.organisations to app_user;
-- A merchant may post its own offer, which has no notice elsewhere to link to. Its page here is then the source.
alter table app.opportunities add column own_offer boolean not null default false;
alter table app.opportunities add constraint own_offer_has_a_merchant check (not own_offer or submitted_by_org is not null);
create index if not exists opp_by_merchant on app.opportunities (submitted_by_org, created_at desc) where submitted_by_org is not null;
create index if not exists events_by_merchant on app.events (organisation_id) where organisation_id is not null;
