export type Option = { icon?: string; value: string; label: string; text?: string };
export const opts = (o: Record<string, string>): Option[] => Object.entries(o).map(([value, label]) => ({ value, label }));

export const CATEGORY: Record<string, string> = { procurement: "Tenders", funding: "Grants and funding", support_programme: "Training and support", trade: "Trade and buyers", work: "Paid work and learnerships", community_project: "Development projects" };
export const TYPES: Record<string, Record<string, string>> = {
  procurement: { tender: "Tender", quotation: "Request for quotation", expression_of_interest: "Expression of interest", framework: "Panel or framework" },
  funding: { grant: "Grant", scholarship: "Scholarship or bursary", loan: "Loan", competition: "Competition or prize", equity: "Equity funding", other: "Other funding" },
  support_programme: { training: "Training", incubator: "Incubator", accelerator: "Accelerator", mentoring: "Mentoring", market_access: "Market access", other: "Other support" },
  trade: { buyer_request: "Buyer looking for supply", supplier_offer: "Supplier offer", distributor: "Distributor wanted", partnership: "Partnership" },
  work: { job: "Job", internship: "Internship", learnership: "Learnership", contract: "Contract or freelance", volunteer: "Volunteer" },
  community_project: { infrastructure: "Infrastructure", services: "Public services", agriculture: "Agriculture and food", skills: "Skills and jobs", environment: "Environment", other: "Other project" },
};
export const STATUS: Record<string, { label: string; tone: Tone; means: string }> = {
  verified_active: { label: "Verified active", tone: "good", means: "A person checked the source and it was open on the date shown." },
  unverified_lead: { label: "Unverified lead", tone: "warn", means: "Imported from a public source. Nobody here has checked it yet." },
  upcoming: { label: "Upcoming", tone: "info", means: "Announced, not open yet." },
  closed: { label: "Closed", tone: "plain", means: "The closing date has passed." },
  cancelled: { label: "Cancelled", tone: "bad", means: "The buyer withdrew it." },
  suspended: { label: "On hold", tone: "bad", means: "Hidden while we check a problem." },
  archived: { label: "Archived", tone: "plain", means: "Kept for the record." },
  draft: { label: "Draft", tone: "plain", means: "Not published." },
  waiting: { label: "In review", tone: "info", means: "A person at Afrivexis will look at it." },
  approved: { label: "Approved", tone: "good", means: "A person at Afrivexis looked at it." },
  refused: { label: "Sent back", tone: "bad", means: "Read the note, change it and it is looked at again." },
  confirmed: { label: "Confirmed", tone: "good", means: "A person at Afrivexis confirmed it with the office that gave it." },
  needs_papers: { label: "Papers needed", tone: "warn", means: "Not public until every paper for this work is confirmed." },
  needs_health: { label: "Confirm their health", tone: "warn", means: "Not public until you say again that the animals are healthy." },
  sold_out: { label: "Sold out", tone: "plain", means: "Buyers do not see it now." },
  under_review: { label: "In review", tone: "info", means: "Waiting for a reviewer." },
};
/** Where an invoice stands. */
export const INVOICE_STATUS: Record<string, { label: string; tone: Tone }> = { draft: { label: "Draft", tone: "plain" }, issued: { label: "To pay", tone: "info" }, overdue: { label: "Overdue", tone: "bad" }, part_paid: { label: "Part paid", tone: "warn" }, paid: { label: "Paid", tone: "good" }, credited: { label: "Cancelled", tone: "plain" }, credit_note: { label: "Credit note", tone: "gold" } };
export type Tone = "good" | "warn" | "bad" | "info" | "plain" | "gold";
export const GROUPS = { youth: "Young people", women: "Women", first_business: "First-time business owners", township_rural: "Township and rural", disabled_people: "People with disabilities" };
export const PAY = { paid: "Paid", unpaid: "Unpaid", training: "Training with allowance", volunteer: "Volunteer" };
export const STAGE = { proposed: "Proposed", funded: "Funded", approved: "Approved", active: "Active", completed: "Completed" };
export const COMPANY_TYPE = { manufacturer: "Manufacturer", wholesaler: "Wholesaler", distributor: "Distributor", retailer: "Retailer", importer: "Importer", exporter: "Exporter", producer: "Farmer or grower", cooperative: "Cooperative", contractor: "Contractor", professional_services: "Professional services", logistics: "Transport and logistics", technology: "Technology", consultant: "Consultant", support_organisation: "Support organisation", investor: "Investor", training_provider: "Training provider", mining: "Mining", oil_gas: "Oil and gas" };
export const OWNERSHIP = { women_owned: "Women-owned", youth_owned: "Youth-owned", township: "Township", rural: "Rural", cooperative: "Cooperative", disability_owned: "Disability-owned" };
export const PERSON = { entrepreneur: "Entrepreneur", youth_entrepreneur: "Young entrepreneur", student: "Student", professional: "Professional", job_seeker: "Looking for work", artisan: "Artisan", informal_business: "Informal business", sme: "Small business owner", supplier: "Supplier", buyer: "Buyer", exporter: "Exporter", farmer: "Farmer", investor: "Investor", mentor: "Mentor", researcher: "Researcher", ngo: "NGO worker", government: "Government official" };
export const INSTITUTION = { government: "Government body", ngo: "NGO", chamber: "Business chamber", funder: "Funder", university: "University or college", support_organisation: "Business support organisation", bank: "Bank", insurer: "Insurer", telecom: "Telecoms company", corporate: "Large company" };
export const ORG_KIND = { individual: "Individual", informal: "Informal business", registered: "Registered business", institution: "Institution or government body" };
/** The 55 member states of the African Union. A company anywhere else is a seller from abroad, with its own steps. */
export const AFRICA = "DZ AO BJ BW BF BI CV CM CF TD KM CG CD CI DJ EG EH GQ ER SZ ET GA GM GH GN GW KE LS LR LY MG MW ML MR MU MA MZ NA NE NG RW ST SN SC SL SO ZA SS SD TZ TG TN UG ZM ZW".split(" ");
/** What staff decide for each African country. Nobody needs "active" to join. */
export const COUNTRY: Record<"planned" | "preparing" | "active" | "paused", { label: string; tone: Tone }> = { planned: { label: "Open to join", tone: "info" }, preparing: { label: "Open to join, rules being read", tone: "warn" }, active: { label: "Full service", tone: "good" }, paused: { label: "Closed to new merchants", tone: "bad" } };
/** Names that the browser writes in another way than Afrivexis does. */
const NAMES: Record<string, string> = { CV: "Cabo Verde", CG: "Congo", CD: "DR Congo", ST: "São Tomé and Príncipe", EH: "Sahrawi Republic" };
export const countryName = (code: string): string => { if (NAMES[code]) return NAMES[code]; try { return new Intl.DisplayNames(["en"], { type: "region" }).of(code) ?? code; } catch { return code; } };
/** Two letters that phones draw as a flag. On the website use the picture, because Windows does not draw them. */
export const flagEmoji = (code: string) => /^[A-Z]{2}$/.test(code) ? String.fromCodePoint(...[...code].map((c) => 0x1f1a5 + c.charCodeAt(0))) : "";
export const countryNames = (codes: string[]) => codes.map(countryName).join(", ");
export const byLabel = (a: Option, b: Option) => a.label.localeCompare(b.label);
export const AFRICAN_COUNTRIES = (): Option[] => AFRICA.map((value) => ({ value, label: countryName(value) })).sort(byLabel);
/** Other names people type for a country, in small letters without accents. */
const ALSO: Record<string, string> = { AE: "uae emirates dubai", BF: "upper volta", CD: "drc democratic republic congo kinshasa zaire", CF: "car", CG: "republic congo brazzaville", CI: "ivory coast", CV: "cape verde", DZ: "algerie", EG: "misr", EH: "western sahara sadr", ET: "abyssinia", GB: "uk great britain england scotland wales", GM: "the gambia", GN: "conakry", GQ: "guinee equatoriale", GW: "bissau guine", KM: "comores", MA: "maroc", MG: "madagasikara", MR: "mauritanie", MU: "maurice", MZ: "mocambique", SC: "seychelles", ST: "sao tome principe", SZ: "swaziland", TD: "tchad", TN: "tunisie", TR: "turkey", TZ: "zanzibar", US: "usa america", ZA: "rsa mzansi suid-afrika", ZW: "zim" };
const plain = (x: string) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[’'.]/g, "").toLowerCase().trim();
/** Finds a country by the start of any word in its name or another name for it. A name that starts with the words comes first. */
export function findCountry<O extends Option>(options: O[], typed: string): O[] {
  const q = plain(typed); if (!q) return options;
  const rank = (o: O) => plain(o.label) === q ? 0 : plain(o.label).startsWith(q) ? 1 : ` ${plain(o.label)}`.includes(` ${q}`) || plain(o.label).includes(`-${q}`) ? 2 : ` ${ALSO[o.value] ?? ""}`.includes(` ${q}`) ? 3 : 9;
  return options.map((o) => [rank(o), o] as const).filter(([r]) => r < 9).sort(([a], [b]) => a - b).map(([, o]) => o);
}
export const abroad = (country?: string | null) => !!country && !AFRICA.includes(country);
export const CONDITION = { new: "New", refurbished: "Refurbished", used: "Used" };
/** Incoterms 2020, in plain words. */
export const DELIVERY_TERMS = { EXW: "EXW: the buyer collects at the factory", FCA: "FCA: handed to the buyer’s carrier", FAS: "FAS: placed beside the ship", FOB: "FOB: loaded on the ship", CFR: "CFR: sea freight paid to the port", CIF: "CIF: sea freight and insurance paid to the port", CPT: "CPT: freight paid to a named place", CIP: "CIP: freight and insurance paid to a named place", DAP: "DAP: delivered, duty not paid", DPU: "DPU: delivered and unloaded, duty not paid", DDP: "DDP: delivered with duty paid" };
export const PAPER = { company_registration: "Company registration", tax_status: "Tax status", csd: "Central Supplier Database", bbbee: "B-BBEE", cidb: "CIDB", coida: "COIDA letter", industry_licence: "Industry licence", insurance: "Insurance", bank_letter: "Bank letter", certificate: "Certificate", other: "Other" };
export const INVESTOR = { individual: "Individual investor", angel_group: "Angel group", fund: "Investment fund", corporate: "Company investor", development_finance: "Development finance", diaspora: "Diaspora group", incubator: "Incubator", accelerator: "Accelerator" };
export const RESULT = { contract_won: "Contract won", sale: "Sale", export_deal: "Export deal", money_raised: "Money raised", jobs_created: "Jobs created", job_found: "Found work", business_registered: "Business registered" };
export const TOPIC = { money: "Money basics", saving: "Saving", debt: "Debt", banking: "Banking", insurance: "Insurance", business: "Business", digital: "Digital skills", safety: "Staying safe" };
/** The subjects of our own lessons, in the order of the page. */
export const LESSON_TOPIC: Record<string, string> = { future: "Shape your future", career: "Start your career", character: "Character and integrity", wellbeing: "Body, mind and soul", living: "Everyday money and skills", start: "Finding and testing an idea", compliance: "Registering and papers", money: "Business money", invest: "Saving and investing", growth: "Growing", tenders: "Tenders", mining: "Mining and minerals" };
export const STORY = { tutorial: "Tutorial", news: "News", update: "Business update" };
export const WORK_KIND = { factory: "Factory or plant", warehouse: "Warehouse", road: "Road construction", building: "Building", bridge: "Bridge", water: "Water and sanitation", energy: "Energy and power", mining: "Mining", farm: "Farm", equipment: "Machines and equipment", delivery: "Delivered goods", other: "Other work" };
export const WORK_STAGE = { site: "Industrial site", under_way: "Work under way", completed: "Completed work" };
export const MEDIA_STAGE = { before: "Before the work", during: "During the work", finished: "Finished work" };
export const JOB_KIND = { goods: "Goods", services: "Services", works: "Construction or building work" };
export const JOB: Record<string, { label: string; tone: Tone }> = { agreeing: { label: "Dates not agreed", tone: "warn" }, planned: { label: "Planned", tone: "info" }, in_progress: { label: "In progress", tone: "info" }, checking: { label: "Finished, being checked", tone: "warn" }, completed: { label: "Finished and confirmed", tone: "good" }, ended: { label: "Closed without a finish", tone: "plain" } };
/** What happened on a job, in the words both sides read. */
export const JOB_EVENT: Record<string, string> = { won: "Job recorded", dates_set: "Dates set", dates_asked: "Dates suggested", dates_agreed: "Dates agreed", dates_refused: "Dates not agreed", started: "Work started", news: "News", finish_sent: "Sent as finished, with proof", sent_back: "Sent back", confirmed: "Finished work confirmed", end_asked: "Asked to end the job", end_agreed: "Both sides ended the job", end_refused: "The job goes on", ended: "Job closed", paid: "Answered about payment", warned: "Written warning: the job is late", case_opened: "Our team was asked to look", case_closed: "Our team closed its case", client_silent: "The client did not answer, so our team checks the proof", lapsed: "Closed, because nobody agreed the dates" };
export const CASE_REASON: Record<string, string> = { late: "The job is late", no_dates: "No dates were agreed", no_answer: "The client did not answer", proof: "Proof to check", new_dates: "New dates asked", end: "Wants to end the job", problem: "A problem was reported", fraud: "Fraud was reported", report: "A report about the business" };
export const CASE_OUTCOME: Record<string, string> = { none: "The job goes on as it is", confirm: "The work is finished", send_back: "The work must be put right", more_time: "There is a new finish date", end: "The job is closed" };
export const MEASURE: Record<string, string> = { none: "No measure", warning: "Written warning", hold: "No new work until we lift it", ban: "Ban from Afrivexis" };
/** The kinds of transport work. The first four go from one place to another. The others work at one place, and may serve more countries from there. */
export const CARRY_BY = { road: "Truck", rail: "Train", air: "Aircraft", sea: "Ship", forwarding: "Freight forwarder", clearing: "Customs clearing agent", storage: "Warehouse", port: "Port services", airport: "Airport services", repair: "Aircraft repair" };
export const CARRIERS = { road: "Trucks", rail: "Trains", air: "Airlines and air charter", sea: "Shipping lines", forwarding: "Freight forwarders", clearing: "Customs clearing agents", storage: "Warehouses", port: "Port services", airport: "Airports and cargo handling", repair: "Aircraft workshops", any: "Every company" };
export const PAPER_WHEN: Record<string, string> = { domestic: "for flights inside the country", cross_border: "when a border is crossed", dangerous_goods: "for dangerous goods" };
export const travels = (mode?: string) => ["road", "rail", "air", "sea"].includes(mode ?? "");
export const LOAD = { general: "General goods", refrigerated: "Cold or frozen", bulk: "Loose goods, such as grain or coal", containers: "Containers", vehicles: "Vehicles", livestock: "Live animals", oversize: "Very large or heavy loads", people: "People, by charter flight" };
export const HOW_OFTEN = { daily: "Every day", weekly: "Every week", monthly: "Every month", on_request: "When you ask" };
export const CARRIED_BY = { own: "The company itself, with its own equipment", partners: "Partners it hires" };
/** What a farm sells. The kind decides which rules and papers there are. */
export const PRODUCE = { vegetables: "Vegetables", fruit: "Fruit", grain: "Maize, beans and other grain", nuts: "Nuts", eggs: "Eggs", poultry: "Live chickens and other birds", livestock: "Cattle, sheep, goats or pigs", meat: "Meat", dairy: "Milk and dairy", honey: "Honey", plants: "Seedlings, plants and flowers", fibre: "Wool, cotton and hides", feed: "Hay and animal feed", processed: "Prepared food, such as jam or flour" };
export const UNIT: Record<string, [one: string, many: string]> = { kg: ["kg", "kg"], tonne: ["tonne", "tonnes"], bag: ["bag", "bags"], crate: ["crate", "crates"], box: ["box", "boxes"], bunch: ["bunch", "bunches"], tray: ["tray", "trays"], dozen: ["dozen", "dozen"], head: ["animal", "animals"], litre: ["litre", "litres"], bale: ["bale", "bales"], each: ["piece", "pieces"] };
export const QUALITY = { class_1: "Class 1", class_2: "Class 2", class_3: "Class 3", lowest: "Lowest class", unclassified: "Not classed", mixed: "Mixed" };
export const HARVEST = { once: "Once", weekly: "Every week", monthly: "Every month" };
export const HANDOVER = { collect: "The buyer collects", deliver: "The farmer delivers", both: "Collect or have it delivered" };
/** Industries are grouped, so people find theirs. The order is the order on the page. */
export const AREA: Record<string, string> = { land: "Land and sea", build: "Building and infrastructure", make: "Making and mining", move: "Moving and selling", people: "Health and learning", services: "Services, money and technology" };
export const FACT = { need: "What Africa needs", trade: "How it trades", law: "What the law asks", fraud: "Frauds to watch for" };
/** What a mining, oil or gas company does. The legal papers it needs depend on this. */
export const MINING_WORK = { own_minerals: "Minerals from its own mine", traded_minerals: "Mineral trading", mining_services: "Services for mines", blasting: "Blasting", mine_equipment: "Equipment for mines", precious_work: "Refining, cutting and jewellery making" };
export const OIL_GAS_WORK = { fuel_bulk: "Fuel in bulk", fuel_station: "Filling station", lpg: "Cooking and heating gas (LPG)", gas_installing: "Gas installation", fuel_storage: "Fuel storage and pipelines", oil_gas_services: "Services for depots, pipelines and rigs" };
export const EXTRACTIVE_WORK = { ...MINING_WORK, ...OIL_GAS_WORK };
export const EXTRACTIVE_FIELD = { mining: "Mining", oil_gas: "Oil and gas" };
export const MINERAL = { coal: "Coal", chrome: "Chrome", manganese: "Manganese", iron_ore: "Iron ore", limestone: "Limestone", sand_stone: "Sand and crushed stone", dimension_stone: "Granite, marble and slate", clay: "Clay", salt: "Salt", gypsum: "Gypsum", phosphate: "Phosphate", fluorspar: "Fluorspar", other_mineral: "Another mineral" };
export const FUEL = { petrol: "Petrol", diesel: "Diesel", paraffin: "Paraffin", fuel_oil: "Fuel oil", lpg: "Gas (LPG)", crude: "Crude oil" };
const { crude: _, ...sold } = FUEL, { lpg: __, ...bulk } = sold, { fuel_oil: ___, ...pumped } = sold;
/** What each kind of work can offer. The same list is in the backend, which refuses anything else. */
export const EXTRACTIVE_OFFERS: Record<string, Record<string, string>> = {
  own_minerals: MINERAL, traded_minerals: MINERAL, fuel_bulk: bulk, fuel_station: pumped, lpg: { lpg: FUEL.lpg }, fuel_storage: FUEL,
  mining_services: { exploration_drilling: "Exploration drilling", surveying: "Surveying", contract_mining: "Contract mining", crushing_screening: "Crushing and screening", washing_processing: "Washing and processing", laboratory: "Laboratory tests", maintenance: "Machine repair and maintenance", rehabilitation: "Repairing the land", safety_training: "Safety training", site_services: "Camps, catering and site services" },
  mine_equipment: { machines: "Machines", spare_parts: "Spare parts", protective_wear: "Protective clothing and gear", pumps_pipes: "Pumps and pipes", electrical: "Electrical equipment", tools_consumables: "Tools and supplies" },
  precious_work: { refining: "Refining", jewellery_making: "Jewellery making", diamond_cutting: "Diamond cutting", assaying: "Testing purity" },
  oil_gas_services: { tank_building: "Building tanks", tank_cleaning: "Cleaning tanks", depot_maintenance: "Depot maintenance", pipeline_work: "Pipeline work", inspection_testing: "Inspection and testing", clean_up: "Cleaning up spills", offshore_support: "Support at sea", laboratory: "Fuel tests", safety_training: "Safety training" },
};
export const offerLabels = (activity: string, offers: string[]) => offers.map((x) => EXTRACTIVE_OFFERS[activity]?.[x] ?? x).join(", ");
export const VOLUME = { tonnes: "tonnes", litres: "litres", cubic_metres: "cubic metres", kilograms: "kilograms" };
export const EXTRACTIVE_HANDOVER = { collect: "The buyer collects", delivered: "The seller delivers", both: "Collect or have it delivered" };
export const CURRENCIES = ["ZAR", "USD", "EUR", "GBP", "KES", "NGN", "GHS", "BWP", "NAD", "ZMW", "TZS", "UGX", "RWF", "XOF", "XAF", "EGP", "MAD", "ETB", "CNY", "INR", "JPY", "AED", "TRY", "BRL", "AOA", "BIF", "CDF", "CVE", "DJF", "DZD", "ERN", "GMD", "GNF", "KMF", "LRD", "LSL", "LYD", "MGA", "MRU", "MUR", "MWK", "MZN", "SCR", "SDG", "SLE", "SOS", "SSP", "STN", "SZL", "TND", "ZWG"].map((c) => ({ value: c, label: c }));
/** Where a merchant's own forms start: its country, and the money used there. */
export const homeOf = (o: { country_code?: string; international?: boolean } | undefined, countries: { code: string; currency: string }[]) => { const code = o?.international ? undefined : o?.country_code; return { country_code: code, currency: countries.find((c) => c.code === code)?.currency ?? "USD" }; };
export const READY: Record<string, { label: string; tone: Tone }> = { ready: { label: "Ready", tone: "good" }, expiring: { label: "Ready, expires soon", tone: "warn" }, check_date: { label: "Add an expiry date", tone: "warn" }, expires_first: { label: "Expires before closing", tone: "bad" }, expired: { label: "Expired", tone: "bad" }, missing: { label: "Missing", tone: "bad" }, each_bid: { label: "Do for each bid", tone: "info" } };
/** What a business can need, and how it is counted. The keys are the same as in services/api/app/routers/needs.py. */
export const NEED_KIND = { product: "A product or material", service: "A service", transport: "Transport for a load" };
export const NEED_UNIT: Record<string, [one: string, many: string]> = { kg: ["kg", "kg"], tonne: ["tonne", "tonnes"], litre: ["litre", "litres"], each: ["piece", "pieces"], m: ["metre", "metres"], m2: ["m²", "m²"], m3: ["m³", "m³"], hour: ["hour", "hours"], day: ["day", "days"], month: ["month", "months"] };
export const NEED_OFTEN = { once: "Once", weekly: "Every week", monthly: "Every month", seasonal: "Every season", yearly: "Every year" };
/** How far to look. Africa always comes first, also when a business looks everywhere. */
export const HOW_FAR = { abroad: "Africa first, then abroad", africa: "Only in Africa", country: "Only in the country where we need it" };
export const SEEN_BY = { matches: "Only businesses that fit", public: "Everybody, on our page", private: "Only our team. We do not compare it" };
export const GOAL = { find_buyers: "Find buyers", find_suppliers: "Find suppliers", export: "Sell in other countries", import: "Buy from other countries", find_partners: "Find partners", find_transport: "Find transport", find_investors: "Find investors", grow_capacity: "Produce more" };
/** How sure a reason for a match is. */
export const MATCH_WHY = { checked: "Checked by us.", said: "Said by the business.", official: "From an official source.", estimate: "Our estimate.", unknown: "Not known." };
export const WHY_NOT = { wrong_product: "It is something else", wrong_country: "Wrong country", wrong_amount: "Wrong amount", too_expensive: "Too expensive", not_trusted: "We do not trust them", other: "Another reason" };
export const DEAL_STAGE = { contacted: "Contacted", in_discussion: "Talking", negotiating: "Agreeing on terms", won: "Won", lost: "Lost", paused: "On hold", closed: "Closed" };
/** The money of a country, for the first choice in a form. Dollars when the list does not have it. */
export const currencyOf = (countries: { code: string; currency?: string | null }[], code: string): string => { const own = countries.find((c) => c.code === code)?.currency; return CURRENCIES.some((c) => c.value === own) ? own! : "USD"; };
export const needAmount = (n: { amount?: number | null; unit?: string | null; how_often?: string }) => n.amount && n.unit ? `${n.amount.toLocaleString("en-ZA")} ${NEED_UNIT[n.unit]?.[n.amount === 1 ? 0 : 1] ?? n.unit}${n.how_often && n.how_often !== "once" ? ` ${NEED_OFTEN[n.how_often as keyof typeof NEED_OFTEN].toLowerCase()}` : ""}` : "";
