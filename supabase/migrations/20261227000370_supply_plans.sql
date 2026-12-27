-- A business that won a job or starts a project needs many things at once. Its needs carry the name of the project, so they can be read together.
alter table app.business_needs add column project text check (length(project) between 3 and 120); -- only the business itself sees it
create index business_needs_project on app.business_needs (organisation_id, project) where project is not null;

-- Words for building, water, power and farm projects. The first word is the one the comparison uses.
insert into app.match_words (means, word) select x.means, unnest(x.words) from (values
  ('gravel', array['crushed stone','crushed rock','crusher run','aggregate','aggregates','gravier','cascalho','changarawe','kokoto','road base']),
  ('sand', array['river sand','building sand','plaster sand','sable','areia','mchanga']),
  ('bitumen', array['bitume','betume','lami']), ('asphalt', array['hot mix asphalt','tarmac','asphalte','enrobe','asfalto']),
  ('concrete', array['ready mix','readymix','ready mixed concrete','beton','betao','zege']),
  ('excavator', array['excavators','digger','diggers','pelle mecanique','pelleteuse','escavadora','escavadeira']),
  ('tipper_truck', array['tipper truck','tipper trucks','tipper','tippers','dump truck','dump trucks','dumper truck','tip truck','tip trucks','haul truck','haul trucks','camion benne','camiao basculante']),
  ('road_roller', array['road roller','road rollers','vibratory roller','roller compactor','soil compactor','rouleau compresseur','rolo compactador']),
  ('grader', array['graders','motor grader','motor graders','road grader','niveleuse','motoniveladora']), ('bulldozer', array['bulldozers','dozer','dozers']),
  ('front_loader', array['front loader','front end loader','front end loaders','wheel loader','wheel loaders','payloader']), ('backhoe', array['backhoes','backhoe loader','backhoe loaders','tlb']),
  ('water_tanker', array['water tanker','water tankers','water truck','water trucks','water bowser','camion citerne']), ('mixer', array['concrete mixer','concrete mixers','cement mixer','cement mixers','betonniere','betoneira']),
  ('safety_gear', array['safety gear','safety wear','safety clothing','protective clothing','protective equipment','personal protective equipment','ppe','safety boots','hard hats','workwear']),
  ('road_sign', array['road sign','road signs','traffic sign','traffic signs']), ('drain_pipe', array['drain pipe','drain pipes','drainage pipe','drainage pipes','culvert','culverts','culvert pipe','culvert pipes','concrete pipe','concrete pipes']),
  ('land_survey', array['land survey','land surveying','land surveyor','land surveyors','topographic survey','geometre','topografia']), ('soil_test', array['soil test','soil testing','soil tests','geotechnical','materials testing']),
  ('roofing', array['roof sheets','roof sheeting','roofing sheets','iron sheets','corrugated sheets','toles','mabati']), ('paint', array['paints','peinture','tinta','rangi']), ('scaffold', array['scaffolding','echafaudage','andaime']),
  ('borehole', array['boreholes','borehole drilling','water well','well drilling','forage','furo de agua','kisima']), ('water_tank', array['water tank','water tanks','storage tank','storage tanks','jojo tank','citerne']),
  ('pump', array['pumps','water pump','water pumps','borehole pump','borehole pumps','submersible pump','submersible pumps','solar pump','solar pumps','pompe','bomba de agua','pampu']),
  ('inverter', array['inverters','onduleur','inversor']), ('battery', array['batteries','lithium battery','lithium batteries','solar battery','solar batteries','batterie','bateria','betri'])
) x(means, words) on conflict (word) do nothing;
