-- Every industry that builds an economy, in one structure. An industry is a row in app.sectors, so staff add one in the admin panel and it gets the same page as every other: companies, products, open work,
-- funding, investors, what Africa needs, the law, the frauds, and the industries it depends on. The list was compared with the United Nations industry list (ISIC), so nothing big is missing.
alter table app.sectors
  add column area text not null default 'services' check (area in ('land','build','make','move','people','services')),
  add column caution text check (length(caution) <= 800),                 -- shown at the top of the industry's page, and on its products
  add column check_first boolean not null default false,                  -- a person looks at every product and service in this industry before anyone sees it
  add column check_guide text check (length(check_guide) <= 1000);        -- what that person has to look for

-- What people should know about an industry. Every row names its source and the day a person must read it again; after that day it is hidden, never shown as current.
create table app.sector_facts (
  id uuid primary key default gen_random_uuid(), sector_id uuid not null references app.sectors on delete cascade, code text not null unique check (code ~ '^[a-z][a-z0-9_]{2,60}$'),
  kind text not null check (kind in ('need','trade','law','fraud')), country_code char(2) check (country_code ~ '^[A-Z]{2}$'),   -- empty means all of Africa
  title text not null, body text not null, source_name text not null, source_url text not null check (source_url ~ '^https?://'),
  checked_on date not null, check_again_on date not null, sort int not null default 100, active boolean not null default true,
  updated_by uuid references app.users, updated_at timestamptz not null default now(), check (check_again_on > checked_on)
);
create index sector_facts_of on app.sector_facts (sector_id, kind) where active;
-- Which industry needs which. Read both ways: a farm needs water, so the water page says that farms are customers.
create table app.sector_links (
  sector_id uuid not null references app.sectors on delete cascade, needs_id uuid not null references app.sectors on delete cascade, why text not null check (length(why) between 5 and 200),
  sort int not null default 100, primary key (sector_id, needs_id), check (sector_id <> needs_id)
);
create index sector_links_back on app.sector_links (needs_id);
-- Doors from an industry to a part of Afrivexis made for it, such as finding a truck. A door is shown only while its feature is on.
create table app.sector_tools (
  id uuid primary key default gen_random_uuid(), sector_id uuid not null references app.sectors on delete cascade, label text not null, text text not null, path text not null check (path ~ '^/[a-z0-9/?&=_.-]*$'),
  feature text references app.feature_flags, sort int not null default 100, unique (sector_id, path)
);
do $$ declare n text; begin foreach n in array array['sector_facts','sector_links','sector_tools'] loop
  execute format('alter table app.%I enable row level security', n); execute format('create policy everyone_reads on app.%I for select to app_user using (true)', n); execute format('revoke insert, update, delete on app.%I from app_user', n); end loop; end $$;

-- ---------- A person looks first ----------
-- An offer counts for its own industry and for every industry its company chose, so choosing another industry for one product does not skip the check.
create function app.looked_at_first(org uuid, sector uuid) returns boolean language sql stable security definer set search_path = app, pg_temp as $$
  select exists (select 1 from sectors s left join sectors p on p.id = s.parent_id where (s.check_first or p.check_first) and (s.id = sector or s.id in (select sector_id from company_sectors where organisation_id = org))) $$;
revoke execute on function app.looked_at_first(uuid, uuid) from public;
grant execute on function app.looked_at_first(uuid, uuid) to app_user;
create or replace function app.review_products() returns trigger language plpgsql set search_path = app, pg_temp as $$
begin
  new.updated_at := now();
  if current_user = 'app_user' then
    new.review_status := case when (select international from organisations where id = new.organisation_id) or app.looked_at_first(new.organisation_id, new.sector_id) then 'waiting' else 'not_needed' end;
    new.review_note := null; new.reviewed_by := null; new.reviewed_at := null;
  end if;
  return new;
