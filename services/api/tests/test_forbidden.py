"""The words that are refused, and the ordinary businesses that must not be caught by them."""
import pytest

from app.forbidden import found, needs_licence


@pytest.mark.parametrize("text,code", [
    ("Gold bars, 24 carat, best price", "precious_metal"), ("We have gold dust and nuggets", "precious_metal"), ("Raw gold from Ghana", "precious_metal"), ("Gold doré available", "precious_metal"), ("Platinum concentrate, 200 g/t", "precious_metal"), ("5kg of doré bars", "precious_metal"),
    ("Rough diamonds, 40 carats", "rough_diamond"), ("Uncut white diamonds", "rough_diamond"), ("Detonators and shock tube", "explosives"), ("We sell explosives to quarries", "explosives"), ("Supply of explosives", "explosives"),
    ("Mining permit for sale in Limpopo", "mining_rights"), ("I want to sell a prospecting right", "mining_rights"), ("Leasing our mining right", "mining_rights"), ("JP54 and D2", "fuel_allocation"), ("Diesel allocation from the refinery", "fuel_allocation"),
    ("EN590 10ppm, FOB Rotterdam", "fuel_allocation"), ("Jet A1 dip and pay", "fuel_allocation"), ("Uranium oxide", "uranium"), ("Not only coal. We sell explosives.", "explosives"),
])
def test_refused(text, code):
    rule = found(text)
    assert rule and rule.code == code


@pytest.mark.parametrize("text", [
    "Gold-plated taps", "Goldfields Catering", "Diamond drill bits for core drilling", "Wire saw with diamond beads", "Polished granite", "Blasting service for quarries, with certified blasters", "Explosive ordnance awareness training", "We do not sell explosives", "Help to apply for a mining right",
    "Consulting on mining permits and environmental authorisation", "Diesel generator 50 kVA", "Crude oil pump repair", "Gold Reef Road, Johannesburg", "Gold jewellery made to order", "We never trade rough diamonds", "Rough diamond-shaped tiles are not sold", "Platinum plan for cleaning", "Fuel tank cleaning in Durban", "Gold bar display stand rental at events is not offered", "Raw honey",
])
def test_ordinary_business_passes(text):
    assert found(text) is None


@pytest.mark.parametrize("name", ["Diesel", "Diesel 50ppm", "Bulk diesel delivery", "LPG cylinders", "LP gas refills", "Paraffin", "Chrome ore 42%", "RB1 coal supply", "Manganese lumpy", "Coal", "Petrol and diesel", "10000 litres of diesel", "Iron ore fines"])
def test_licensed_goods_go_to_their_own_page(name):
    assert needs_licence(name)


@pytest.mark.parametrize("name", ["Diesel generator", "Diesel mechanic", "Petrol pump repair", "LPG stove", "Paraffin lamp", "Coal stove", "Chrome taps", "Charcoal", "Iron gates", "Coal shovel", "Lithium battery", "Copper pipe", "Chrome plating", "Manganese steel plate", "Diesel tank 5000 litres", "Maize meal"])
def test_other_products_stay_ordinary(name):
    assert not needs_licence(name)
