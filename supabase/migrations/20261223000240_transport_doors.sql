-- The industry pages lead straight to the kind of transport company that each industry needs.
delete from app.sector_tools t using app.sectors s where s.id = t.sector_id and s.code in ('aviation', 'maritime') and t.path = '/transport';
update app.sector_tools t set label = 'Find transport', text = 'By road, rail, air and sea. A person has checked the legal papers of every company.' from app.sectors s where s.id = t.sector_id and s.code = 'logistics' and t.path = '/transport';
update app.sector_tools t set text = 'The papers that each kind of transport company needs, with the source.', sort = 5 from app.sectors s where s.id = t.sector_id and s.code = 'logistics' and t.path = '/transport/rules';
insert into app.sector_tools (sector_id, label, text, path, feature, sort) select s.id, x.l, x.t, x.p, 'transport', x.n from (values
  ('logistics','Find a freight forwarder','One company arranges the whole journey of your goods.','/transport?mode=forwarding',2),
  ('logistics','Find a customs clearing agent','They handle the customs papers when goods cross a border.','/transport?mode=clearing',3),
  ('logistics','Find a warehouse','Store your goods, also cold or dangerous ones.','/transport?mode=storage',4),
  ('aviation','Find air cargo and charter flights','Send goods by air, or hire an aircraft.','/transport?mode=air',1),
  ('aviation','Find airport services','Companies that handle aircraft and cargo on the ground.','/transport?mode=airport',2),
  ('aviation','Find an aircraft workshop','Repairs by workshops whose approval was checked.','/transport?mode=repair',3),
  ('maritime','Find a shipping line','Send containers, bulk goods and vehicles by sea.','/transport?mode=sea',1),
  ('maritime','Find port services','Companies that load, unload and look after ships and cargo.','/transport?mode=port',2)
) x(s, l, t, p, n) join app.sectors s on s.code = x.s on conflict (sector_id, path) do nothing;