end $$;
-- Offers that were public without a look are held back when their company, or the whole industry, starts to need one. Approved offers stay.
create function app.hold_offers(org uuid default null) returns int language plpgsql security definer set search_path = app, pg_temp as $$
declare n int; begin
  update company_offerings f set review_status = 'waiting' where f.review_status = 'not_needed' and (org is null or f.organisation_id = org) and app.looked_at_first(f.organisation_id, f.sector_id);
  get diagnostics n = row_count; return n;
end $$;
revoke execute on function app.hold_offers(uuid) from public;
create function app.company_joins_sector() returns trigger language plpgsql security definer set search_path = app, pg_temp as $$
begin perform app.hold_offers(new.organisation_id); return null; end $$;
revoke execute on function app.company_joins_sector() from public;
create trigger hold_offers after insert on app.company_sectors for each row execute function app.company_joins_sector();

-- ---------- Numbers a buyer can look up ----------
alter table app.sector_fields add column register_name text, add column register_url text check (register_url ~ '^https?://'), add constraint both_or_none check ((register_name is null) = (register_url is null));

insert into app.feature_flags (key, enabled, description, area) values
  ('industry_guides', true, 'What each industry needs, its laws, its frauds and the industries it depends on, on the industry pages', 'Companies');

-- ---------- The industries ----------
update app.sectors set name = 'Infrastructure and construction', isic = 'F' where code = 'construction';
update app.sectors set name = 'Electricity and energy', isic = 'D', keywords = array['electric','solar','generator','power station','transformer','boiler','diesel','cable']::text[] where code = 'energy';
update app.sectors set name = 'Technology and telecoms' where code = 'ict';
update app.sectors set name = 'Health and medicine' where code = 'health';
update app.sectors set name = 'Property and housing', isic = 'L' where code = 'property';
update app.sectors set name = 'Finance and insurance', isic = 'K' where code = 'finance_services';
update app.sectors set isic = 'M,N' where code = 'professional';
update app.sectors set name = 'Food and drink' where code = 'agro_processing';
update app.sectors set isic = 'A01' where code = 'agriculture';
update app.sectors set name = 'Tourism and hospitality', isic = 'I,N79' where code = 'tourism';
update app.sectors set isic = 'G46,G47' where code = 'retail';
update app.sectors set parent_id = null, name = 'Water and sanitation', isic = 'E36,E37', keywords = array['water','sewer','sanitation','toilet','borehole','pump station','reservoir','wastewater','pipeline']::text[] where code = 'water';
update app.sectors set parent_id = null, name = 'Creative industries', isic = 'J58,J59,J60,R', keywords = array['film','music','broadcast','design services','advertising','craft','theatre','photograph','video production']::text[] where code = 'media';
insert into app.sectors (code, name, isic, keywords, sort) values
  ('fishing', 'Fishing and the ocean', 'A03', array['fishing','fishery','aquaculture','fish farm','seafood','marine resources']::text[], 0),
  ('forestry', 'Forestry and timber', 'A02', array['forest','timber','sawmill','plantation','tree felling','invasive plants']::text[], 0),
  ('waste', 'Waste and recycling', 'E38,E39', array['refuse','waste collection','waste removal','recycling','landfill','skip bins','scrap metal']::text[], 0),
  ('vehicles', 'Vehicles and repairs', 'G45', array['motor vehicle','vehicle repair','vehicle maintenance','tyres','panel beating','spare parts','bakkie']::text[], 0),
  ('personal', 'Beauty, repairs and home services', 'S,T', array['laundry','hairdress','beauty','appliance repair','funeral','upholstery']::text[], 0);
