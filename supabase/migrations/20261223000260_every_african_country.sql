-- People may live, and businesses may work, in every member state of the African Union. The list is the same as in services/api/app/africa.py.
-- What a country's status says from now on:
--   planned, preparing: people and businesses there may join. Afrivexis has not read its rules yet, so adverts that need legal papers stay shut.
--   active: Afrivexis also knows its rules and official sources.
--   paused: nobody new may open a merchant account there. Accounts that exist stay.
-- Which adverts are open is decided by the papers we know for a country, never by this status.
insert into app.country_config (code, name, currency, timezone) values
  ('AO', 'Angola', 'AOA', 'Africa/Luanda'), ('BW', 'Botswana', 'BWP', 'Africa/Gaborone'), ('SZ', 'Eswatini', 'SZL', 'Africa/Mbabane'),
  ('LS', 'Lesotho', 'LSL', 'Africa/Maseru'), ('MW', 'Malawi', 'MWK', 'Africa/Blantyre'), ('MZ', 'Mozambique', 'MZN', 'Africa/Maputo'),
  ('NA', 'Namibia', 'NAD', 'Africa/Windhoek'), ('ZA', 'South Africa', 'ZAR', 'Africa/Johannesburg'), ('ZM', 'Zambia', 'ZMW', 'Africa/Lusaka'),
  ('ZW', 'Zimbabwe', 'ZWG', 'Africa/Harare'), ('KM', 'Comoros', 'KMF', 'Indian/Comoro'), ('DJ', 'Djibouti', 'DJF', 'Africa/Djibouti'),
  ('ER', 'Eritrea', 'ERN', 'Africa/Asmara'), ('ET', 'Ethiopia', 'ETB', 'Africa/Addis_Ababa'), ('KE', 'Kenya', 'KES', 'Africa/Nairobi'),
  ('MG', 'Madagascar', 'MGA', 'Indian/Antananarivo'), ('MU', 'Mauritius', 'MUR', 'Indian/Mauritius'), ('RW', 'Rwanda', 'RWF', 'Africa/Kigali'),
  ('SC', 'Seychelles', 'SCR', 'Indian/Mahe'), ('SO', 'Somalia', 'SOS', 'Africa/Mogadishu'), ('SS', 'South Sudan', 'SSP', 'Africa/Juba'),
  ('SD', 'Sudan', 'SDG', 'Africa/Khartoum'), ('TZ', 'Tanzania', 'TZS', 'Africa/Dar_es_Salaam'), ('UG', 'Uganda', 'UGX', 'Africa/Kampala'),
  ('BJ', 'Benin', 'XOF', 'Africa/Porto-Novo'), ('BF', 'Burkina Faso', 'XOF', 'Africa/Ouagadougou'), ('CV', 'Cabo Verde', 'CVE', 'Atlantic/Cape_Verde'),
  ('CI', 'Côte d’Ivoire', 'XOF', 'Africa/Abidjan'), ('GM', 'Gambia', 'GMD', 'Africa/Banjul'), ('GH', 'Ghana', 'GHS', 'Africa/Accra'),
  ('GN', 'Guinea', 'GNF', 'Africa/Conakry'), ('GW', 'Guinea-Bissau', 'XOF', 'Africa/Bissau'), ('LR', 'Liberia', 'LRD', 'Africa/Monrovia'),
  ('ML', 'Mali', 'XOF', 'Africa/Bamako'), ('NE', 'Niger', 'XOF', 'Africa/Niamey'), ('NG', 'Nigeria', 'NGN', 'Africa/Lagos'),
  ('SN', 'Senegal', 'XOF', 'Africa/Dakar'), ('SL', 'Sierra Leone', 'SLE', 'Africa/Freetown'), ('TG', 'Togo', 'XOF', 'Africa/Lome'),
  ('BI', 'Burundi', 'BIF', 'Africa/Bujumbura'), ('CM', 'Cameroon', 'XAF', 'Africa/Douala'), ('CF', 'Central African Republic', 'XAF', 'Africa/Bangui'),
  ('TD', 'Chad', 'XAF', 'Africa/Ndjamena'), ('CG', 'Congo', 'XAF', 'Africa/Brazzaville'), ('CD', 'DR Congo', 'CDF', 'Africa/Kinshasa'),
  ('GQ', 'Equatorial Guinea', 'XAF', 'Africa/Malabo'), ('GA', 'Gabon', 'XAF', 'Africa/Libreville'), ('ST', 'São Tomé and Príncipe', 'STN', 'Africa/Sao_Tome'),
  ('DZ', 'Algeria', 'DZD', 'Africa/Algiers'), ('EG', 'Egypt', 'EGP', 'Africa/Cairo'), ('LY', 'Libya', 'LYD', 'Africa/Tripoli'),
  ('MR', 'Mauritania', 'MRU', 'Africa/Nouakchott'), ('MA', 'Morocco', 'MAD', 'Africa/Casablanca'), ('EH', 'Sahrawi Republic', 'MAD', 'Africa/El_Aaiun'),
  ('TN', 'Tunisia', 'TND', 'Africa/Tunis')
on conflict (code) do nothing;
-- The languages were never entered for these countries, and English was only the default.
update app.country_config set languages = '{}' where continent = 'Africa' and status = 'planned' and languages = '{en}' and code not in ('KE','ZM','NG','GH','CI');
comment on column app.country_config.status is 'planned and preparing: open to join. active: open to join, and its rules and official sources are known. paused: no new merchant accounts';

insert into app.compliance_register (code, area, title, detail, authority, url, country_code, before_launch, sort) values
  ('members_across_africa', 'Privacy', 'Members in other African countries', 'People in every African country can join. Several countries have their own privacy law, and some ask a service from abroad to register or to name a person there. A lawyer lists what holds for each country before we advertise in it, and says how the sanctions lists must be checked.', 'Information Regulator (South Africa)', 'https://inforegulator.org.za/', null, true, 52);
