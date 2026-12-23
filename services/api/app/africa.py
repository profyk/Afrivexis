"""The 55 member states of the African Union in its five regions, from https://au.int/en/member_states/countryprofiles2"""
AFRICA: dict[str, dict[str, tuple[str, str, str]]] = {  # region -> code -> (name, currency, timezone)
    "Southern Africa": {
        "AO": ("Angola", "AOA", "Africa/Luanda"), "BW": ("Botswana", "BWP", "Africa/Gaborone"), "SZ": ("Eswatini", "SZL", "Africa/Mbabane"), "LS": ("Lesotho", "LSL", "Africa/Maseru"), "MW": ("Malawi", "MWK", "Africa/Blantyre"),
        "MZ": ("Mozambique", "MZN", "Africa/Maputo"), "NA": ("Namibia", "NAD", "Africa/Windhoek"), "ZA": ("South Africa", "ZAR", "Africa/Johannesburg"), "ZM": ("Zambia", "ZMW", "Africa/Lusaka"), "ZW": ("Zimbabwe", "ZWG", "Africa/Harare")},
    "East Africa": {
        "KM": ("Comoros", "KMF", "Indian/Comoro"), "DJ": ("Djibouti", "DJF", "Africa/Djibouti"), "ER": ("Eritrea", "ERN", "Africa/Asmara"), "ET": ("Ethiopia", "ETB", "Africa/Addis_Ababa"), "KE": ("Kenya", "KES", "Africa/Nairobi"),
        "MG": ("Madagascar", "MGA", "Indian/Antananarivo"), "MU": ("Mauritius", "MUR", "Indian/Mauritius"), "RW": ("Rwanda", "RWF", "Africa/Kigali"), "SC": ("Seychelles", "SCR", "Indian/Mahe"), "SO": ("Somalia", "SOS", "Africa/Mogadishu"),
        "SS": ("South Sudan", "SSP", "Africa/Juba"), "SD": ("Sudan", "SDG", "Africa/Khartoum"), "TZ": ("Tanzania", "TZS", "Africa/Dar_es_Salaam"), "UG": ("Uganda", "UGX", "Africa/Kampala")},
    "West Africa": {
        "BJ": ("Benin", "XOF", "Africa/Porto-Novo"), "BF": ("Burkina Faso", "XOF", "Africa/Ouagadougou"), "CV": ("Cabo Verde", "CVE", "Atlantic/Cape_Verde"), "CI": ("Côte d’Ivoire", "XOF", "Africa/Abidjan"), "GM": ("Gambia", "GMD", "Africa/Banjul"),
        "GH": ("Ghana", "GHS", "Africa/Accra"), "GN": ("Guinea", "GNF", "Africa/Conakry"), "GW": ("Guinea-Bissau", "XOF", "Africa/Bissau"), "LR": ("Liberia", "LRD", "Africa/Monrovia"), "ML": ("Mali", "XOF", "Africa/Bamako"),
        "NE": ("Niger", "XOF", "Africa/Niamey"), "NG": ("Nigeria", "NGN", "Africa/Lagos"), "SN": ("Senegal", "XOF", "Africa/Dakar"), "SL": ("Sierra Leone", "SLE", "Africa/Freetown"), "TG": ("Togo", "XOF", "Africa/Lome")},
    "Central Africa": {
        "BI": ("Burundi", "BIF", "Africa/Bujumbura"), "CM": ("Cameroon", "XAF", "Africa/Douala"), "CF": ("Central African Republic", "XAF", "Africa/Bangui"), "TD": ("Chad", "XAF", "Africa/Ndjamena"), "CG": ("Congo", "XAF", "Africa/Brazzaville"),
        "CD": ("DR Congo", "CDF", "Africa/Kinshasa"), "GQ": ("Equatorial Guinea", "XAF", "Africa/Malabo"), "GA": ("Gabon", "XAF", "Africa/Libreville"), "ST": ("São Tomé and Príncipe", "STN", "Africa/Sao_Tome")},
    "North Africa": {
        "DZ": ("Algeria", "DZD", "Africa/Algiers"), "EG": ("Egypt", "EGP", "Africa/Cairo"), "LY": ("Libya", "LYD", "Africa/Tripoli"), "MR": ("Mauritania", "MRU", "Africa/Nouakchott"), "MA": ("Morocco", "MAD", "Africa/Casablanca"),
        "EH": ("Sahrawi Republic", "MAD", "Africa/El_Aaiun"), "TN": ("Tunisia", "TND", "Africa/Tunis")},
}
REGION_OF = {code: region for region, countries in AFRICA.items() for code in countries}