insert into app.sectors (code, name, parent_id, isic, keywords, sort) select x.code, x.name, p.id, x.isic, x.words::text[], x.sort from (values
  ('water', 'water_treatment', 'Clean water and treatment', 'E36', '{}', 0), ('water', 'sanitation', 'Toilets, sewers and drains', 'E37', '{}', 1), ('water', 'boreholes', 'Boreholes, pumps and irrigation', 'F43', '{}', 2),
  ('waste', 'waste_collection', 'Collection and cleaning up', 'E38', '{}', 0), ('waste', 'recycling', 'Recycling and reuse', 'E38', '{}', 1),
  ('logistics', 'aviation', 'Aviation and air cargo', 'H51', '{aircraft,airport,aviation,air charter,air cargo}', 3), ('logistics', 'maritime', 'Shipping and ports', 'H50', '{shipping,harbour,port services,vessel,dredging}', 4), ('logistics', 'courier', 'Courier and post', 'H53', '{}', 5),
  ('health', 'medicines', 'Medicines and pharmacies', 'C21,G47', '{}', 2), ('health', 'care', 'Care for children, older and disabled people', 'Q87,Q88', '{}', 3),
  ('ict', 'telecoms', 'Telecoms and internet', 'J61', '{}', 3),
  ('manufacturing', 'building_materials', 'Building materials', 'C23', '{}', 3), ('manufacturing', 'furniture', 'Furniture and wood products', 'C16,C31', '{}', 4), ('manufacturing', 'machines', 'Machines and electronics', 'C26,C27,C28', '{}', 5),
  ('vehicles', 'vehicle_sales', 'Vehicle sales', 'G45', '{}', 0), ('vehicles', 'vehicle_repair', 'Repairs, parts and tyres', 'G45', '{}', 1),
  ('media', 'film_music', 'Film, music and broadcasting', 'J59,J60', '{}', 0), ('media', 'fashion_craft', 'Fashion design and crafts', 'R90', '{}', 1), ('media', 'sport', 'Sport and recreation', 'R93', '{}', 2),
  ('professional', 'staffing', 'Recruitment and staffing', 'N78', '{}', 3), ('professional', 'hire', 'Equipment hire', 'N77', '{}', 4),
  ('fishing', 'fish_farming', 'Fish farming', 'A03', '{}', 0), ('fishing', 'fish_catch', 'Catching and processing fish', 'A03,C10', '{}', 1)
) x(parent, code, name, isic, words, sort) join app.sectors p on p.code = x.parent;

update app.sectors s set area = x.a, sort = x.n, featured = x.f, intro = coalesce(x.t, s.intro) from (values
  ('agriculture','land',0,true,null), ('fishing','land',1,false,'Find fish farmers, boats and processors, and the buyers, tenders and funding open to them.'), ('forestry','land',2,false,'Find growers, sawmills and timber suppliers, and open forestry work.'),
  ('construction','build',10,true,'Roads, bridges, schools, clinics and homes. Find contractors by grade and region, suppliers of materials, and open building work.'),
  ('water','build',11,true,'Clean water and safe toilets for every home, school and clinic. Find suppliers, drillers and plumbers, and open water tenders.'),
  ('energy','build',12,true,'Find solar, electrical and power companies, and open energy tenders.'),
  ('waste','build',13,false,'Find collectors, recyclers and buyers of recovered material, and open cleaning and waste work.'), ('property','build',14,true,'Find land, buildings and homes for business, and the people licensed to sell and manage them.'),
  ('manufacturing','make',20,true,null), ('mining','make',21,true,null), ('oil_gas','make',22,true,null),
  ('logistics','move',30,true,null), ('retail','move',31,false,'Find wholesalers, shops and distributors, and the makers who want to supply them.'), ('vehicles','move',32,false,'Find vehicles, parts, tyres and workshops for your business.'),
  ('health','people',40,true,'Find suppliers of equipment, clinics and care, and open health tenders. Medicine is never sold here.'), ('education','people',41,false,'Find trainers, schools and suppliers of learning materials, and open training work.'),
  ('ict','services',50,true,null), ('finance_services','services',51,false,'Find banks, insurers and advisers who hold a licence, and learn how to check one.'), ('professional','services',52,false,'Find engineers, accountants, lawyers, guards, cleaners and other people a business needs.'),
  ('tourism','services',53,false,'Find places to stay, guides, caterers and event companies, and open hospitality work.'), ('media','services',54,false,'Find film makers, musicians, designers and crafters, and the work and funding open to them.'),
  ('personal','services',55,false,'Find salons, repairers, laundries and other services close to home.')) x(c, a, n, f, t) where s.code = x.c;
update app.sectors c set area = p.area from app.sectors p where p.id = c.parent_id;
update app.sectors set featured = true where code in ('aviation', 'maritime');   -- parts of logistics, but large enough to stand on their own card
update app.sectors s set intro = x.t from (values
  ('aviation','Airlines, air cargo, airports, aircraft repair and drones. Find companies and open work, and what the law asks before anyone flies for money.'),
  ('maritime','Ships, harbours, boat building and sea cargo. Find companies and open work around African ports.'),
  ('textiles','From cotton and leather to finished clothes. Find mills, factories and designers, and buyers of uniforms and garments.'),
  ('agro_processing','Millers, bakers, bottlers and packers. Find makers of food and drink, and the farms and shops around them.'),
  ('telecoms','Network builders, internet providers and equipment suppliers, and open network work.'),
  ('medicines','Licensed makers, wholesalers and pharmacies. You can find the company here, and never the medicine itself.')) x(c, t) where s.code = x.c;

update app.sectors s set check_first = true, caution = x.c, check_guide = x.g from (values
  ('health', 'Medicine is never sold on Afrivexis. Get it from a licensed pharmacy, clinic or doctor. A person at Afrivexis looks at every health product and service here before it is shown, but only the regulator can say that a product is safe.',
   'Refuse every medicine, vaccine, injection, supplement that promises a cure, and anything that needs a prescription. For a medical device, find the company on the SAHPRA list of licensed establishments, unless SAHPRA exempts that device. For a clinic or a health worker, look up the registration with its council. When you are not sure, send it back and ask for the licence.'),
  ('finance_services', 'A lender may never ask for a fee before it pays out a loan. Look up the licence of every financial company on the official register, and call the number you find there. Afrivexis never recommends a loan, insurance or an investment.',
   'Look up the company on the FSCA list, or on the NCR list for loans. Compare the name, the number and the contact details, because fraudsters copy real numbers. Refuse promised returns, fees before a loan, and anything that asks for a PIN or a password.')) x(s, c, g) where s.code = x.s;
select app.hold_offers();

-- ---------- Details buyers ask for, and where to look them up ----------
update app.sector_fields set register_name = 'CIDB register of contractors', register_url = 'https://portal.cidb.org.za/RegisterOfContractors/' where key = 'cidb_grade';
insert into app.sector_fields (sector_id, key, label, help, kind, unit, options, filterable, register_name, register_url, sort)
select s.id, x.key, x.label, x.help, x.kind, x.unit, x.options::text[], x.f, x.rn, x.ru, x.sort from (values
  ('construction','cidb_number','CIDB number','South Africa only. Needed for public building work','text',null,'{}',false,'CIDB register of contractors','https://portal.cidb.org.za/RegisterOfContractors/',1),
  ('construction','nhbrc_number','NHBRC number','South Africa only. For builders of homes','text',null,'{}',false,'NHBRC builder check','https://www.eservices.nhbrc.org.za/Home/CertificateVerication',2),
  ('construction','work_types','What you build',null,'many',null,'{Bridges,Buildings,Drains,Electrical,Homes,Plumbing,Railways,Roads,Roofing,Water works}',true,null,null,3),
  ('water','water_work','What you do',null,'many',null,'{Borehole drilling,Laboratory tests,Meters,Pipes and fittings,Plumbing,Pumps,Rainwater tanks,Sewers,Toilets,Water delivery,Water treatment}',true,null,null,0),
  ('water','people_served','People served by your largest project',null,'number','people','{}',true,null,null,1),
  ('waste','waste_types','What you take',null,'many',null,'{Builders’ rubble,Electronics,Food and garden waste,General waste,Glass,Hazardous waste,Metal,Paper,Plastic,Tyres}',true,null,null,0),
  ('waste','waste_licence','Waste licence or registration number','When your work needs one','text',null,'{}',false,null,null,1),
  ('energy','energy_work','What you do',null,'many',null,'{Batteries,Biogas,Electrical work,Generators,Hydro,Mini-grids,Power lines,Solar,Wind}',true,null,null,0),
  ('energy','electrical_registration','Electrical contractor registration number','South Africa only. Issued by the Department of Employment and Labour','text',null,'{}',false,null,null,1),
  ('health','health_work','What you do',null,'many',null,'{Ambulance,Care at home,Clinic,Equipment repair,Hospital supplies,Laboratory,Medical devices,Pharmacy,Training}',true,null,null,0),
  ('health','sahpra_licence','SAHPRA licence number','South Africa only. For companies that make, import, export or wholesale medical devices or medicines','text',null,'{}',false,'SAHPRA list of licensed establishments','https://www.sahpra.org.za/medical-devices-licences-issued/',1),
  ('finance_services','fsp_number','FSP number','South Africa only. For advice, insurance and investments','text',null,'{}',false,'FSCA list of licensed providers','https://www.fsca.co.za/Entity-Persons-Search/?iframe_target=financial-services-providers',0),
  ('finance_services','ncr_number','Credit provider number (NCR)','South Africa only. For loans and credit','text',null,'{}',false,'NCR register of credit providers','http://www.ncr.org.za/register_of_registrants/registered_cp.php',1),
  ('property','ppra_number','Property practitioner number','South Africa only','text',null,'{}',false,'PPRA practitioner search','https://theppra.org.za/practitioner-search/',0),
  ('security_cleaning','psira_number','PSIRA number','South Africa only. For guarding, alarms and other security work','text',null,'{}',false,'PSIRA business check','https://digitalservices.psira.co.za/verify-user/8',0),
  ('education','training_accreditation','Registration or accreditation number','From the DHET, CHE, QCTO or Umalusi','text',null,'{}',false,null,null,0),
  ('education','teaches','How you teach',null,'many',null,'{In person,Online,At the workplace}',true,null,null,1),
  ('tourism','rooms','Rooms',null,'number','rooms','{}',true,null,null,0),
  ('ict','ict_work','What you do',null,'many',null,'{Apps and websites,Business software,Computer repair,Cyber security,Data and AI,Networks,Hardware supply,Training}',true,null,null,0),
  ('fishing','fish_kinds','What you catch or farm',null,'text',null,'{}',false,null,null,0),
  ('forestry','wood_kinds','Timber and wood products',null,'text',null,'{}',false,null,null,0),
  ('textiles','textile_work','What you do',null,'many',null,'{Cut and sew,Design,Dyeing and printing,Knitting,Leather,Spinning,Uniforms,Weaving}',true,null,null,0),
  ('vehicles','vehicle_work','What you do',null,'many',null,'{Diagnostics,Fleet maintenance,Panel beating,Parts,Sales,Tyres}',true,null,null,0),
  ('media','creative_work','What you do',null,'many',null,'{Animation,Crafts,Design,Fashion,Film and video,Music,Photography,Theatre,Writing}',true,null,null,0)
) x(s, key, label, help, kind, unit, options, f, rn, ru, sort) join app.sectors s on s.code = x.s;

-- ---------- Which industry needs which ----------
insert into app.sector_links (sector_id, needs_id, why, sort) select a.id, b.id, x.why, x.n from (values
  ('agriculture','water','Crops and animals need steady water and irrigation.',1), ('agriculture','logistics','Fresh food must reach buyers cold and on time.',2), ('agriculture','agro_processing','Milling, drying and packing keep more of the price in Africa.',3), ('agriculture','finance_services','Seed and feed are paid for months before the harvest.',4), ('agriculture','ict','Prices, weather and buyers reach farmers by phone.',5),
  ('fishing','logistics','Fish needs ice and cold trucks from the landing place to the shop.',1), ('fishing','energy','Cold rooms need power day and night.',2), ('fishing','maritime','Boats need harbours, repairs and safe landing places.',3),
  ('forestry','furniture','Sawmills sell to makers of furniture and doors.',1), ('forestry','logistics','Logs and boards are heavy, and transport decides the price.',2),
  ('construction','building_materials','Cement, bricks and steel are bought before work starts.',1), ('construction','water','Every new building needs water and drains.',2), ('construction','energy','Every new building needs safe electrical work.',3), ('construction','professional','Engineers and surveyors design and approve the work.',4), ('construction','finance_services','Contractors carry costs until the client pays.',5), ('construction','hire','Graders and cranes are often hired by the day.',6),
  ('water','construction','Pipes, dams and plants are building work.',1), ('water','energy','Pumps and treatment plants stop without power.',2), ('water','chemicals','Treatment plants need a steady supply of chemicals.',3), ('water','professional','Engineers and laboratories prove that water is safe.',4),
  ('energy','metals','Towers, frames and cables start with metal.',1), ('energy','finance_services','Solar is paid for first and saves money for years.',2), ('energy','training','More trained electricians mean safer power.',3),
  ('waste','manufacturing','Factories buy sorted plastic, paper and metal.',1), ('waste','vehicles','Collection depends on trucks that keep running.',2),
  ('property','construction','Homes and shops have to be built and repaired.',1), ('property','finance_services','Most buyers need a bond or a building loan.',2),
  ('manufacturing','energy','Machines need steady power.',1), ('manufacturing','logistics','Materials come in and goods go out.',2), ('manufacturing','training','Factories need people who can run and repair machines.',3), ('manufacturing','retail','Shops and wholesalers bring goods to people.',4), ('manufacturing','recycling','Recovered material can replace imported material.',5),
  ('textiles','agriculture','Cotton, wool and leather start on a farm.',1), ('textiles','retail','Shops and online sellers reach the people who wear it.',2), ('textiles','fashion_craft','Designers turn cloth into a brand.',3),
  ('mining','energy','Pumps, fans and mills need power.',1), ('mining','logistics','Ore moves by truck and train to the port.',2), ('mining','water','Mines need water, and must clean what they use.',3), ('mining','metals','Workshops repair and make machine parts.',4),
  ('oil_gas','maritime','Fuel arrives by ship and through harbours.',1), ('oil_gas','logistics','Tankers bring fuel to filling stations.',2),
  ('logistics','vehicles','Trucks earn only while they run.',1), ('logistics','construction','Good roads cut the cost of every load.',2), ('logistics','ict','Tracking tells clients where their goods are.',3), ('logistics','finance_services','Loads and vehicles need insurance.',4),
  ('aviation','training','Pilots and technicians train for years.',1), ('aviation','tourism','Visitors fill the seats.',2), ('maritime','metals','Ships are built and repaired in metal workshops.',1), ('maritime','logistics','Trucks and trains carry goods on from the port.',2),
  ('retail','manufacturing','Shelves full of African goods start in a factory.',1), ('retail','agriculture','Fresh food comes from farms nearby.',2), ('retail','finance_services','Card machines and stock loans keep a shop moving.',3),
  ('vehicles','training','Workshops need trained mechanics.',1), ('vehicles','retail','Parts reach workshops through wholesalers.',2),
  ('health','water','A clinic cannot work safely without clean water.',1), ('health','energy','Fridges and machines need power that does not stop.',2), ('health','logistics','Cold transport keeps medical supplies safe.',3), ('health','manufacturing','Beds, gowns and equipment can be made in Africa.',4), ('health','ict','Records and advice reach far places by phone.',5), ('health','waste','Medical waste must be collected and destroyed safely.',6),
  ('education','ict','Lessons reach more people online.',1), ('education','construction','Classrooms and toilets have to be built.',2), ('education','media','Books, videos and radio lessons need makers.',3),
  ('ict','energy','Masts and data centres need steady power.',1), ('ict','training','Every industry looks for people with digital skills.',2),
  ('finance_services','ict','Most people reach their money by phone.',1), ('professional','ict','Good software saves hours of paper work.',1),
  ('tourism','aviation','Visitors need flights.',1), ('tourism','agriculture','Hotels and restaurants buy fresh food.',2), ('tourism','media','Music, film and crafts bring people here.',3), ('tourism','construction','Lodges and roads have to be built.',4),
  ('media','ict','Music and film are sold online.',1), ('media','finance_services','A film is paid for long before it earns.',2), ('media','professional','Contracts protect the rights of the maker.',3),
  ('personal','retail','Salons and repairers need stock and parts.',1), ('personal','training','A trade certificate brings better work.',2)
) x(a, b, why, n) join app.sectors a on a.code = x.a join app.sectors b on b.code = x.b;

-- ---------- Doors to parts of Afrivexis that already exist ----------
insert into app.sector_tools (sector_id, label, text, path, feature, sort) select s.id, x.l, x.t, x.p, x.f, x.n from (values
  ('logistics','Find a truck or train','Search routes of companies whose legal papers a person has checked.','/transport','transport',1), ('logistics','Rules for transport','The papers a carrier needs, with the official source.','/transport/rules','transport',2),
  ('aviation','Find transport','Search the companies that carry goods.','/transport','transport',1), ('maritime','Find transport','Search the companies that carry goods.','/transport','transport',1),
  ('agriculture','Buy from farmers','Search harvests and animals by kind, place and date.','/farmers','farming',1), ('agriculture','Rules for farmers','The papers for meat, milk and animals, with the official source.','/farmers/rules','farming',3),
  ('agriculture','Find transport for your harvest','Search trucks and trains, also with cooling.','/transport?goods=refrigerated','transport',2),
  ('mining','Find a checked supplier','Minerals, equipment and services for mines, with their legal papers confirmed.','/mining-oil-gas?field=mining','extractives',1), ('mining','Rules for mining','What the law asks, with the official source.','/mining-oil-gas/rules','extractives',3),
  ('oil_gas','Find a checked supplier','Fuel, gas and services, with their legal papers confirmed.','/mining-oil-gas?field=oil_gas','extractives',1), ('oil_gas','Rules for oil and gas','What the law asks, with the official source.','/mining-oil-gas/rules','extractives',2),
  ('mining','Find a train or truck','Move ore and equipment by road or rail.','/transport?goods=bulk','transport',2),
  ('manufacturing','African trade rules','See when goods made in Africa cross a border with less customs duty.','/trade','trade_rules',1), ('textiles','African trade rules','See when clothes made in Africa cross a border with less customs duty.','/trade','trade_rules',1), ('retail','African trade rules','See what customs asks when you buy from another African country.','/trade','trade_rules',1),
  ('construction','Sites and finished work','Look at work that companies have really done.','/work','showcases',1), ('construction','Are you ready to tender?','Check your papers before you bid.','/readiness',null,2), ('water','Are you ready to tender?','Most water work is public. Check your papers before you bid.','/readiness',null,1), ('health','Are you ready to tender?','Clinics and hospitals buy through tenders. Check your papers first.','/readiness',null,1),
  ('finance_services','Investors and programmes','Find funds, incubators and accelerators, each with its key facts checked.','/investment','investor_directory',1), ('finance_services','Learn how money works','Short lessons for a new business.','/learn',null,2),
  ('education','Free business lessons','Start with the basics and learn at your own pace.','/learn',null,1), ('education','Bursaries and learnerships','See what is open today.','/opportunities?category=funding',null,2)
) x(s, l, t, p, f, n) join app.sectors s on s.code = x.s;
