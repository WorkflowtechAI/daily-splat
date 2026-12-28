"""Rules tests for splat.py. Stdlib only.

    python3 infra/test_splat.py

Every case below is a real location or title string a source returned on
2026-10-02, most of them a bug the first sample run shipped.
"""

import concurrent.futures
import contextlib
import importlib.util
import itertools
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("splat", ROOT / "splat.py")
splat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(splat)

WHERE = [
    # (location, remote flag, expected)
    ("Seattle, WA", False, "pnw"),
    ("US-CA-Menlo Park; US-WA-Bellevue", False, "pnw"),
    ("Bellevue, Washington; Chicago, Illinois", False, "pnw"),
    ("Portland, Oregon, USA", False, "oregon"),
    ("Boise, ID", False, "pnw"),
    # Listed in both states: Oregon's (2026-10-21, the page leans Portland).
    ("United States, Washington, Redmond; United States, Oregon, Hillsboro", False, "oregon"),
    ("Umatilla, Oregon, USA", False, "oregon"),
    ("US, Oregon, Hillsboro", False, "oregon"),
    ("Vancouver, WA", False, "oregon"),       # Portland metro
    ("Redmond, OR", False, "oregon"),
    ("Redmond, WA", False, "pnw"),
    ("US-OR-Remote", True, "oregon"),
    ("Salem, MA", False, "northeast"),
    ("Medford, MA", False, "northeast"),
    ("Oregon, WI", False, None),             # a Workday facet on 2026-10-21
    ("Vancouver, BC, Canada", False, None),
    ("Washington, DC", False, "south"),
    ("Washington D.C.", False, "south"),
    ("San Francisco, CA | New York City, NY | Washington, DC", False, "northeast"),
    ("Remote - US", False, "remote"),
    ("Remote U.S.", False, "remote"),
    (" -REMOTE, USA-", False, "remote"),
    ("Remote - Illinois, USA; Remote - Indiana, USA", False, "remote"),
    ("Remote · Portugal,  USA", True, "remote"),
    ("Remote · ", True, "remote"),
    ("Flexible / Remote", False, "remote"),
    ("Remote · anywhere", True, "remote"),
    ("Remote · United Arab Emirates", True, None),
    ("Remote · Latin America", True, None),
    ("Remote, Canada", False, None),
    ("Anywhere in Europe", True, None),
    ("NL-Amsterdam", True, None),           # Ashby isRemote on an onsite role
    ("New York City", True, "northeast"),
    ("San Francisco", False, None),
    ("PL-Warsaw-Lixa C", True, None),
    # Read as PNW on 2026-10-03, none of them are:
    ("USA-DC-Washington (remote)", True, "remote"),
    ("USA, DC, Washington (935 Pennslyv Ave NW), United States (remote)", True, "remote"),
    ("Wash, 213 Washington St., Newark, NJ, United States", False, "northeast"),
    ("NY OR US Remote, US", True, "remote"),
    ("Portland, ME", False, "northeast"),
    # And these are:
    ("US-WA-Spokane-AD WA (WA019), United States", False, "pnw"),
    ("Seattle, WA | Washington, DC", False, "pnw"),
    ("Keyport, Washington, United States", False, "pnw"),
    ("Hillsboro, OR 97124", False, "oregon"),
    ("Remote - Seattle", True, "pnw"),
    # A Foorilla US-only query row with a bare city, after the source tags it.
    ("San Francisco (remote) · United States", True, "remote"),
    # City names inside other words, or namesakes, shown as Oregon or PNW on 2026-11-07:
    ("Jerusalem, Israel", False, None),
    ("USA, CA, Camp Pendleton (Bldg 110203), United States", False, None),
    ("US - Trenton, NJ (TDY)", False, "northeast"),
    ("Richland County", False, None),
    ("Tel Aviv, Israel; Portland, OR", False, "oregon"),
    # And the real ones still are:
    ("Salem | DOJ | Justice Building", False, "oregon"),
    ("Pendleton, OR", False, "oregon"),
    ("Bend", False, "oregon"),
    ("Renton, WA", False, "pnw"),
    ("Richland, WA", False, "pnw"),
    # A bare city or state name beside another state's code or name is a namesake
    # there. Read as Oregon or WA/ID until 2026-12-17:
    ("Winston-Salem, NC", False, "south"),
    ("Portland, TX", False, "south"),
    ("Astoria, NY", False, "northeast"),
    ("Hillsboro, TX", False, "south"),
    ("Salem, NJ", False, "northeast"),
    ("Washington, PA", False, "northeast"),
    ("Washington, NC", False, "south"),
    ("Richland, SC", False, "south"),
    ("North Richland Hills, TX", False, "south"),
    ("South Bend, IN", False, None),
    ("Hillsboro, Texas", False, "south"),
    ("Oregon, Ohio", False, None),
    ("Port Washington, NY, United States", False, "northeast"),
    ("Fort Washington, MD", False, "south"),
    ("Fort Washington, PA", False, "northeast"),
    ("Fort Washington Medical Center, United States", False, None),
    ("Washington, Minnesota, UNITED STATES", False, None),
    ("Rolls-Royce Motor Cars Washington, Sterling, VA 20166", False, "south"),
    ("Astoria, New York, USA", False, "northeast"),
    # A few words between the PNW name and the other state (AT&T on Foorilla,
    # 2026-12-17), and USAJOBS's "City, New York".
    ("Washington Park, Arizona, UNITED STATES", False, "southwest"),
    ("Altamonte Springs, FL, United States; Washington Park, Florida, UNITED STATES", False, "south"),
    ("Washington Township, New Jersey", False, "northeast"),
    ("North Richland Hills, Texas", False, "south"),
    ("Idaho Springs, Colorado", False, None),
    ("Medford, New York", False, "northeast"),
    ("Astoria, New York", False, "northeast"),
    ("Seattle or Austin, Texas", False, "pnw"),
    # ", Washington" with another state's code after it is the town (Lithia, 2026-12-17).
    ("Suburban Ford of Romeo, Washington, MI 48095", False, None),
    ("Store 12, Washington, PA 15301", False, "northeast"),
    ("Office, Washington, NC 27889", False, "south"),
    ("Seattle, Washington in person", False, "pnw"),
    # Another state leading the segment before a dash (Foorilla, 2026-12-17).
    ("WI-West Bend\nUS-WI-Madison, United States", False, None),
    ("WI-West Bend", False, None),
    ("US - Texas - North Richland Hills", False, "south"),
    ("US-OR-Portland", False, "oregon"),
    ("New York, New York, USA; Seattle, Washington, USA; Astoria, New York, USA", False, "pnw"),
    # A leading state code is a code.
    ("WA, United States", False, "pnw"),
    ("OR, United States", False, "oregon"),
    ("AK, United States; WA, United States; OR, United States", True, "oregon"),
    # And these stay PNW: a city list, a code beside the city, "City, State".
    ("New York, San Francisco, Seattle, Chicago", False, "pnw"),
    ("San Francisco, Seattle, New York, US - Remote", False, "pnw"),
    ("SF, NY, Seattle, Remote", False, "pnw"),
    ("Seattle, WA or Austin, TX", False, "pnw"),
    ("Hillsboro, Oregon or Austin, Texas", False, "oregon"),
    # Another state's code claims only the city it is tied to, never a city listed
    # beside it (review, 2026-12-17: these read as South or nothing).
    ("Seattle or Austin, TX", False, "pnw"),
    ("Portland or Austin, TX", False, "oregon"),
    ("Seattle / Austin, TX", False, "pnw"),
    ("Bellevue / Arlington, VA", False, "pnw"),
    ("New York, NY or Seattle", False, "pnw"),
    ("San Francisco, CA, Seattle", False, "pnw"),
    ("Albany or Austin, TX", False, "south"),
    ("Albany, NY", False, "northeast"),
    ("Port Washington, NY", False, "northeast"),
    ("Vancouver, BC", False, None),
    ("ASTORIA, NY", False, "northeast"),
    ("US-TX-Portland", False, "south"),
    ("Kent, Washington, USA", False, "pnw"),
    # The new regions (2026-12-17): by state code, state name, DC, or a big city.
    ("Dallas, TX", False, "south"),
    ("Austin, Texas, USA", False, "south"),
    ("US-GA-Atlanta", False, "south"),
    ("TX, United States", False, "south"),
    ("Lubbock, TX, United States; Plainview, TX, United States", False, "south"),
    ("Herndon, VA 20171", False, "south"),
    ("Meridian, MS", False, "south"),
    ("Salem, VA", False, "south"),
    ("Boston", False, "northeast"),
    ("New York, NY (HQ); San Francisco, CA", False, "northeast"),
    ("Brooklyn, NY, United States; Queens, NY, United States", False, "northeast"),
    ("Florida, NY", False, "northeast"),           # a code outranks a name
    ("Indiana, PA", False, "northeast"),
    # A state named beside another state's code counts (review, 2026-12-17: dropped).
    ("Austin, Texas or Denver, CO", False, "south"),
    ("Atlanta, Georgia or Chicago, IL", False, "south"),
    ("Denver, CO, Atlanta, Georgia", False, "south"),
    ("DELAWARE, OH", False, None),
    ("US-OH-Delaware", False, None),
    ("Delaware OH 43015", False, None),
    ("Phoenix, AZ", False, "southwest"),
    ("Albuquerque, New Mexico", False, "southwest"),
    ("Santa Fe, New Mexico, USA", False, "southwest"),
    ("Sparks, Nevada, USA", False, "southwest"),
    ("Las Vegas", False, "southwest"),
    # DC is South, in every shape, and never Washington State.
    ("Washington, DC, United States", False, "south"),
    ("Washington, D.C.", False, "south"),
    ("District of Columbia", False, "south"),
    ("USA-DC-Washington", False, "south"),
    # The DC area by names with no state (review, 2026-12-17: read as WA/ID).
    ("Washington Navy Yard", False, "south"),
    ("Greater Washington", False, "south"),
    ("Washington Metropolitan Area", False, "south"),
    ("Washington Dulles", False, "south"),
    ("Washington", False, "pnw"),
    ("Seattle, Washington", False, "pnw"),
    # Bare names that are also Oregon, Washington or Idaho towns need their state.
    ("Dallas", False, None),
    ("Dallas, Oregon", False, "oregon"),
    ("Dallas | Polk County, Oregon", False, "oregon"),
    ("Albany", False, None),
    ("Springfield", False, None),
    ("Phoenix, Oregon", False, "oregon"),
    ("Durham, OR", False, "oregon"),
    ("Austin, MN", False, None),
    # A town's code is OR in capitals; "or" between two towns lists them.
    ("Albany, OR", False, "oregon"),
    ("Springfield, Oregon", False, "oregon"),
    ("Redmond OR 97756", False, "oregon"),
    ("Springfield or Boston", False, "northeast"),
    ("Albany or Atlanta", False, "south"),
    ("Redmond or Austin", False, "pnw"),
    # Oregon, then WA/ID, then northeast, south, southwest, whatever the order listed.
    ("New York, NY; Seattle, WA", False, "pnw"),
    ("Austin, TX; Seattle, WA", False, "pnw"),
    ("New York, NY; Portland, OR", False, "oregon"),
    ("Hillsboro, OR; Austin, TX; Morrisville, NC", False, "oregon"),
    ("Atlanta, GA; New York, NY", False, "northeast"),
    ("Phoenix, AZ; Dallas, TX", False, "south"),
    # Remote stays remote when it names a new-region place; on-site places there are local.
    ("Remote - Texas", False, "remote"),
    ("Remote, NEW YORK", False, "remote"),
    ("Dallas, TX (remote) · United States", True, "remote"),
    ("Washington, DC, US (remote)", True, "remote"),
    ("Work from home, VA, United States (remote)", True, "remote"),
    ("Remote · Austin, TX", True, "remote"),
    ("Remote - Dallas; Remote - Houston", False, "remote"),
    ("Remote, USA; Phoenix, AZ", False, "remote"),
    ("Austin, TX; Remote - Canada", False, "south"),
    # A bare "Remote" beside a US place is remote whether the state is a code or a name.
    ("Austin, Texas; Remote", False, "remote"),
    ("Austin, TX; Remote", False, "remote"),
    ("Remote; Austin, TX", False, "remote"),
    ("Remote | Austin, TX", False, "remote"),
    ("Boston, MA; Remote", False, "remote"),
    ("Remote; Washington D.C.; Atlanta; Boston", True, "remote"),
    ("Austin, TX, United States", True, "remote"),   # the flag, and the text names the country
    ("Remote - Seattle; Remote - Texas", False, "pnw"),
    # Codes that are also countries' codes, and places abroad.
    ("Berlin, DE", False, None),
    ("Munich, DE", True, None),
    ("Buenos Aires, AR", False, None),
    ("Casablanca, MA", False, None),
    ("Baku, AZ", False, None),
    ("Tbilisi, Georgia", False, None),
    ("United Kingdom, Edinburgh, SC, Freer", False, None),
    # No state code counts in a segment that names a country abroad (review,
    # 2026-12-17: these read as South). A country's name as the coded town is the town.
    ("Bogota, DC, Colombia", False, None),
    ("Chennai, TN, India", False, None),
    ("Maceio, AL, Brazil", False, None),
    ("Campo Grande, MS, Brazil", False, None),
    ("Mexico, NY", False, "northeast"),
    ("Poland, ME", False, "northeast"),
    ("Canada, KY", False, "south"),
    ("Berlin, CT", False, "northeast"),           # a city abroad drops only country-shaped codes
    ("Mexico City, Mexico", False, None),
    ("London, England", False, None),
    ("Durham, England", False, None),
    # LA is Los Angeles in a city list, Louisiana after a city name.
    ("SF, LA, NYC", False, "northeast"),
    ("SF, LA", False, None),
    ("Baton Rouge, LA", False, "south"),
    ("River Bend, LA", False, "south"),
    ("New Orleans, LA 70112", False, "south"),
    # State names as streets, as towns, and inside other names.
    ("1600 Pennsylvania Ave NW", False, None),
    ("New York Avenue, Portland, OR", False, "oregon"),
    ("Nevada, Missouri, USA", False, None),
    ("Delaware, OH", False, None),
    ("Virginia, MN", False, None),
    ("Kansas City, MO", False, None),
    ("Arkansas", False, "south"),
    ("New England", False, None),
    # Letters re.I folds and str.lower() keeps: a KeyError here stopped the run
    # (review, 2026-12-17). The name reads as the state the pattern matched.
    ("Vİrginia", False, "south"),
    ("Texaſ", False, "south"),
    ("Louısıana", False, "south"),
    ("Maſſachusetts", False, "northeast"),
    ("Austin, Texaſ", False, "south"),
    ("Indian Trail, NC", False, "south"),
]

# regions(): every local zone a local row names, when more than its where. A new
# region counts only from a segment that does not say remote (2026-12-17).
REGIONS = [
    # (location, remote flag, expected)
    ("Seattle, WA; Austin, TX", False, ["pnw", "south"]),
    ("Remote - Seattle, WA; Remote - Austin, TX", False, []),
    ("Seattle | Remote - Texas", False, []),
    ("California, USA, Remote; Colorado, USA, Remote; Oregon, USA, Remote; Texas, USA, Remote; "
     "Washington, USA, Remote", False, ["oregon", "pnw"]),
    ("California, USA, Remote; Massachusetts, USA, Remote; New York, USA, Remote; Washington, USA, Remote",
     False, []),
    ("Hybrid @ Bellevue or Remote @ Florida", False, []),
    ("Hillsboro, OR; Austin, TX; New York, NY", False, ["oregon", "northeast", "south"]),
    ("Remote - Texas", False, []),
    ("Austin, TX", False, []),
    # A code claims its own city only, so the city listed beside it counts too.
    ("Seattle or Austin, TX", False, ["pnw", "south"]),
    ("Portland or Austin, TX", False, ["oregon", "south"]),
    ("Seattle / Austin, TX", False, ["pnw", "south"]),
    ("Bellevue / Arlington, VA", False, ["pnw", "south"]),
    ("New York, NY or Seattle", False, ["pnw", "northeast"]),
    ("San Francisco, CA, Seattle", False, []),
    ("Winston-Salem, NC", False, []),
    # A state's name counts beside another state's code: the union of both.
    ("Seattle, WA or Austin, Texas", False, ["pnw", "south"]),
    ("Austin, Texas, Seattle, WA", False, ["pnw", "south"]),
    ("New York, New York or Seattle, WA", False, ["pnw", "northeast"]),
    ("Austin, Texas or Denver, CO", False, []),
    # A remote job, by its flag or its words, never shows under a new region
    # (review, 2026-12-17: Providence's remote postings showed under South).
    ("WA, United States; CA, United States; AK, United States; TX, United States; MT, United States; "
     "OR, United States; NM, United States", True, ["oregon", "pnw"]),
    ("Portland, OR, United States; AK, United States; WA, United States; TX, United States", True, ["oregon", "pnw"]),
    ("San Francisco; New York City; Seattle; US - Remote", False, []),
    ("Seattle, WA; Austin, TX; Remote", False, []),
    ("Seattle, WA; Austin, TX", True, ["pnw", "south"]),   # a flag on cities is not trusted
]

# also_remote(): a remote job shown under Oregon or WA/ID, so the Remote filter finds it.
ALSO_REMOTE = [
    # (location, remote flag, expected)
    ("US-OR-Remote", True, True),
    ("WA, United States; TX, United States; OR, United States", True, True),
    ("Renton, WA, United States; WA, United States", True, True),
    ("Seattle | Remote - Texas", False, True),
    ("Hybrid @ Bellevue or Remote @ Florida", False, True),
    ("Seattle, WA", False, False),
    ("Seattle, WA", True, False),
    ("Seattle, WA; Austin, TX", False, False),
    ("Remote - US", False, False),
    ("Austin, TX; Remote", False, False),
]

MONEY = [
    ((120000, 160000, "/yr"), "$120K–$160K/yr"),
    ((17, 20, "/yr"), "$17–$20/hr"),   # an hourly range in a yearly field
    ((None, None, "/yr"), None),
]

ASHBY_PAY = [
    ("$207K – $244K • Offers Equity • This role is also eligible for medical benefits, 401(k) plan, and other company perk programs.",
     "$207K – $244K"),
    ("$175K – $325K • Offers Equity • Multiple Ranges", "$175K – $325K"),
    ("$120K – $150K", "$120K – $150K"),
    ("Offers Equity", None),
    (None, None),
]

# RemoteOK's API sent these garbled on 2026-11-14 (UTF-8 read as Latin-1); the rest
# is real text that has to come through untouched.
MOJIBAKE = [
    ("Senior Software Engineer â\u0080\u0094 Kubernetes Control Plane", "Senior Software Engineer — Kubernetes Control Plane"),
    ("ML Inference Engineer â\u0080\u0093 Terminal-Bench Task Designer", "ML Inference Engineer – Terminal-Bench Task Designer"),
    ("MÃ¼nchen", "München"),
    ("Ciudad de MÃ©xico, Mexico", "Ciudad de México, Mexico"),
    ("Sothebyâ\u0080\u0099s", "Sotheby’s"),
    ("Ù\u0085Ø³Ù\u0082Ø·, Ø¹Ù\u0085Ø§Ù\u0086", "مسقط, عمان"),
    ("Cloud Engineer â€” Remote", "Cloud Engineer — Remote"),   # the cp1252 view
    ("CafÃ© Ã‰quipe", "Café Équipe"),
    ("ÃƒÂ©tÃƒÂ©", "été"),               # garbled twice
    ("Engineer — MÃ¼nchen", "Engineer — München"),                   # real dash, garbled city
    ("Château", "Château"), ("Zürich", "Zürich"), ("Señor Analyst", "Señor Analyst"),
    ("São Paulo", "São Paulo"), ("Kraków, Poland", "Kraków, Poland"), ("Straße", "Straße"),
    ("“OLÉ” Security Team", "“OLÉ” Security Team"), ("ZÜRICH–GENEVA", "ZÜRICH–GENEVA"),
    ("SÃO PAULO", "SÃO PAULO"), ("Data Engineer — Remote", "Data Engineer — Remote"),
    ("東京 · Remote", "東京 · Remote"), ("Engineer 🚀", "Engineer 🚀"), ("Plain ASCII", "Plain ASCII"), ("", ""),
    # Real text shaped like UTF-8 bytes, with no sure sign of mojibake: left alone
    # (review, 2026-11-14; without the sign check each of these decoded as bytes).
    ("RESPONSABLE QUALITÉ H/F", "RESPONSABLE QUALITÉ H/F"), ("SOCIÉTÉ GÉNÉRALE", "SOCIÉTÉ GÉNÉRALE"),
    ("Responsable Qualité – Lyon", "Responsable Qualité – Lyon"), ("«ÉTÉ» Security", "«ÉTÉ» Security"),
    ("NESTLÉ® Purina", "NESTLÉ® Purina"), ("Hauptstraß 12, Berlin", "Hauptstraß 12, Berlin"),
    ("Straß­e", "Straß­e"), ("“¡olé’” Team", "“¡olé’” Team"), ("Ü±5%", "Ü±5%"),
]

AGENCY = [
    ("TEK Systems", True), ("TEKsystems", True), ("Bright Vision Technologies", True),
    ("Robert Half", True), ("Insight Global", True),
    ("Cambia Health Solutions", False), ("Tektronix", False), ("Modis Inc", True), ("Systematic Inc", False),
]

FEDERAL = [
    ("Peraton", True), ("General Dynamics Information Technology", True), ("CACI International Inc", True),
    ("ECS", True), ("Leidos", True),
    ("Huntington National Bank", False), ("Specsavers", False), ("Microsoft", False), ("Deloitte", False),
]


def check_fold_remote_twins() -> int:
    def p(where, posted=None):
        return {"where": where, "posted": posted}
    cands = {"cisco|senior security engineer|pnw": p("pnw"),
             "cisco|senior security engineer|remote": p("remote", "2026-11-05"),
             "acme|sre|remote": p("remote"),
             "acme|sre ii|oregon": p("oregon")}
    folded = splat.fold_remote_twins(cands)
    want = {"cisco|senior security engineer|pnw": {"where": "pnw", "posted": "2026-11-05", "also_remote": True},
            "acme|sre|remote": {"where": "remote", "posted": None},
            "acme|sre ii|oregon": {"where": "oregon", "posted": None}}
    if folded != 1 or cands != want:
        print(f"fold_remote_twins -> {folded}, {cands!r}")
        return 1
    return 0

TRACK = [
    # Oregon public-sector and local titles the rules dropped on 2026-10-21.
    ("Information Systems Specialist 5", "eng"),
    ("DDS IT User Support Analyst (Information System Support Specialist 4)", "eng"),
    ("Information Technology Manager 2", "eng"),
    ("Senior IT Oversight Analyst", "eng"),
    ("Senior Database Administrator", "eng"),
    ("Senior Network Engineeer", "eng"),
    ("Senior Information Risk Officer", "cyber"),
    ("Part Time Faculty Interest Pool - Computer Information Systems", None),
    ("Software Developer", None),
    # Providence's "IS" (Information Services) department tag, 2026-10-21.
    ("IS Customer Support Technician - On Site", "eng"),
    ("IS Support Administrator - On Site", "eng"),
    ("Senior Security Engineer IS - Identity and Access Management, Remote", "cyber"),
    ("Data Engineer I IS - Remote", None),
    ("Customer Support Technician", None),
    ("Advanced Specialty Staff RN - Medical Forensic", None),
    ("Dispatcher - Security", None),
    ("Engineer, Senior, Site and Database Reliability", "eng"),   # TriMet
    ("Database Marketing Manager", None),
    ("Staff Security Engineer - Engineer", "cyber"),
    ("Manager, MDR & Threat Hunting", "cyber"),
    # Product SWE is out: "mostly SWE roles, not infosec" (the cabal, 2026-10-03).
    ("Senior Software Engineer, Backend", None),
    ("Member of Technical Staff", None),
    ("Frontend Software Engineer, Codex App", None),
    ("Senior Machine Learning Engineer", None),
    ("iOS Software Engineer, Consumer Engineering", None),
    ("Site Reliability Engineer", "eng"),
    ("Senior Cloud Infrastructure Engineer", "eng"),
    ("Network Engineer III", "eng"),
    ("Systems Administrator, Linux", "eng"),
    ("Sr. Security Engineer (Detection)", "cyber"),
    ("SOC Analyst II", "cyber"),
    # Entry-lane titles: support and sysadmin count as infra & IT.
    ("Help Desk Technician, Tier 1", "eng"),
    ("IT Support Specialist", "eng"),
    ("Technical Support Engineer", "eng"),
    ("Junior Systems Administrator", "eng"),
    ("Desktop Support Analyst", "eng"),
    ("Data Center Technician", "eng"),
    ("NOC Technician", "eng"),
    ("Customer Support Specialist", None),
    ("Customer Service Representative", None),
    ("Fiber Technician", None),
    ("Data Platform Engineer", None),
    ("ML Platform Engineer", None),
    ("Software Engineer - E-commerce Recommendation Infrastructure", None),
    ("Data Security Engineer", "cyber"),
    ("Information System Security Officer (ISSO)", "cyber"),
    ("Privacy Operations Lead", "cyber"),
    ("Strategic Sourcing Manager, Engineering Technology & Software", None),
    ("Sr. Manager, Electrical Engineer - Data Centers", None),
    ("Security Officer", None),
    ("Account Executive, Security", None),
    # Since 2026-11-03 these are the PM track (see TRACK_PM), not out and not cyber.
    ("Senior Product Manager, Platform", "pm"),
    ("Technical Program Manager - Security", "pm"),
    ("Product Security Manager", "cyber"),
    ("Scrum Master", None),
    # Shift hours and the TPM chip are not project managers (2026-11-03 review):
    # these read as they did before the PM track.
    ("SOC Analyst - Swing Shift 3 PM - 11 PM", "cyber"),
    ("NOC Technician (Nights 7 PM - 7 AM)", "eng"),
    ("Help Desk Analyst - AM/PM Shifts", "eng"),
    ("IT Support Technician - 2nd Shift (2:30 PM - 11 PM)", "eng"),
    ("Data Center Technician, Night Shift (6 PM - 6 AM)", "eng"),
    ("Service Desk Analyst - 2nd Shift (2:00PM - 10:30PM)", "eng"),
    ("Firmware Security Engineer - TPM", "cyber"),
    ("TPM Engineer", None),
    ("Delivery Manager, Cloud", "eng"),                 # not a PM; Infra & IT as before
    # "PM" or a PM team name that is not the job (the third review).
    ("SOC Supervisor - PM", "cyber"),
    ("Network Operations Center Supervisor - PM/Nights", "eng"),
    ("Data Center Operations Manager - PM", "eng"),
    ("PM Security Officer", None),
    ("SAP PM/EAM Functional Lead", None),
    ("TPM Facilitator", None),
    ("Systems Administrator, Project Management Tools", "eng"),
    ("Technical Writer, Product Management", None),
    ("Help Desk Lead (2 PM - 10 PM)", "eng"),            # only CLOCK keeps this one out of pm
    ("Semiconductor Equipment Engineer", None),
    ("Sr. Design Validation Product Engineer, DEG", None),
    # Software supply chain security (group chat, 2026-11-18). The security
    # word carried the first two before; the last two name none.
    ("Engineer III, Supply Chain Source, Product Security (Remote)", "cyber"),   # CrowdStrike
    ("Senior Engineer, Software Supply Chain Security", "cyber"),
    ("Software Supply Chain Engineer", "cyber"),
    ("Staff Software Engineer, Software Supply Chain", "cyber"),
    ("Supply Chain Engineer", None),                     # a manufacturer's
]

# Titles Foorilla filed under its infosec topics, where the title alone is not
# enough. The rule lets a role-shaped title through; Jev makes the real call.
TRACK_SEC_TOPIC = [
    # A security vendor's sales engineers are the SE track since 2026-11-10.
    ("Principal Solutions Engineer", "se"),
    ("Sr Solution Architect- Sec", "se"),                 # CDW, cyber until 2026-11-10
    ("Solutions Architect", "se"),
    ("Security Engineer III", "cyber"),
    ("Mid-Level Data Engineer", "cyber"),
    ("Account Executive", None),
    # A PM under the infosec topics is a security PM (2026-11-03), not cyber.
    ("Product Manager", "pm"),
    ("Program Lead", "pm"),
    ("Marketing Program Manager", None),
]

# The PM track (2026-11-03): (title, tech employer, expected). A PM title counts
# when it names technology work, or when the source is a tech employer's board.
TRACK_PM = [
    ("IT Project Manager", False, "pm"),
    ("Technical Program Manager", False, "pm"),
    ("Sr. TPM, Cloud Infrastructure", False, "pm"),
    ("Security Program Manager", False, "pm"),
    ("Product Owner - Identity Platform", False, "pm"),
    ("Associate Product Manager, Data", False, "pm"),
    ("Project Coordinator - Information Technology", False, "pm"),
    ("Clinical Applications Project Manager - Epic", False, "pm"),   # healthcare IT, despite "clinical"
    ("Senior Product Manager, Payments", True, "pm"),                # at Stripe
    ("Senior Product Manager, Payments", False, None),               # at a bank, the title has to say so
    ("Program Manager", True, "pm"),
    ("Program Manager", False, None),
    ("Product Manager, Footwear", False, None),                      # Nike
    ("Construction Project Manager", True, None),
    ("Infrastructure Construction Project Manager", False, None),
    ("Physical Security Program Manager", False, None),
    ("Marketing Program Manager", True, None),
    ("Clinical Program Manager", False, None),
    ("Facilities Project Manager - Data Center", False, None),
    ("Product Marketing Manager, Security", True, None),
    ("Scrum Master", True, None),
    ("Agile Coach", True, None),
    ("Director, Program Management", True, "pm"),                     # track yes; rule_level drops it
    # The 2026-11-03 review. Security words count as technology at any employer
    # (these were cyber, or dropped, before the fix).
    ("IAM Product Owner", False, "pm"),
    ("Product Owner, SIEM", False, "pm"),
    ("Program Lead, Vulnerability Management", False, "pm"),
    ("SOC Program Manager", False, "pm"),
    ("GRC Program Manager", False, "pm"),
    # Nothing outranks construction, marketing, sales or scrum.
    ("Construction Project Manager - Cloud Data Centers", True, None),
    ("Cloud Marketing Program Manager", True, None),
    ("Software Sales Program Manager", True, None),
    ("IT Project Manager / Scrum Master", False, None),
    # Healthcare IT without the word Epic.
    ("Clinical Informatics Project Manager", False, "pm"),
    ("Clinical Applications Project Manager", False, "pm"),
    ("Cerner Project Manager", False, "pm"),
    ("Nursing Informatics Project Manager", False, "pm"),
    # Amazon is not a tech source; its technical PMs say so.
    ("Sr. Program Manager, Perishable Distribution Strategy, Worldwide Grocery Stores (WWGS) Logistics", False, None),
    ("Sr. Product Manager - Tech, Alexa Shopping", False, "pm"),
    ("PM-T, Ads Measurement", False, "pm"),
    # A tech employer's non-technology PM.
    ("Supply Chain Program Manager, Memory & Storage", True, None),
    # Team names are a PM job only with no other job noun.
    ("Senior Manager, Product Management", True, "pm"),
    ("Software Engineer, Project Management Tools", True, None),
    # The second review (2026-11-03).
    # Other NOT_ROLE words give way to a technology word; construction and the like do not.
    ("Senior Product Manager, Manufacturing Cloud", True, "pm"),
    ("Cloud Data Warehouse Program Manager", False, "pm"),
    ("IT Project Manager - Manufacturing Systems", False, "pm"),
    ("IT Program Manager, ServiceNow Field Service Management", False, "pm"),
    ("Industrial Cybersecurity Program Manager", False, "pm"),
    ("Cybersecurity Program Manager - Electrical Grid", False, "pm"),
    ("IT Project Manager / Business Analyst", False, "pm"),
    ("Software Program Manager - Linux Drivers", False, "pm"),
    ("Data Loss Prevention Program Manager", False, "pm"),
    ("Epic Project Manager (RN preferred)", False, "pm"),
    ("Clinical Application Project Manager", False, "pm"),
    ("Clinical Program Manager, Digital Health", False, None),           # care program; "digital" is not health IT
    ("Behavioral Health Program Manager", False, None),
    # A tech employer's product managers build software, whatever the domain.
    ("Senior Product Manager, Real Estate Transactions", True, "pm"),     # Zillow
    ("Senior Product Manager, Workforce Management", True, "pm"),         # Salesforce
    ("Product Manager, Shipping & Logistics", True, "pm"),                # OfferUp
    # Words that only look like technology in a PM title.
    ("Knowledge Management Program Manager", False, None),
    ("Food Insecurity Program Coordinator", False, None),
    ("Food Security Program Manager", False, None),
    ("Breast and Cervical Cancer Early Detection Program Manager", False, None),
    ("Leak Detection and Repair Program Manager", False, None),
    ("Forensic Evaluation Program Manager", False, None),
    ("Vulnerable Populations Program Manager", False, None),
    ("Behavioral Threat Assessment Program Manager", False, None),
    ("Product Manager - Windows & Doors", False, None),
    ("Surgical Tech Program Manager", False, None),
    ("Mobile Crisis Program Manager", False, None),
    ("Provider Network Program Manager", False, None),
    ("Behavioral Health Integration Program Manager", False, None),
    # TPMs working in Engineering or on a Developer Platform are still TPMs.
    ("Sr. TPM - Data Engineering", False, "pm"),
    ("TPM, Developer Infrastructure", False, "pm"),
    ("Senior PM, Developer Platform", False, "pm"),
    ("Sr. TPM, Platform Engineering", False, "pm"),
    ("Senior TPM, Cloud Architecture", False, "pm"),
    ("Engineering Program Management Lead", False, "pm"),
    ("TPM - Security Engineering", False, "pm"),
    # PMO roles are PM roles.
    ("IT PMO Analyst", False, "pm"),
    ("Project Management Analyst, IT", False, "pm"),
    ("Program Management Analyst, Cybersecurity", False, "pm"),
    # The TPM chip and maintenance, beside any job noun.
    ("Hardware Security Specialist - TPM", False, "cyber"),          # the chip; cyber as before
    ("TPM Specialist", True, None),
    ("TPM Coordinator", True, None),
    # The third review: engineering disciplines, and words with a non-IT sense.
    ("Engineering Project Manager - Public Works", False, None),
    ("Electrical Engineering Project Manager", False, None),
    ("Engineering Program Manager", False, "pm"),
    ("Aviation Security Program Manager", False, None),
    ("Security Officer - Swing/PM", False, None),
    ("Financial Security Program Manager", False, None),
    ("Energy Storage Program Manager", False, None),
    ("Green Infrastructure Program Manager", False, None),
    ("Technical Assistance Program Manager", False, None),
    ("Records and Information Management Program Manager", False, None),
    ("Network Development Program Manager", False, None),
    ("Executive Business Partner, Product Management", True, None),
    ("Product Managers - Cloud Security", False, "pm"),
    ("Security Program Managers", False, "pm"),
    ("Security TPM", False, "pm"),
    # A TPM outranks an operations word; a plain program manager does not (Amazon, live 2026-11-03).
    ("Principal Technical Program Manager, Customer Logistics Security (CLS)", False, "pm"),
    ("Senior Program Manager, Business Operations, Customer Logistics Security (CLS)", False, None),
]

# The SE track (2026-11-10): (title, sa employer, expected). sa employer: a
# technology employer's own board or Amazon's, where a solutions architect sells.
# Jev confirms every se row; these are what the rules propose.
TRACK_SE = [
    ("Sales Engineer", False, "se"),                      # whatever it sells; Jev decides
    ("Senior Sales Engineer - Enterprise", False, "se"),
    ("Channel Sales Engineer", False, "se"),
    ("Sales Engineer I", False, "se"),
    ("Pre-Sales Solutions Architect", False, "se"),
    ("Presales Solutions Engineer - SecOps/SIEM", False, "se"),
    ("Solutions Engineer", False, "se"),
    ("Associate Solutions Engineer", False, "se"),
    ("Solution Consultant - Marketing Cloud", False, "se"),   # "marketing" gives way to "cloud"
    ("Sales Engineering Manager, West", False, "se"),
    ("Industrial Cybersecurity Sales Engineer", False, "se"),
    ("Customer Engineer, Security, Google Cloud", False, "se"),
    # Solutions architects sell on a vendor's board or when the title names the sale.
    ("Solutions Architect", True, "se"),
    ("Partner Solutions Architect, Global Partner Development", True, "se"),
    ("Senior Networking SA, AWS Security & Networking - North America", True, "se"),
    ("Sr. Manager, Solutions Architecture - Communication Developer Services", True, "se"),
    ("Senior Solutions Architect, AI Infrastructure", True, "se"),           # NVIDIA, Infra & IT until 2026-11-10
    ("Partner Solutions Architect", False, "se"),
    ("Solutions Architect", False, None),                 # a bank's or an agency's own systems: as before
    ("Enterprise Solutions Architect", False, None),
    ("Cloud Solutions Architect", False, "eng"),          # as before
    ("Principal Infrastructure Solutions Architect", False, "eng"),
    # Not technology sales engineers, or not sales engineers.
    ("Sales Engineer, HVAC Systems", False, None),
    ("Inside Sales Engineer - Industrial Automation", False, None),
    ("Mechanical Sales Engineer", False, None),
    # "Technical" in "Technical Sales" is the job's name, not a technology (branch review).
    ("Technical Sales Engineer - Industrial Valves", False, None),
    ("Technical Sales Specialist - Industrial Coatings", False, None),
    ("Technical Sales Engineering Manager - Industrial", False, None),
    ("Technical Sales Engineer - Industrial Cybersecurity", False, "se"),
    ("Technical Sales Engineer", False, "se"),
    ("Sales Engineer - Physical Security", False, None),
    ("Recruiter, Sales Engineering", False, None),
    ("Technical Recruiter - Sales Engineering", True, None),
    ("Account Executive, Security", False, None),
    ("Customer Engineer", False, None),
    ("Customer Engineer - Field Service", False, None),
    ("Delivery Consultant - Application Modernization, AWS Professional Services", True, None),
    ("Sr. Technical Account Manager, Sr. TAM", True, None),
    ("SAS Programmer", True, None),
    ("Solutions Engineering Program Manager", False, "pm"),   # a PM first
    # The vendors' other names for a sales engineer read as before; Jev may move them (APPLY_JEV).
    ("Systems Engineer - Enterprise", True, "eng"),
    ("Principal Security Field Engineer", True, "cyber"),
]

# In an SE title "Architect" is the job, not the grade.
LEVEL_SE = [
    ("Solutions Architect", "mid"),
    ("Senior Solutions Architect", "senior"),
    ("Principal Solutions Architect, Strategic Accounts", "staff"),
    ("Senior Account SA, AGS Tech", "senior"),
    ("Sales Engineer", "mid"),
    ("Sales Engineer I", "entry"),
    ("Sales Engineering Manager", "senior"),
    ("Director, Sales Engineering", None),
    ("Pre-Sales Architect", "mid"),                       # any Architect in an SE title is the job
    ("Technical Sales Architect II", "mid"),
    ("Senior Pre-Sales Architect", "senior"),
]

# fold_read: a posting's read into the cache. (cached, today's facts, error, Jev
# failed) -> (shown today: "new" or "cached", what the cache holds after).
GOOD = {"read": True, "track": "cyber", "sub": "secops", "clr": "secret", "pay": "$150K–$180K/yr", "seen": "2026-11-09"}
FOLD_READ = [
    # A first read is cached and shown.
    (None, {"read": True, "track": "se", "sub": "sesec"}, None, False,
     ("new", {"read": True, "track": "se", "sub": "sesec", "seen": "TODAY"})),
    # A first read Jev still owes answers: shown today, not cached.
    (None, {"read": True, "track": "se"}, "jev", True, ("new", None)),
    # A good re-read replaces the old read.
    (GOOD, {"read": True, "track": "se", "sub": "sesec"}, None, False,
     ("new", {"read": True, "track": "se", "sub": "sesec", "seen": "TODAY"})),
    # A re-read that fails in a way that may pass: the good read stands, tried again tomorrow.
    (GOOD, {"read": False, "track": "se"}, "HTTP Error 503: Service Unavailable", False, ("cached", GOOD)),
    (GOOD, {"read": True, "track": "se"}, "jev", True, ("cached", GOOD)),
    (GOOD, {"read": False, "track": "se"}, "deadline", False, ("cached", GOOD)),
    # A refused or closed page: the good read takes the new track, without its old Kind.
    (GOOD, {"read": False, "track": "se", "mgr": True}, "HTTP Error 404: Not Found", False,
     ("cached", {"read": True, "track": "se", "clr": "secret", "pay": "$150K–$180K/yr", "seen": "2026-11-09",
                 "mgr": True})),
]

# not_presales: an se row whose posting says it is not pre-sales goes back to the
# track its title had before the SE track, or off the page. (title, track now,
# cached facts, tech employer) -> expected.
NO_PRE = {"track": "se", "presales": False, "read": True}
NOT_PRESALES = [
    ("Senior Solutions Architect, First Time Deployment Networking InfiniBand - NVIS", "se", NO_PRE, True, "eng"),
    ("Global Solutions Architect - AI Security", "se", NO_PRE, True, "cyber"),
    ("Solution Architect/Senior Solution Architect - Data 360", "se", NO_PRE, True, "drop"),
    ("Sales Engineer", "se", NO_PRE, True, "drop"),
    ("Sales Engineer", "se", {**NO_PRE, "presales": True}, True, None),
    ("Sales Engineer", "se", {"track": "se", "read": True}, True, None),          # not asked (Jev down): stays
    ("Sales Engineer", "se", None, True, None),                                    # not read yet
    ("Sales Engineer", "se", {**NO_PRE, "track": "cyber"}, True, None),            # read under another track
    ("Security Engineer", "cyber", NO_PRE, True, None),
]

# not_remote: a remote row whose own posting says hybrid or onsite leaves the page
# (2026-11-11). (where, cached facts) -> dropped?
NOT_REMOTE = [
    ("remote", {"read": True, "mode": "hybrid"}, True),
    ("remote", {"read": True, "mode": "onsite"}, True),
    ("remote", {"read": True, "mode": "remote"}, False),
    ("remote", {"read": False}, False),                 # not read: the listing's word stands
    ("remote", None, False),
    ("oregon", {"read": True, "mode": "hybrid"}, False),  # local whatever its mode
    ("pnw", {"read": True, "mode": "onsite"}, False),
    ("south", {"read": True, "mode": "onsite"}, False),
    ("northeast", {"read": True, "mode": "hybrid"}, False),
]
# Remote listings that name a city in a new region: remote, so not_remote drops them.
NOT_REMOTE_NAMED = [("Austin, TX (Remote)", False), ("Austin, TX; Remote", False),
                    ("Dallas, TX (remote) · United States", True)]
# MIDDLEMAN: links through email-gated job sites are dropped; the employer's own are not.
MIDDLEMAN_URLS = [
    ("https://www.dice.com/job-detail/1234", True),
    ("https://haystackapp.io/jobs/it-manager", True),
    ("https://www.linkedin.com/jobs/view/4012345678", True),
    ("https://www.indeed.com/viewjob?jk=abc", True),
    ("https://www.ziprecruiter.com/c/CACI/Job/IT-Manager", True),
    ("https://careers.caci.com/global/en/job/123", False),
    ("https://job-boards.greenhouse.io/okta/jobs/7103874", False),
    ("https://jobicy.com/jobs/152929-security-engineer-cloud", False),   # labelled "Listed on Jobicy", no email gate
    ("https://example.com/dice.com/x", False),
    ("https://notdice.com/x", False),
]

# apply_jev guard for a non-PM se row (branch review): (title, rules track, Jev track) -> kept track or None.
CROSS_CONFIRM = [
    ("Solutions Consultant", "se", "pm", None),       # Jev said pm, not se: not published as se
    ("Technical Program Manager", "pm", "se", None),
    ("Domain Consultant - Cortex", "cyber", "se", "se"),  # Palo Alto's specialist sales engineers
    ("Cloud Architect, Product Management", "eng", "pm", "eng"),
]

# read_due: is a posting read today? (cached facts, row) -> expected.
READ_DUE = [
    (None, {"track": "se", "jev": True}, True),                                          # never read
    ({"read": True, "track": "se", "seen": "2026-11-09"}, {"track": "se", "jev": True}, False),
    # Jev moved it into se since it was read as cyber: its Kind is asked again.
    ({"read": True, "track": "cyber", "seen": "2026-11-09"}, {"track": "se", "jev": True}, True),
    # Not on the rules' word alone (Jev down that day).
    ({"read": True, "track": "cyber", "seen": "2026-11-09"}, {"track": "eng", "jev": False}, False),
    # The PM Kind comes from the title, so a move into pm needs no read.
    ({"read": True, "track": "eng", "seen": "2026-11-09"}, {"track": "pm", "jev": True}, False),
]

# apply_jev: what main() does with Jev's answer. (rules' track, rules' level,
# Jev's track, Jev's level, title) -> (final track, final level), or None when
# Jev drops the row. A title that states its level keeps it; whether "Manager"
# states one depends on whether either side calls the job a PM.
APPLY_JEV = [
    ("Technical Program Manager", "pm", "mid", "eng", "senior", ("eng", "senior")),
    ("IT Project Manager", "pm", "mid", "eng", "senior", ("eng", "senior")),
    ("Product Manager", "cyber", "senior", "pm", "mid", ("pm", "mid")),   # a Foorilla infosec PM
    ("Senior Product Manager", "pm", "senior", "pm", "mid", ("pm", "senior")),
    ("Senior Security Engineer", "cyber", "senior", "cyber", "mid", ("cyber", "senior")),
    ("Network Manager", "eng", "senior", "eng", "mid", ("eng", "senior")),
    ("DevOps Engineer", "eng", "mid", "eng", "entry", ("eng", "entry")),
    ("Program Manager, Store Operations", "pm", "mid", "neither", "mid", None),
    # Jev cannot make a non-PM title a PM (the 2026-11-03 audit); the rules' track stands.
    ("Cloud Architect, Product Management", "eng", "senior", "pm", "senior", ("eng", "senior")),
    ("RAI Industry Specialist, Amazon Privacy", "cyber", "mid", "pm", "senior", ("cyber", "senior")),
    # No answer from Jev yet: a pm or se row waits, cyber and eng rows publish on the rules.
    ("Food Systems Program Manager", "pm", "mid", None, None, None),
    ("Sales Engineer", "se", "mid", None, None, None),
    ("SOC Analyst II", "cyber", "mid", None, None, ("cyber", "mid")),
    # The SE track (2026-11-10). Jev confirms, moves out, or drops a non-technology one.
    ("Sales Engineer", "se", "mid", "se", "senior", ("se", "senior")),
    ("Sales Engineer", "se", "mid", "neither", "mid", None),                  # valves, say
    ("Technical Solutions Engineer", "se", "mid", "eng", "mid", ("eng", "mid")),  # support after the sale
    ("Information Security Solutions Engineer II", "se", "mid", "cyber", "mid", ("cyber", "mid")),
    # Into se only from a sales-engineer title: Palo Alto's "Systems Engineer" yes,
    # a security engineer no.
    ("Systems Engineer - Enterprise", "eng", "mid", "se", "mid", ("se", "mid")),
    ("Principal Security Field Engineer", "cyber", "staff", "se", "senior", ("se", "staff")),
    ("Senior Security Engineer", "cyber", "senior", "se", "senior", ("cyber", "senior")),
    # "Solutions Architect" is the job once either side calls it se: Jev's level stands.
    ("Solutions Architect", "se", "mid", "se", "senior", ("se", "senior")),
    ("Cloud Solutions Architect", "eng", "senior", "se", "mid", ("se", "mid")),
    ("Senior Solutions Architect", "se", "senior", "se", "mid", ("se", "senior")),
]

# Only technology employers' own boards are tech sources (not Amazon, the
# aggregators or the telecoms).
TECH_SOURCE = [
    ("greenhouse:stripe", True), ("workday:nvidia", True), ("workday:nike", False), ("workday:tmobile", False),
    ("eightfold:autodesk", True), ("eightfold:lamresearch", True), ("eightfold:fortive", False),
    ("providence", False), ("amazon", False), ("himalayas", False),
    ("foorilla", False), ("workable", False),
    # Found boards keep the title rules their aggregator copies had (auto_boards).
    ("auto:greenhouse:purestorage", False), ("auto:ashby:horizon3ai", False), ("auto:lever-eu:siteimprove", False),
]

# PM titles carry "Manager" as the job, not the grade.
LEVEL_PM = [
    ("Product Manager", "mid"),
    ("Senior Product Manager", "senior"),
    ("Associate Product Manager", "entry"),
    ("Principal Product Manager", "staff"),
    ("Technical Program Manager III", "senior"),
    ("Project Coordinator", "mid"),
    ("Director, Program Management", None),
    ("Senior Manager, Product Management", "senior"),
]

NORM = [
    ("Amazon.com", "Amazon"),
    ("Amazon Web Services, Inc.", "Amazon"),
]

LEVEL = [
    # The entry lane (2026-10-04): junior roles are kept and labelled; interns are not.
    ("Software Engineer I", None, "entry"),
    ("Software Engineer II", None, "mid"),
    ("Security Engineering Intern", None, None),
    ("IT Support Co-op", None, None),
    ("Junior Systems Administrator", None, "entry"),
    ("Associate Security Analyst", None, "entry"),
    ("Help Desk Technician, Tier 1", None, "entry"),
    ("SOC Analyst I", None, "entry"),
    ("Field Security Engineer - Sr. Security Engineer I", None, "senior"),
    ("New College Grad - IT Software Support Engineer", None, "entry"),
    ("Senior Associate, Cyber Risk", None, "senior"),
    ("Associate Director, Security", None, None),
    ("Director, Security Engineering", None, None),
    ("Sr. Security Engineer (Detection)", None, "senior"),
    ("Principal Site Reliability Engineer", None, "staff"),
    ("Staff+ Software Engineer, Account Creation", None, "staff"),
    ("DevOps Engineer", "SE", "senior"),
    ("DevOps Engineer", "EN", "entry"),
    ("DevOps Engineer", "EX", None),
    ("DevOps Engineer", None, "mid"),
]


# Two positions as Eightfold's /api/pcsx/search returned them for Autodesk on
# 2026-11-04, cut to the fields eightfold_rows reads.
EIGHTFOLD_POSITIONS = [
    {"id": 1443152973589, "name": "Software Development Manager, Horizontal Services",
     "locations": ["AMER - United States - Oregon - Remote", "Oregon, USA - Remote", "Montreal, QC, Canada"],
     "postedTs": 1793145600, "workLocationOption": "remote", "positionUrl": "/careers/job/1443152973589"},
    {"id": 1443154213410, "name": "Principal Visual Experience Designer",
     "locations": ["Portland, OR, USA", "San Francisco, CA, USA"],
     "postedTs": 1793491200, "workLocationOption": "onsite", "positionUrl": "/careers/job/1443154213410"},
]


# Two USAJOBS search results, cut to the fields usajobs_rows reads, shaped as the
# Search API returned them on 2026-11-11 (Fields=Full).
USAJOBS_ITEMS = [
    {"MatchedObjectDescriptor": {
        "PositionTitle": "IT Cybersecurity Specialist", "PositionURI": "https://www.usajobs.gov:443/job/892244600",
        "OrganizationName": "Bonneville Power Administration", "DepartmentName": "Department of Energy",
        "PositionLocation": [{"CityName": "Portland, Oregon", "CountrySubDivisionCode": "Oregon"}],
        "PositionLocationDisplay": "Portland, Oregon",
        "PositionRemuneration": [{"MinimumRange": "96000.0", "MaximumRange": "125000.0", "RateIntervalCode": "PA"}],
        "JobGrade": [{"Code": "GS"}], "PublicationStartDate": "2026-11-05T00:00:00.0000",
        "QualificationSummary": "One year of specialized experience at the GS-11 level.",
        "UserArea": {"Details": {"JobSummary": "Protect BPA's grid control systems.", "LowGrade": "12",
                                 "MajorDuties": ["Monitors security events."], "SecurityClearance": "Not Required",
                                 "RemoteIndicator": False}}}},
    {"MatchedObjectDescriptor": {
        "PositionTitle": "Supervisory IT Specialist (OS)", "PositionURI": "https://www.usajobs.gov:443/job/891772600",
        "OrganizationName": "Deputy Assistant Secretary for Information Technology Operations",
        "DepartmentName": "Department of Veterans Affairs",
        "PositionLocation": [{"CityName": "Seattle, Washington", "CountrySubDivisionCode": "Washington"}],
        "PositionRemuneration": [{"MinimumRange": "107000", "MaximumRange": "140000", "RateIntervalCode": "Per Year"}],
        "JobGrade": [{"Code": "GS"}], "PublicationStartDate": "2026-11-02",
        "UserArea": {"Details": {"JobSummary": "Lead the server team.", "LowGrade": "13",
                                 "SecurityClearance": "Top Secret", "RemoteIndicator": False}}}},
    # The new regions (2026-12-17): DC and Maryland are South.
    {"MatchedObjectDescriptor": {
        "PositionTitle": "IT Specialist (INFOSEC)", "PositionURI": "https://www.usajobs.gov:443/job/893000100",
        "OrganizationName": "Defense Information Systems Agency", "DepartmentName": "Department of Defense",
        "PositionLocation": [{"CityName": "Washington, District of Columbia", "CountrySubDivisionCode": "District of Columbia"},
                             {"CityName": "Fort Meade", "CountrySubDivisionCode": "Maryland"}],
        "PositionRemuneration": [{"MinimumRange": "120000", "MaximumRange": "156000", "RateIntervalCode": "PA"}],
        "JobGrade": [{"Code": "GS"}], "PublicationStartDate": "2026-12-10",
        "UserArea": {"Details": {"JobSummary": "Defend the network.", "LowGrade": "13",
                                 "SecurityClearance": "Secret", "RemoteIndicator": False}}}},
]


def check_usajobs() -> int:
    rows = splat.usajobs_rows(USAJOBS_ITEMS)
    got = [(r["title"], r["company"], r["url"], splat.where(r["location"], r["remote"]), r["salary"], r["hint"],
            splat.rule_track(r["title"]), bool(splat.CLEARANCE.search(r["title"] + " " + r["desc"][:600])),
            "Security clearance: Not Required" in r["body"]) for r in rows]
    want = [("IT Cybersecurity Specialist", "Bonneville Power Administration", "https://www.usajobs.gov/job/892244600",
             "oregon", "$96K–$125K/yr", "MI", "cyber", False, True),
            ("Supervisory IT Specialist (OS)", "Department of Veterans Affairs", "https://www.usajobs.gov/job/891772600",
             "pnw", "$107K–$140K/yr", "SE", "eng", True, False),
            ("IT Specialist (INFOSEC)", "Defense Information Systems Agency", "https://www.usajobs.gov/job/893000100",
             "south", "$120K–$156K/yr", "SE", "cyber", True, False)]
    if got != want:
        print(f"usajobs_rows = {got!r}, want {want!r}")
        return 1
    # USAJOBS_PLACES: one search for each state of every local region, and only those.
    searched = {splat.STATE_NAMES.get(p.lower()) or {"oregon": "OR", "washington": "WA", "idaho": "ID"}[p.lower()]
                for p in splat.USAJOBS_PLACES}
    want_states = set(splat.REGION_OF) | {"OR", "WA", "ID"}
    if searched != want_states or len(splat.USAJOBS_PLACES) != len(want_states):
        print(f"USAJOBS_PLACES states = {sorted(searched)}, want {sorted(want_states)}")
        return 1
    return 0


def check_tips() -> int:
    """Members' shared jobs (src_tips and its guards). No network: host_get and
    find_source are stubbed."""
    import json as _json
    import tempfile as _tempfile
    from datetime import date, timedelta
    from pathlib import Path as _Path
    today = date.today()
    d = lambda n: (today - timedelta(days=n)).isoformat()  # noqa: E731
    tips = [
        {"id": "a" * 16, "shared": d(1), "url": "https://www.linkedin.com/jobs/view/4012345678/", "status": "new",
         "title": "IT Systems Security Administrator", "company": "Hilgers PLLC", "location": "Remote US",
         "note": "No clearance needed"},
        {"id": "b" * 16, "shared": d(1), "url": "https://www.indeed.com/viewjob?jk=0a1b2c3d4e5f6789", "status": "new",
         "title": "Help Desk Technician", "company": "Acme Health", "location": "Portland, OR", "note": ""},
        {"id": "c" * 16, "shared": d(20), "url": "https://www.linkedin.com/jobs/view/4000000001/", "status": "new",
         "title": "Network Engineer", "company": "Old Co", "location": "Seattle, WA", "note": ""},
        {"id": "d" * 16, "shared": d(2), "url": "https://careers.example.com/jobs/42", "status": "removed",
         "title": "SOC Analyst", "company": "Gone Inc", "location": "Remote US", "note": ""},
        {"id": "e" * 16, "shared": d(3), "url": "https://careers.example.com/jobs/43", "status": "approved",
         "title": "Cloud Engineer", "company": "Example", "location": "Bend, OR", "note": ""},
    ]
    f = _Path(_tempfile.mkdtemp()) / "tips.json"
    f.write_text(_json.dumps(tips), encoding="utf-8")
    old_tips, old_find = splat.TIPS, splat.find_source
    splat.TIPS = f
    splat.find_source = lambda company, title, w: ({"url": "https://boards.greenhouse.io/acmehealth/jobs/1",
                                                    "ref": ("gh", "acmehealth", 1)} if company == "Acme Health" else None)
    try:
        rows = splat.src_tips()
    finally:
        splat.TIPS, splat.find_source = old_tips, old_find
    got = [(r["title"], r["url"], r.get("gate"), bool(r.get("found")), r["approved"], r["posted"], r["desc"],
            splat.where(r["location"], r["remote"])) for r in rows]
    want = [("IT Systems Security Administrator", "https://www.linkedin.com/jobs/view/4012345678/", "LinkedIn", False,
             False, None, "", "remote"),
            ("Help Desk Technician", "https://boards.greenhouse.io/acmehealth/jobs/1", None, True, False, None, "", "oregon"),
            ("Cloud Engineer", "https://careers.example.com/jobs/43", None, False, True, None, "", "oregon")]
    bad = 0
    if got != want:
        print(f"src_tips = {got!r}, want {want!r}")
        bad += 1

    # find_source: a Greenhouse board counts only when its own name is the employer's
    # and the job is the same title in the same place; it keeps the API reference.
    boards = {
        "https://boards-api.greenhouse.io/v1/boards/acme": {"name": "Acme"},
        "https://boards-api.greenhouse.io/v1/boards/acme/jobs": {"jobs": [
            {"id": 7, "title": "Help Desk Technician", "location": {"name": "Portland, Oregon"},
             "absolute_url": "https://acme.example/careers?gh_jid=7"},
            {"id": 8, "title": "Help Desk Technician", "location": {"name": "Austin, TX"},
             "absolute_url": "https://acme.example/careers?gh_jid=8"}]},
        "https://boards-api.greenhouse.io/v1/boards/other": {"name": "Other Acme Holdings"},
    }

    def fake_get(url, *a, **k):
        if url in boards:
            return boards[url]
        raise RuntimeError("HTTP Error 404")
    old_get = splat.host_get
    splat.host_get = fake_get
    try:
        splat._FIND_LEFT[0] = 5
        hit = splat.find_source("Acme", "Help Desk Technician", "oregon")
        miss_place = splat.find_source("Acme", "Help Desk Technician", "remote")
        south = splat.find_source("Acme", "Help Desk Technician", "south")
        miss_name = splat.find_source("Other", "Help Desk Technician", "oregon")
        splat._FIND_LEFT[0] = 0
        capped = splat.find_source("Acme", "Help Desk Technician", "oregon")
    finally:
        splat.host_get = old_get
        splat._FIND_LEFT[0] = splat.FIND_MAX
    checks = [
        ("find_source match", hit, {"url": "https://acme.example/careers?gh_jid=7", "ref": ("gh", "acme", 7)}),
        ("find_source other place", miss_place, None),
        ("find_source a tip in a new region", south, {"url": "https://acme.example/careers?gh_jid=8", "ref": ("gh", "acme", 8)}),
        ("find_source board of another name", miss_name, None),
        ("find_source past the cap", capped, None),
        ("tip_slugs", splat.tip_slugs("Hilgers PLLC"), ["hilgers", "hilgerspllc", "hilgers-pllc"]),
        ("tip_slugs &", splat.tip_slugs("Ben & Jerry's"), ["benandjerrys", "ben-and-jerrys"]),
        ("ats_link greenhouse", splat.ats_link("https://boards.greenhouse.io/acme/jobs/1"), True),
        ("ats_link lever", splat.ats_link("https://jobs.lever.co/acme/0e3c1b2a-1111-2222-3333-444455556666"), True),
        ("ats_link employer site", splat.ats_link("https://careers.example.com/jobs/42"), False),
        ("ats_link path spoof", splat.ats_link("https://evil.example/boards.greenhouse.io/x/jobs/1"), False),
        # A phishing page with JobPosting data reads fine; it still is not verified.
        ("not_verified read, not an ATS", splat.not_verified({"origin": "member", "url": "https://acme-careers.example/apply"},
                                                             {"read": True}), True),
        ("not_verified read ATS", splat.not_verified({"origin": "member", "url": "https://boards.greenhouse.io/a/jobs/1"},
                                                     {"read": True}), False),
        ("not_verified unread ATS", splat.not_verified({"origin": "member", "url": "https://boards.greenhouse.io/a/jobs/1"},
                                                       {"read": False}), True),
        ("not_verified found + read", splat.not_verified({"origin": "member", "url": "https://acme.example/c?gh_jid=7",
                                                          "found": True}, {"read": True}), False),
        ("not_verified approved", splat.not_verified({"origin": "member", "approved": True, "url": "https://x.example/"},
                                                     None), False),
        ("not_verified gated", splat.not_verified({"origin": "member", "gate": "LinkedIn"}, None), False),
        ("not_verified not a tip", splat.not_verified({"origin": "company"}, None), False),
        ("NO_FETCH linkedin", bool(splat.NO_FETCH.search("https://www.linkedin.com/jobs/view/1/")), True),
        ("NO_FETCH indeed", bool(splat.NO_FETCH.search("https://ca.indeed.com/viewjob?jk=ab")), True),
        ("NO_FETCH lnkd.in", bool(splat.NO_FETCH.search("https://lnkd.in/gAbC123")), True),
        ("fetch_posting skips linkedin", splat.fetch_posting({"url": "https://www.linkedin.com/jobs/view/1/"}), None),
    ]
    # drop_tip_twins: a tip of a job the page already has, in any place, goes.
    cands = {"acme|help desk technician|remote": {"company": "Acme", "title": "Help Desk Technician", "origin": "company"},
             "acme|help desk technician|oregon": {"company": "ACME", "title": "Help Desk Technician", "origin": "member"},
             "x|cloud engineer|oregon": {"company": "X", "title": "Cloud Engineer", "origin": "member"}}
    n = splat.drop_tip_twins(cands)
    checks.append(("drop_tip_twins", (n, sorted(cands)), (1, ["acme|help desk technician|remote", "x|cloud engineer|oregon"])))
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad


def check_board_dates() -> tuple[int, int]:
    """The employer's own board date on an aggregator's copy (board_redate, inside
    rules_pass), from company_check.py's census ledger. The rules' age check counts
    from the run's day, so the dates in the rules_pass cases are days before it."""
    import inspect as _inspect
    import json as _json
    import tempfile as _tempfile
    from datetime import timedelta as _td
    from pathlib import Path as _Path
    vultr = "https://jobs.ashbyhq.com/Vultr/"   # the cards' case; the ledger keys "vultr"
    ledger = {
        "ashby:vultr": {"postings": {
            "6e0fea62-a9b8-4b06-a434-79968877f510": {"t": "RMA Systems Engineer", "d": "2026-04-30"},
            "11111111-2222-3333-4444-555555555555": {"t": "Technical Support Specialist", "d": "2026-03-31"},
            "22222222-2222-3333-4444-555555555555": {"t": "Senior Platform Engineer", "d": "2026-11-01"},
            "33333333-2222-3333-4444-555555555555": {"t": "Cloud Engineer", "d": "2026-11-09"},
            "66666666-2222-3333-4444-555555555555": {"t": "NOC Engineer", "d": "2026-10-20"},
            "77777777-2222-3333-4444-555555555555": {"t": "Help Desk", "d": None},
            "88888888-2222-3333-4444-555555555555": {"t": "Hand edit", "d": "2026-02-30"}}},
        "greenhouse:veeamsoftware": {"postings": {"5001960101": {"d": "2026-09-01"}}},
        "lever-eu:siteimprove": {"postings": {"adcd50b8-cf2e-426f-890d-44d037d84cd4": {"d": "2026-10-19"}}},
        "ashby:broken": ["not", "a", "board"],
    }

    def row(uid, posted, origin="aggregator", url=None):
        return {"url": url or vultr + uid, "posted": posted, "origin": origin}
    rows = {
        "older": row("22222222-2222-3333-4444-555555555555", "2026-11-06"),              # board's older date replaces
        "newer": row("33333333-2222-3333-4444-555555555555", "2026-11-03"),              # never moved forward
        "own": row("11111111-2222-3333-4444-555555555555", "2026-11-06", origin="company"),  # the employer's own board row
        "tip": row("11111111-2222-3333-4444-555555555555", None, origin="member"),       # a member's tip: its own rule
        "fill": row("66666666-2222-3333-4444-555555555555", None),                       # no date given: the board's fills it
        "undated": row("77777777-2222-3333-4444-555555555555", "2026-11-05"),            # the board has no date
        "unreal": row("88888888-2222-3333-4444-555555555555", "2026-11-05"),             # not a real day: none
        "unknown": row("99999999-2222-3333-4444-555555555555", "2026-11-05"),            # not in the ledger
        "workday": row("", "2026-11-05", url="https://acme.wd5.myworkdayjobs.com/External/job/Portland/SRE_R1"),
        "broken": row("", "2026-11-05", url="https://jobs.ashbyhq.com/broken/6e0fea62-a9b8-4b06-a434-79968877f510"),
    }
    moved = sorted(k for k, p in rows.items() if splat.board_redate(p, ledger))
    posted = {k: p["posted"] for k, p in rows.items()}
    same = [row("22222222-2222-3333-4444-555555555555", "2026-11-06"), row("66666666-2222-3333-4444-555555555555", None)]

    # rules_pass: the board's date goes on each fetched row before the rows are
    # picked, so an old copy never wins the pick, a tip's twin check or the remote
    # fold and takes a fresh row down with it (review, 2026-11-12).
    today = splat.NOW.date()
    ago = lambda n: (today - _td(days=n)).isoformat()   # noqa: E731
    OLD, NEW = "11111111-2222-3333-4444-555555555555", "22222222-2222-3333-4444-555555555555"
    led = {"ashby:vultr": {"postings": {OLD: {"d": ago(226)}, NEW: {"d": ago(7)}, **{
        f"{n:08d}-2222-3333-4444-555555555555": {"d": ago(n)} for n in (14, 15, 30, 31, 50)}}},
        "ashby:broken": {"postings": {OLD: {"d": "2026-02-30"}}}}

    def agg(uid, title, loc, posted, remote=False, board="Vultr", sid="foorilla", origin="aggregator", **kw):
        return sid, splat.posting(title=title, company="Vultr", url=f"https://jobs.ashbyhq.com/{board}/{uid}", location=loc,
                                  remote=remote, posted=posted, origin=origin, **kw)
    tss = "Technical Support Specialist"
    # Two copies of one remote role, the months-old one first: the fresh one shows.
    dedupe, dedupe_n, _ = splat.rules_pass([agg(OLD, tss, "Remote - US", ago(6), True), agg(NEW, tss, "Remote - US", ago(6), True)], led)
    # A Portland copy of the old listing, and the employer's own remote row: the
    # employer's row is not folded into a copy that then drops.
    fold, fold_n, _ = splat.rules_pass([agg(OLD, tss, "Portland, OR", ago(6)),
                                     agg(NEW, tss, "Remote - US", ago(7), True, sid="ashby:vultr", origin="company")], led)
    folded = splat.fold_remote_twins(fold)
    # A member's Portland tip of the same role: not dropped as the twin of a copy that drops.
    tips, tips_n, _ = splat.rules_pass([agg(OLD, tss, "Remote - US", ago(6), True),
                                     ("tips", splat.posting(title=tss, company="Vultr", url="https://www.linkedin.com/jobs/view/4012345678/",
                                                            location="Portland, OR", posted=ago(3), origin="member", gate="linkedin"))], led)
    tip_twins = splat.drop_tip_twins(tips)
    # The age rule at its edges, on the board's date: 30 days stays and 31 drops
    # locally, 14 stays and 15 drops remote, the same rule as the aggregator's date.
    uid = lambda n: f"{n:08d}-2222-3333-4444-555555555555"   # noqa: E731
    edges, edges_n, _ = splat.rules_pass([
        agg(uid(30), "Cloud Engineer", "Portland, OR", ago(2)), agg(uid(31), "Network Engineer", "Portland, OR", ago(2)),
        agg(uid(14), "Systems Engineer", "Remote - US", ago(2), True), agg(uid(15), "Site Reliability Engineer", "Remote - US", ago(2), True),
        agg(uid(50), "SOC Analyst", "Portland, OR", ago(40)),          # too old by its own date: not the board's doing
        agg(OLD, "Help Desk Technician", "Portland, OR", ago(2), board="broken"),   # an impossible ledger date
    ], led)
    edge_dates = {p["title"]: p["posted"] for p in edges.values()}
    main_src = _inspect.getsource(splat.main)
    at = lambda s: main_src.find(s)   # noqa: E731

    tmp = _Path(_tempfile.mkdtemp())
    (tmp / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp / "good.json").write_text(_json.dumps({"version": 1, "boards": ledger}), encoding="utf-8")
    (tmp / "list.json").write_text(_json.dumps({"version": 1, "boards": ["ashby:vultr"]}), encoding="utf-8")
    checks = [
        ("board_redate: only an older board date moves posted", moved, ["fill", "older"]),
        ("board_redate: an older board date replaces the aggregator's", posted["older"], "2026-11-01"),
        ("board_redate: a newer board date never moves posted forward", posted["newer"], "2026-11-03"),
        ("board_redate: the employer's own board row is untouched", posted["own"], "2026-11-06"),
        ("board_redate: a member's tip is untouched", posted["tip"], None),
        ("board_redate: an empty posted takes the board's date", posted["fill"], "2026-10-20"),
        ("board_redate: no board date, no change",
         (posted["undated"], posted["unreal"], posted["unknown"], posted["workday"], posted["broken"]), ("2026-11-05",) * 5),
        ("board_redate: a missing ledger is a no-op",
         ([splat.board_redate(p, {}) for p in same], [p["posted"] for p in same]), ([False, False], ["2026-11-06", None])),
        ("rules_pass: of two copies, the old one does not win and drop the fresh one",
         ([p["url"].rsplit("/", 1)[1] for p in dedupe.values()], dedupe_n), ([NEW], 1)),
        ("rules_pass: the employer's own remote row is not folded into a copy that drops",
         ([(p["origin"], p["where"]) for p in fold.values()], fold_n, folded), ([("company", "remote")], 1, 0)),
        ("rules_pass: a member's tip is not dropped as the twin of a copy that drops",
         ([p["origin"] for p in tips.values()], tips_n, tip_twins), (["member"], 1, 0)),
        ("rules_pass: the age rule on the board's date, at its edges",
         (sorted(edge_dates), edges_n),
         (["Cloud Engineer", "Help Desk Technician", "Systems Engineer"], 2)),
        ("rules_pass: a kept row carries the board's date", (edge_dates.get("Cloud Engineer"), edge_dates.get("Systems Engineer")),
         (ago(30), ago(14))),
        ("rules_pass: an impossible ledger date is no date", edge_dates.get("Help Desk Technician"), ago(2)),
        ("main: board dates go on in the rules pass, before the twin steps and Jev, and are counted",
         (0 < at("rules_pass(raw, board_ledger)") < at("drop_tip_twins(") < at("fold_remote_twins(") < at("jev_stats ="),
          '"older_by_board": older_by_board' in main_src, at("board_ledger = load_board_ledger()") > 0), (True, True, True)),
        ("board_key: Ashby, the token without case", splat.board_key(vultr + "6E0FEA62-a9b8-4b06-a434-79968877f510"),
         ("ashby:vultr", "6e0fea62-a9b8-4b06-a434-79968877f510")),
        ("board_key: a board name with a space", splat.board_key("https://jobs.ashbyhq.com/PAR%20Technology/6e0fea62-a9b8-4b06-a434-79968877f510"),
         ("ashby:par technology", "6e0fea62-a9b8-4b06-a434-79968877f510")),
        ("board_date: Greenhouse's EU board is its one API", splat.board_date("https://job-boards.eu.greenhouse.io/veeamsoftware/jobs/5001960101", ledger),
         "2026-09-01"),
        ("board_date: Lever's EU board keeps its own key", splat.board_date("https://jobs.eu.lever.co/siteimprove/adcd50b8-cf2e-426f-890d-44d037d84cd4", ledger),
         "2026-10-19"),
        ("board_date: Lever's US key is another board", splat.board_date("https://jobs.lever.co/siteimprove/adcd50b8-cf2e-426f-890d-44d037d84cd4", ledger),
         None),
        ("board_date: not a board posting", splat.board_date("https://www.linkedin.com/jobs/view/1/", ledger), None),
        ("board_date: a date that is not a real day", splat.board_date(vultr + "88888888-2222-3333-4444-555555555555", ledger), None),
        ("board_date: a board that is not a board", splat.board_date("https://jobs.ashbyhq.com/broken/6e0fea62-a9b8-4b06-a434-79968877f510", ledger),
         None),
        ("load_board_ledger: missing file", splat.load_board_ledger(tmp / "none.json"), {}),
        ("load_board_ledger: corrupt file", splat.load_board_ledger(tmp / "bad.json"), {}),
        ("load_board_ledger: valid JSON, not a ledger", splat.load_board_ledger(tmp / "list.json"), {}),
        ("load_board_ledger: the boards", sorted(splat.load_board_ledger(tmp / "good.json")), sorted(ledger)),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


def check_title_dates() -> tuple[int, int]:
    """The employer's own board date on an aggregator copy that does not link to
    the board (own_dates, title_redate), matched on company and exact title. The
    cards from 2026-11-18: Jobicy's copies of Smartsheet, Socket and Kong roles."""
    from datetime import timedelta as _td
    today = splat.NOW.date()
    ago = lambda n: (today - _td(days=n)).isoformat()   # noqa: E731
    gh = "https://job-boards.greenhouse.io/smartsheet/jobs/"

    def own(title, posted, loc="Bellevue, WA, USA", n=1, company="Smartsheet"):
        return "greenhouse:smartsheet", splat.posting(title=title, company=company, url=f"{gh}{n}", location=loc,
                                                      posted=posted, origin="company")

    def jobicy(title, posted, company="Smartsheet", url="https://jobicy.com/jobs/162550-x", origin="aggregator"):
        return "jobicy", splat.posting(title=title, company=company, url=url, location="Remote - US", remote=True,
                                       posted=posted, origin=origin)
    pse = "Principal Security Engineer (Remote Eligible)"
    # The board's own row (85 days, so it drops by its own date) and Jobicy's fresh copy: the copy drops too.
    stale, stale_n, _ = splat.rules_pass([own(pse, ago(85)), jobicy(pse, ago(2))], {})
    # The same title listed again on the board 3 days ago, in another city: the copy stays, on that date.
    fresh, fresh_n, _ = splat.rules_pass([own(pse, ago(85)), own(pse, ago(3), "Denver, CO", 2), jobicy(pse, ago(2))], {})
    # One listing of the title has no date: it may be new, so the copy keeps its own.
    undated, undated_n, _ = splat.rules_pass([own(pse, ago(85)), own(pse, None, "Denver, CO", 2), jobicy(pse, ago(2))], {})
    # Another title, another employer, a member's tip, a copy that links to the board: none matched by title.
    other, other_n, _ = splat.rules_pass([
        own(pse, ago(85)),
        jobicy("Senior Security Engineer", ago(2)),
        jobicy(pse, ago(2), company="Smartsheet Labs"),
        jobicy(pse, ago(2), origin="member", url="https://careers.example.com/jobs/4012345678"),
    ], {})
    linked, linked_n, _ = splat.rules_pass([own(pse, ago(85)), jobicy(pse, ago(2), url=f"{gh}777")], {})
    # From the census ledger: a board read OK this week, under its card name or its token ("Kong Inc." is "kong").
    led = {
        "ashby:kong": {"name": "Kong", "last_ok": ago(1), "postings": {
            "a": {"t": "Senior SRE, Managed Gateways", "d": ago(118), "s": ago(1)},
            "b": {"t": "Senior Platform Engineer", "d": ago(90), "s": ago(5)}}},
        "ashby:socket": {"name": "Socket", "last_ok": ago(9), "postings": {
            "c": {"t": "Security Engineer", "d": ago(28), "s": ago(9)}}},
        "ashby:broken": ["not", "a", "board"],
    }
    ledg, ledg_n, _ = splat.rules_pass([
        jobicy("Senior SRE, Managed Gateways", ago(0), company="Kong Inc."),
        jobicy("Senior Platform Engineer", ago(0), company="Kong Inc."),   # gone from the board at its last read
        jobicy("Security Engineer", ago(1), company="Socket"),             # board last read 9 days ago: too old to trust
    ], led)
    dates = splat.own_dates([own(pse, ago(85)), own(pse, ago(3), "Denver, CO", 2), jobicy(pse, ago(2))], led)
    redate = jobicy("Senior SRE, Managed Gateways", ago(0), company="Kong Inc.")[1]
    # Review, 2026-11-18. A hand-kept Greenhouse board whose listings link to the
    # employer's own site (Okta's do) still dates the copies.
    okta = ("greenhouse:okta", splat.posting(title="Staff Security Engineer", company="Okta", location="Bellevue, WA",
                                             url="https://www.okta.com/company/careers/opportunity/7000001?gh_jid=7000001",
                                             posted=ago(90), origin="company"))
    okta_run, okta_n, _ = splat.rules_pass([okta, jobicy("Staff Security Engineer", ago(1), company="Okta")], {})
    # A copy that links to Workday names its own posting there, maybe a new one: left alone.
    wd = ("foorilla", splat.posting(title=pse, company="Smartsheet", location="Remote - US", remote=True, posted=ago(2),
                                    url="https://smartsheet.wd1.myworkdayjobs.com/External/job/Bellevue/PSE_R123",
                                    origin="aggregator"))
    wd_run, wd_n, _ = splat.rules_pass([own(pse, ago(85)), wd], {})
    # The ledger by card name only (PlayStation's token is Sony's), by token only ("ŌURA" norms to "ura"),
    # two boards under one name (Zip and Zip Co both norm to "zip"): no date, and a title that is not a string.
    led2 = {
        "greenhouse:sonyinteractiveentertainmentglobal": {"name": "PlayStation Global", "last_ok": ago(1), "postings": {
            "p": {"t": "Senior Security AI Risk Analyst", "d": ago(54), "s": ago(1)}, "n": {"t": 5, "d": ago(9), "s": ago(1)}}},
        "greenhouse:oura": {"name": "ŌURA", "last_ok": ago(1), "postings": {
            "o": {"t": "Security Engineer", "d": ago(40), "s": ago(1)}}},
        "ashby:zip": {"name": "Zip", "last_ok": ago(1), "postings": {"z": {"t": "Cloud Security Architect", "d": ago(60), "s": ago(1)}}},
        "greenhouse:zipcolimited": {"name": "Zip Co", "last_ok": ago(2), "postings": {
            "y": {"t": "Cloud Security Architect", "d": ago(70), "s": ago(2)}}},
    }
    ledg2, ledg2_n, _ = splat.rules_pass([
        jobicy("Senior Security AI Risk Analyst", ago(0), company="PlayStation Global"),
        jobicy("Security Engineer", ago(0), company="Oura"),
        jobicy("Cloud Security Architect", ago(0), company="Zip"),
    ], led2)
    agg_only = splat.own_dates([("foorilla", splat.posting(title=pse, company="Smartsheet", url=f"{gh}9", posted=ago(1),
                                                           origin="aggregator"))], {})
    checks = [
        ("title dates: a hand-kept board linking to the employer's own site still dates copies", (len(okta_run), okta_n),
         (0, 1)),
        ("title dates: a copy that links to Workday is left alone", ([p["posted"] for p in wd_run.values()], wd_n),
         ([ago(2)], 0)),
        ("title dates: the ledger by card name only and by token only; two boards under one name match nothing",
         (sorted(p["company"] for p in ledg2.values()), ledg2_n), (["Zip"], 2)),
        ("own_dates: only the employer's own board rows count", agg_only, {}),
        ("title_key: case and punctuation only, corporate words kept in the title",
         (splat.title_key("Kong Inc.", "Senior SRE, Managed Gateways"), splat.title_key("Acme", "Cloud Services Engineer"),
          splat.title_key("Acme", 5)), ("kong|senior sre managed gateways", "acme|cloud services engineer", None)),
        ("title dates: a copy past the age limit by its employer's board drops, counted", (len(stale), stale_n), (0, 1)),
        ("title dates: a fresh listing of the title anywhere on the board keeps the copy, on that date",
         ([(p["origin"], p["posted"]) for p in fresh.values()], fresh_n), ([("aggregator", ago(3))], 0)),
        ("title dates: an undated listing of the title keeps the copy's own date",
         ([p["posted"] for p in undated.values()], undated_n), ([ago(2)], 0)),
        ("title dates: another title, another employer, a tip: untouched",
         (sorted((p["company"], p["title"], p["origin"]) for p in other.values()), other_n),
         ([("Smartsheet", pse, "member"), ("Smartsheet", "Senior Security Engineer", "aggregator"),
           ("Smartsheet Labs", pse, "aggregator")], 0)),
        ("title dates: a copy that links to the board is board_redate's alone", (len(linked), linked_n), (1, 0)),
        ("title dates: the ledger's boards, by card name or token, listings up at the last read, read this week",
         (sorted(p["title"] for p in ledg.values()), ledg_n), (["Security Engineer", "Senior Platform Engineer"], 1)),
        ("own_dates: newest wins across today's reads", dates.get(splat.title_key("Smartsheet", pse)), ago(3)),
        ("own_dates: a ledger board", dates.get("kong|senior sre managed gateways"), ago(118)),
        ("title_redate: moves an older date onto the copy", (splat.title_redate(redate, dates), redate["posted"]),
         (True, ago(118))),
        ("title_redate: never moves a date forward", splat.title_redate(jobicy("Senior SRE, Managed Gateways", ago(200),
                                                                               company="Kong")[1], dates), False),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


def check_auto_boards() -> tuple[int, int]:
    """Found boards (auto_boards, src_auto): the employer boards company_check.py's
    census read from aggregator links, read directly under the card name the
    ledger stores. Names and boards from the 2026-11-12 page."""
    import inspect as _inspect
    import json
    from datetime import timedelta as _td
    today = splat.NOW.date()
    ago = lambda n: (today - _td(days=n)).isoformat()   # noqa: E731

    def entry(name, cards, last, link=""):
        e = {"first_ok": ago(40), "last_ok": last, "postings": {}, "link": link}
        if name is not None:
            e["name"] = name
        if cards is not None:
            e["cards"] = cards
        return e
    led = {
        "ashby:horizon3ai": entry("Horizon3.ai", 11, ago(1)),
        "greenhouse:purestorage": entry("Pure Storage", 8, ago(0)),
        "greenhouse:axon": entry("Axon", 6, ago(splat.AUTO_BOARD_DAYS)),          # the cutoff's last day: in
        "greenhouse:flexport": entry("Flexport", 4, ago(splat.AUTO_BOARD_DAYS + 1)),  # a day past it: out
        "lever-eu:siteimprove": entry("Siteimprove", 1, ago(1)),
        "lever-eu:palantir": entry("Palantir", 1, ago(1)),       # Lever EU is its own key: not the hand-kept US board
        "lever:palantir": entry("Palantir", 9, ago(1)),          # hand-kept
        "ashby:vultr": entry("Vultr", 12, ago(1)),               # hand-kept ("Vultr" in ASHBY, keyed without case)
        "greenhouse:okta": entry("Okta", 20, ago(1)),            # hand-kept
        "ashby:par technology": entry("PAR Technology", 2, ago(2)),   # a board name with a space
        "greenhouse:insightglobal": entry("Insight Global", 5, ago(1)),   # a staffing firm by name
        "lever:jobgether": entry("Acme Cloud", 5, ago(1)),       # a recruiter's board under one client's name
        "lever:haystack": entry("Northwind", 5, ago(1)),         # a middleman's own board: AGENCY on the token
        "ashby:theladders": entry("Contoso", 5, ago(1)),
        "ashby:noname": entry(None, 3, ago(1)),                   # written before the ledger kept names
        "ashby:blank": entry("  ", 3, ago(1)),
        "greenhouse:nocards": entry("Fleetio", None, ago(1)),    # no count: last
        "greenhouse:baddate": entry("Dragos", 2, "2026-02-30"),  # not a real day
        "greenhouse:nodate": entry("Impinj", 2, None),
        "greenhouse:a/b": entry("Slash", 2, ago(1)),             # not a token a board URL gives
        "lever:..": entry("Dots", 2, ago(1)),
        "workday:acme": entry("Acme", 2, ago(1)),                # not a board read here
        "ashby:list": ["not", "a", "board"],
    }
    want_ids = ["auto:ashby:horizon3ai", "auto:greenhouse:purestorage", "auto:greenhouse:axon",
                "auto:ashby:par technology", "auto:lever-eu:palantir", "auto:lever-eu:siteimprove",
                "auto:greenhouse:nocards"]
    picked = splat.auto_boards(led)
    cap = splat.AUTO_BOARD_MAX
    splat.AUTO_BOARD_MAX = 2
    try:
        capped = [x[0] for x in splat.auto_boards(led)]
    finally:
        splat.AUTO_BOARD_MAX = cap

    # Each found board read by its vendor's reader, under the stored name.
    T1, T2 = "Consulting Field Solutions Architect, Cyber Resilience - SLED West", "Program Manager"
    U = "6e0fea62-a9b8-4b06-a434-79968877f510"
    gh_url = "https://job-boards.greenhouse.io/purestorage/jobs/7000001"
    answers = {
        "https://boards-api.greenhouse.io/v1/boards/purestorage/jobs": {"jobs": [
            {"id": 7000001, "title": T1, "absolute_url": gh_url, "location": {"name": "Seattle, Washington"},
             "first_published": ago(20) + "T09:00:00-07:00", "updated_at": ago(1) + "T09:00:00-07:00"},
            {"id": 7000002, "title": T2, "absolute_url": "https://job-boards.greenhouse.io/purestorage/jobs/7000002",
             "location": {"name": "Portland, Oregon"}, "first_published": ago(3) + "T09:00:00-07:00"}]},
        "https://api.ashbyhq.com/posting-api/job-board/par%20technology?includeCompensation=true": {"jobs": [
            {"id": U, "title": "Cloud Security Engineer", "jobUrl": f"https://jobs.ashbyhq.com/PAR%20Technology/{U}",
             "location": "Remote - US", "workplaceType": "Remote", "publishedAt": ago(2) + "T00:00:00+00:00"}]},
        "https://api.eu.lever.co/v0/postings/siteimprove?mode=json": [
            {"id": U, "text": "Security Engineer", "hostedUrl": f"https://jobs.eu.lever.co/siteimprove/{U}",
             "categories": {"location": "Remote - US"}, "workplaceType": "remote"}],
    }
    calls: list[str] = []
    mode = {"fail": None}

    def fake(url, *a, **k):
        calls.append(url)
        if mode["fail"]:
            raise RuntimeError(f"HTTPError: HTTP Error {mode['fail']}")
        if url not in answers:
            raise RuntimeError("HTTPError: HTTP Error 404: Not Found")
        return json.loads(json.dumps(answers[url]))

    real, real_t0 = splat.http_json, splat._T0
    splat.http_json, splat._T0 = fake, time.monotonic()
    splat._AUTO_FAILS.clear()
    try:
        srcs = splat.all_sources(None, led)
        auto = [s for s in srcs if s[0].startswith("auto:")]
        tail = [s[0] for s in srcs[-len(want_ids):]]
        rows = {sid: fn(*a) for sid, label, fn, a in auto if sid in (
            "auto:greenhouse:purestorage", "auto:ashby:par technology", "auto:lever-eu:siteimprove")}
        read_calls = list(calls)
        only_auto = [s[0] for s in splat.all_sources({"auto"}, led)]
        only_gh = [s[0] for s in splat.all_sources({"greenhouse"}, led) if s[0].startswith("auto:")]
        no_ledger = [s[0] for s in splat.all_sources(None) if s[0].startswith("auto:")]
        # The breaker: AUTO_BREAKER failures in a row on one host stop its boards; a 404 is the board's own.
        calls.clear()
        mode["fail"] = "404: Not Found"
        errs404 = []
        for _ in range(splat.AUTO_BREAKER + 2):
            try:
                splat.src_auto("greenhouse", "gone", "Gone")
            except RuntimeError as e:
                errs404.append(str(e))
        n404 = len(calls)
        calls.clear()
        mode["fail"] = "503: Service Unavailable"
        errs503 = []
        for _ in range(splat.AUTO_BREAKER + 2):
            try:
                splat.src_auto("greenhouse", "purestorage", "Pure Storage")
            except RuntimeError as e:
                errs503.append(str(e))
        n503 = len(calls)
        mode["fail"] = None
        calls.clear()
        lever_ok = len(splat.src_auto("lever-eu", "siteimprove", "Siteimprove"))   # another host: not stopped
        # Failures in a row, not in all: a read that answers starts the count again,
        # so two, an answer, then two more are all tried; a third in a row stops the host.
        splat._AUTO_FAILS.clear()
        calls.clear()
        streak = []
        for fail in ("503: Service Unavailable", "503: Service Unavailable", None, "503: Service Unavailable",
                     "503: Service Unavailable", "503: Service Unavailable", None):
            mode["fail"] = fail
            try:
                splat.src_auto("greenhouse", "purestorage", "Pure Storage")
                streak.append("read")
            except RuntimeError as e:
                streak.append("stopped" if str(e).startswith("not read today") else "failed")
        n_streak = len(calls)
        mode["fail"] = None
        splat._AUTO_FAILS.clear()
        # Late in the run: no found board starts.
        splat._T0 = time.monotonic() - splat.AUTO_FETCH_MINUTES * 60 - 1
        calls.clear()
        try:
            splat.src_auto("greenhouse", "purestorage", "Pure Storage")
            late = "read"
        except RuntimeError as e:
            late = str(e)
        late_calls = len(calls)
    finally:
        splat.http_json, splat._T0 = real, real_t0
        splat._AUTO_FAILS.clear()

    # The board's row replaces the aggregator's copy: the same row key and read key,
    # origin company, the board's own date.
    gh = rows.get("auto:greenhouse:purestorage") or []
    copy = splat.posting(title=T1, company="Pure Storage", url=gh_url, location="Seattle, Washington, United States",
                         posted=ago(2), origin="aggregator")
    board_row = next((p for p in gh if p["title"] == T1), None)
    merged, _, _ = splat.rules_pass([("foorilla", copy), ("auto:greenhouse:purestorage", dict(board_row or {}))], {})
    key = f"{splat.norm('Pure Storage')}|{splat.norm(T1)}|pnw"
    kept = merged.get(key) or {}
    # A board whose posting link is the employer's own site (Okta's Greenhouse
    # absolute_url is): the row key holds, the read key does not.
    okta_copy = splat.posting(title="Security Engineer", company="Okta Inc", url="https://job-boards.greenhouse.io/okta/jobs/8093704",
                              location="Seattle, WA", posted=ago(2), origin="aggregator")
    okta_own = splat.posting(title="Security Engineer", company="Okta Inc",
                             url="https://www.okta.com/company/careers/opportunity/8093704?gh_jid=8093704",
                             location="Seattle, Washington", posted=ago(2), origin="company")
    okta, _, _ = splat.rules_pass([("foorilla", okta_copy), ("auto:greenhouse:okta2", okta_own)], {})
    okta_key = f"{splat.norm('Okta Inc')}|{splat.norm('Security Engineer')}|pnw"

    # The copy's Jev answer goes to the row that replaced it (carry_jev): its own
    # Jev key holds the place as the board words it, so it differs.
    ans = {"track": kept.get("track"), "level": kept.get("level"), "clearance": False, "seen": ago(3)}
    jev_cache = {splat.jev_key(copy): dict(ans)}
    carried_n = splat.carry_jev(merged, jev_cache)
    carried_again = splat.carry_jev(merged, jev_cache)   # the row has its own now: nothing to carry
    unconfirmed = splat.apply_jev(dict(kept), None)       # what Jev down did to a pm or se row without it
    confirmed = splat.apply_jev(dict(kept), jev_cache.get(splat.jev_key(kept)))
    other_cache = {splat.jev_key(kept): {**ans, "level": "entry"}, splat.jev_key(copy): dict(ans)}
    splat.carry_jev(merged, other_cache)                   # never over the row's own answer

    # Not a tech source: "Program Manager" from a found board drops as Foorilla's
    # copy does, and passes on a hand-kept tech board.
    def pm(sid, origin):
        return sid, splat.posting(title=T2, company="Pure Storage", url="https://job-boards.greenhouse.io/purestorage/jobs/7000002",
                                  location="Portland, Oregon", posted=ago(3), origin=origin)
    pm_auto = splat.rules_pass([pm("auto:greenhouse:purestorage", "company")], {})[0]
    pm_agg = splat.rules_pass([pm("foorilla", "aggregator")], {})[0]
    pm_tech = splat.rules_pass([pm("greenhouse:okta", "company")], {})[0]
    sa = "Solutions Architect"
    sa_auto = splat.rule_track(sa, False, splat.tech_source("auto:ashby:horizon3ai"), splat.tech_source("auto:ashby:horizon3ai"))

    # drop_board_copies: one posting, two keys.
    tu = "https://jobs.ashbyhq.com/temporal/11111111-2222-3333-4444-555555555555"
    cands = {
        "pure storage|sled west|pnw": {"origin": "company", "url": gh_url, "where": "pnw", "posted": ago(20)},
        "pure storage|west|remote": {"origin": "aggregator", "url": gh_url + "?gh_src=feed", "where": "remote", "posted": ago(2)},
        "pure storage|other|pnw": {"origin": "aggregator", "url": "https://job-boards.greenhouse.io/purestorage/jobs/7000009", "where": "pnw"},
        # A local copy of the board's remote row: local wins, as in the remote fold.
        "temporal|sse|pnw": {"origin": "aggregator", "url": tu, "where": "pnw", "posted": None},
        "temporal|sse|remote": {"origin": "company", "url": tu.replace("temporal", "Temporal"), "where": "remote", "posted": ago(5)},
        "temporal|staff sse|remote": {"origin": "aggregator", "url": tu, "where": "remote", "posted": ago(4)},
        "pure storage|sled west|oregon": {"origin": "member", "url": gh_url, "where": "oregon"},   # a tip: its own step
        "workday|x|pnw": {"origin": "aggregator", "url": "https://acme.wd5.myworkdayjobs.com/External/job/Portland/SRE_R1", "where": "pnw"},
    }
    copies = splat.drop_board_copies(cands)

    # The case that lost a job: Ashby says "Remote - US" with workplaceType Hybrid,
    # Foorilla lists the same posting in Seattle. The reader's hybrid drops a remote
    # row (not_remote) and never a local one, so the Seattle row has to be the one kept.
    hy = "https://jobs.ashbyhq.com/temporal/22222222-2222-3333-4444-555555555555"
    hy_raw = [("foorilla", splat.posting(title="Security Engineer", company="Temporal", url=hy, location="Seattle, WA",
                                         posted=ago(2), origin="aggregator")),
              ("auto:ashby:temporal", splat.posting(title="Security Engineer", company="Temporal", url=hy, location="Remote - US",
                                                    remote=False, posted=ago(9), origin="company", mode="hybrid"))]
    hy_cands, _, _ = splat.rules_pass(hy_raw, {})
    hy_keys = sorted(hy_cands)
    hy_gone = splat.drop_board_copies(hy_cands)
    splat.fold_remote_twins(hy_cands)
    hy_left = [(p["where"], p["origin"], bool(p.get("also_remote")), p["posted"],
                splat.not_remote(p, {"mode": "hybrid"})) for p in hy_cands.values()]

    # The failed-source grace by source id (source_answered). Palantir's Lever EU
    # board and its hand-kept Lever board share a label; Acme's stored name changed.
    gstats = {"lever:palantir": {"label": "Palantir", "ok": True},
              "auto:lever-eu:palantir": {"label": "Palantir", "ok": False},
              "auto:greenhouse:acme": {"label": "ACME Corp", "ok": False},
              "foorilla": {"label": "Foorilla", "ok": True}}
    grace = [splat.source_answered(j, gstats) for j in (
        {"source": "Palantir", "sid": "auto:lever-eu:palantir"},   # failed: carried, though a "Palantir" answered
        {"source": "Palantir", "sid": "lever:palantir"},           # answered: removed
        {"source": "Acme", "sid": "auto:greenhouse:acme"},         # failed under its old name: carried
        {"source": "Gone Co", "sid": "auto:greenhouse:gone"},      # not a source today: removed
        {"source": "Foorilla"},                                    # a row from before the id: by label
        {"source": "Nobody"})]

    # Failing closed counts the listed sources only: the 2026-11-12 page had 127
    # listed and 147 found. Every found board down is not the box offline; most
    # listed sources down is, whatever the found boards did.
    def sources(listed_ok, listed, found_ok, found):
        st = {f"src{i}": {"label": f"S{i}", "ok": i < listed_ok} for i in range(listed)}
        st.update({f"auto:greenhouse:b{i}": {"label": f"B{i}", "ok": i < found_ok} for i in range(found)})
        return st
    closed = [splat.fails_closed(sources(*a), only) for a, only in (
        ((127, 127, 0, 147), None), ((63, 127, 147, 147), None), ((64, 127, 0, 147), None),
        ((2, 4, 0, 0), None), ((1, 4, 0, 0), None), ((0, 127, 0, 147), {"auto"}))]
    main_src = _inspect.getsource(splat.main)
    at = lambda s: main_src.find(s)   # noqa: E731

    checks = [
        ("auto_boards: recent, not hand-kept, named, busiest first", [x[0] for x in picked], want_ids),
        ("auto_boards: the stored name is the source's name",
         {x[0]: x[1] for x in picked if x[0] in ("auto:ashby:horizon3ai", "auto:ashby:par technology")},
         {"auto:ashby:horizon3ai": "Horizon3.ai", "auto:ashby:par technology": "PAR Technology"}),
        ("auto_boards: the vendor and token from the ledger key", [x[2:] for x in picked][-3:],
         [("lever-eu", "palantir"), ("lever-eu", "siteimprove"), ("greenhouse", "nocards")]),
        ("auto_boards: the same ledger gives the same ids, day to day",
         [x[0] for x in splat.auto_boards(json.loads(json.dumps(led)))], want_ids),
        ("auto_boards: only the vendors' APIs are read, never a MIDDLEMAN or NO_FETCH host",
         [h for h in splat.AUTO_API.values() if splat.MIDDLEMAN.search(f"https://{h}/") or splat.NO_FETCH.search(f"https://{h}/")],
         []),
        ("auto_boards: the cap keeps the busiest", capped, want_ids[:2]),
        ("auto_boards: a week's cutoff, 300 boards, 10 minutes, 3 failures (as the README says)",
         (splat.AUTO_BOARD_DAYS, splat.AUTO_BOARD_MAX, splat.AUTO_FETCH_MINUTES, splat.AUTO_BREAKER), (7, 300, 10, 3)),
        ("auto_boards: no ledger, no boards", (splat.auto_boards({}), splat.auto_boards(None)), ([], [])),
        ("all_sources: found boards last, read by src_auto under the stored name",
         (tail, {s[2] for s in auto}, [s[3] for s in auto][:2]),
         (want_ids, {splat.src_auto}, [("ashby", "horizon3ai", "Horizon3.ai"), ("greenhouse", "purestorage", "Pure Storage")])),
        ("all_sources: --only auto, and not under the vendor's family", (only_auto, only_gh, no_ledger), (want_ids, [], [])),
        ("src_auto: one list call each; Ashby's space quoted; Lever EU on its own host", sorted(read_calls),
         sorted(answers)),
        ("src_auto: every row carries the stored name",
         {sid: sorted({p["company"] for p in r}) for sid, r in rows.items()},
         {"auto:greenhouse:purestorage": ["Pure Storage"], "auto:ashby:par technology": ["PAR Technology"],
          "auto:lever-eu:siteimprove": ["Siteimprove"]}),
        ("src_auto: Greenhouse's first_published, never updated_at", board_row and board_row["posted"], ago(20)),
        ("rules_pass: the board's row replaces the aggregator's copy, same key, the board's date",
         (list(merged), kept.get("origin"), kept.get("source"), kept.get("posted")),
         ([key], "company", "auto:greenhouse:purestorage", ago(20))),
        ("read_key: the copy's when the board links the same URL, so the posting is not read again",
         splat.read_key(key, kept.get("url", "")), splat.read_key(key, copy["url"])),
        ("read_key: a board linking the employer's own site keeps the row key, not the read key (read once more)",
         (list(okta), okta[okta_key]["origin"] if okta_key in okta else None,
          splat.read_key(okta_key, okta.get(okta_key, {}).get("url", "")) == splat.read_key(okta_key, okta_copy["url"])),
         ([okta_key], "company", False)),
        ("jev_key: the board words the place differently, so the row keeps the copy's key (jev_alt)",
         (splat.jev_key(kept) != splat.jev_key(copy), kept.get("jev_alt") == splat.jev_key(copy)), (True, True)),
        ("carry_jev: the copy's answer under the row's own key, once; never over the row's own",
         (carried_n, carried_again, jev_cache.get(splat.jev_key(kept)), other_cache[splat.jev_key(kept)]["level"]),
         (1, 0, ans, "entry")),
        ("carry_jev: the row stands on the copy's answer, as without it a pm or se row could not",
         (confirmed, unconfirmed), (True, kept.get("track") not in splat.CONFIRM)),
        ("tech_source: a found board's PM passes only where the copy's did",
         (len(pm_auto), len(pm_agg), [p["track"] for p in pm_tech.values()]), (0, 0, ["pm"])),
        ("tech_source: a found board's solutions architect is not a sales engineer", sa_auto, None),
        ("src_auto: a board that is not there never stops the vendor",
         (n404, all("404" in e for e in errs404)), (splat.AUTO_BREAKER + 2, True)),
        ("src_auto: AUTO_BREAKER failures in a row stop that host's boards",
         (n503, errs503[-1].startswith("not read today")), (splat.AUTO_BREAKER, True)),
        ("src_auto: another host's boards go on", lever_ok, 1),
        ("src_auto: a read that answers starts the count again (failures in a row, not in all)",
         (streak, n_streak), (["failed", "failed", "read", "failed", "failed", "failed", "stopped"], 6)),
        ("src_auto: none starts after AUTO_FETCH_MINUTES", (late.startswith("not read today"), late_calls), (True, 0)),
        ("drop_board_copies: the board's row stays, its copies under other keys go; a local copy of a remote row "
         "stays in its place; a tip and other postings stay",
         (copies, sorted(cands)),
         (3, ["pure storage|other|pnw", "pure storage|sled west|oregon", "pure storage|sled west|pnw",
              "temporal|sse|pnw", "workday|x|pnw"])),
        ("drop_board_copies: a remote copy marks the local row also_remote, the local copy takes the board row's date",
         ({k: (p.get("also_remote"), p.get("posted")) for k, p in cands.items() if k in ("pure storage|sled west|pnw", "temporal|sse|pnw")}),
         {"pure storage|sled west|pnw": (True, ago(20)), "temporal|sse|pnw": (True, ago(5))}),
        ("drop_board_copies: a remote board row the reader calls hybrid no longer takes its Seattle copy with it",
         (hy_keys, hy_gone, hy_left),
         (["temporal|security engineer|pnw", "temporal|security engineer|remote"], 1, [("pnw", "aggregator", True, ago(2), False)])),
        ("source_answered: by the source's id; a row from before the id by its label",
         grace, [False, True, False, True, True, True]),
        ("fails_closed: the listed sources decide, the found boards never",
         closed, [False, True, False, False, True, False]),
        ("main: found boards from the ledger; fails_closed; copies dropped before the twin steps; Jev carried before asked",
         ("all_sources(only, board_ledger)" in main_src, "if fails_closed(stats, only):" in main_src,
          0 < at("rules_pass(raw, board_ledger)") < at("drop_board_copies(cands)") < at("drop_tip_twins(")
          < at("carry_jev(cands, jev_cache)") < at("jev_key(p) not in jev_cache])[:JEV_MAX_PER_RUN]"),
          '"board_copies": board_copies' in main_src),
         (True, True, True, True)),
        ("main: the grace by source id, kept in the state and not on the page",
         ('"sid": p["source"]' in main_src, "if source_answered(j, stats):" in main_src,
          '"jobs": [{k: v for k, v in j.items() if k != "sid"} for j in rows]' in main_src),
         (True, True, True)),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


class FakeClock:
    """A clock that moves only when something sleeps on it: the Workday pacer's
    gaps and back-offs cost no real time in these tests."""

    def __init__(self):
        self.t = 0.0
        self.lock = threading.Lock()

    def __call__(self) -> float:
        with self.lock:
            return self.t

    def sleep(self, d: float) -> None:
        with self.lock:
            self.t += max(0.0, d)


@contextlib.contextmanager
def wd_stub(fake_http, clock: "FakeClock | None" = None):
    """splat.http_json answered by fake_http, and the Workday pacer on a fake clock."""
    clock = clock or FakeClock()
    real = splat.http_json, splat._WD
    splat.http_json, splat._WD = fake_http, splat.WdPacer(clock=clock, sleep=clock.sleep)
    try:
        yield clock
    finally:
        splat.http_json, splat._WD = real


LIMITED = "HTTPError: HTTP Error 429: Too Many Requests"


class FakeWorkday:
    """A stub Workday /jobs endpoint. facets: [(param, id, descriptor)]; jobs:
    [(title, externalPath, {param: [facet ids]}, locationsText)]. Several ids in
    one appliedFacets list are ORed, as Workday does (probed on Cisco, 2026-12-17);
    searchText matches the title; "total" comes with offset 0 only."""

    def __init__(self, facets, jobs):
        self.facets, self.jobs, self.calls = facets, jobs, []

    def __call__(self, url, body=None, *a, **k):
        body = body or {}
        self.calls.append(body)
        if body.get("limit") == 1:
            return {"total": len(self.jobs), "jobPostings": [],
                    "facets": [{"facetParameter": p, "values": [{"id": i, "descriptor": d}]} for p, i, d in self.facets]}
        hits = [j for j in self.jobs
                if all(set(ids) & set(j[2].get(p, [])) for p, ids in (body.get("appliedFacets") or {}).items())]
        q = (body.get("searchText") or "").lower()
        if q:
            hits = [j for j in hits if q in j[0].lower()]
        off = body.get("offset", 0)
        return {"total": len(hits) if off == 0 else 0,
                "jobPostings": [{"title": t, "externalPath": p, "locationsText": loc, "postedOn": "Posted Today"}
                                for t, p, _, loc in hits[off:off + body.get("limit", 20)]]}


def check_workday_zones() -> tuple[int, int]:
    """src_workday asks per zone (oregon, pnw, remote, in that order) with the
    zone's location facets in one list per location parameter that has kept
    facets; it reads a zone of up to WD_READ_ALL_PAGES pages whole and
    keyword-searches a bigger one."""
    checks = []
    facets = [("locations", "hil", "Hillsboro, Oregon"), ("locations", "pdx", "Portland, Oregon"),
              ("locations", "sea", "Seattle, Washington"), ("locations", "aus", "Austin, Texas"),
              ("locations", "rem", "Remote - US"),
              # A second location parameter: its own request, after the first one's in the zone.
              ("locationRegion", "or", "Oregon")]
    jobs = [
        # In Hillsboro and Austin: the Oregon zone's. Its group holds two facets,
        # so the row names the zone, not a city it may not be in.
        ("Cloud Engineer", "/job/Hillsboro/Cloud_R1", {"locations": ["hil", "aus"]}, "2 Locations"),
        # In Seattle and remote: the PNW zone's, whose one facet names it, and not
        # remote by its own text.
        ("Network Engineer", "/job/Seattle/Network_R2", {"locations": ["sea", "rem"]}, "2 Locations"),
        # In Portland and remote, with a place the row names itself.
        ("Security Analyst", "/job/Portland/Security_R3", {"locations": ["pdx", "rem"]}, "Portland, Oregon"),
        # Remote only: the remote zone's, labeled by its own text, remote.
        ("Site Reliability Engineer", "/job/Remote/SRE_R4", {"locations": ["rem"]}, "Remote - US"),
        # Austin only: in no kept zone, never fetched.
        ("Help Desk Technician", "/job/Austin/Help_R5", {"locations": ["aus"]}, "Austin, Texas"),
    ]
    stub = FakeWorkday(facets, jobs)
    st: dict = {}
    with wd_stub(stub):
        rows = splat.src_workday("acme", "wd5", "External", "Acme", "search", st)
    got = [(p["title"], p["location"], p["remote"]) for p in rows]
    checks.append(("src_workday: zones in precedence order, one row per posting, 'N Locations' named by its zone",
                   got, [("Cloud Engineer", "2 Locations, Oregon", False), ("Security Analyst", "Portland, Oregon", False),
                         ("Network Engineer", "Seattle, Washington", False), ("Site Reliability Engineer", "Remote - US", True)]))
    checks.append(("src_workday: each 'N Locations' label sits in its zone",
                   [splat.where(p["location"], p["remote"]) for p in rows], ["oregon", "oregon", "pnw", "remote"]))

    # A job that is not in its group's first facet: in Boise and Dallas, where the
    # PNW group lists Bellevue first. It is named by its zone, never "Bellevue".
    boise = FakeWorkday([("locations", "bel", "Bellevue, Washington"), ("locations", "boi", "Boise, Idaho"),
                         ("locations", "dal", "Dallas, Texas"), ("locations", "rem", "Remote - US"),
                         ("locations", "ral", "Remote - Alaska")],
                        [("Cloud Engineer", "/job/Boise/Cloud_R1", {"locations": ["boi", "dal"]}, "2 Locations"),
                         ("Network Engineer", "/job/Remote/Net_R2", {"locations": ["rem", "dal"]}, "2 Locations")])
    with wd_stub(boise):
        rows = splat.src_workday("acme", "wd5", "External", "Acme", "search")
    checks.append(("src_workday: 'N Locations' under a group of several facets names the zone",
                   [(p["location"], p["remote"], splat.where(p["location"], p["remote"])) for p in rows],
                   [("2 Locations, Washington or Idaho", False, "pnw"), ("2 Locations, Remote US", True, "remote")]))
    asked = [(c.get("appliedFacets"), c.get("searchText"), c.get("offset")) for c in stub.calls]
    checks.append(("src_workday: one request per zone, its facets in one list, no keyword for a small zone",
                   asked, [({}, "", 0), ({"locations": ["hil", "pdx"]}, "", 0), ({"locationRegion": ["or"]}, "", 0),
                           ({"locations": ["sea"]}, "", 0), ({"locations": ["rem"]}, "", 0)]))
    checks.append(("src_workday: requests counted", st, {"requests": 5}))

    # Workday ANDs two parameters, so each one with kept facets is read on its own:
    # a tie on kept facets where the first-listed parameter holds fewer jobs (Pax8,
    # census 2026-12-17), and a remote zone under a second parameter only (Nordstrom).
    multi = FakeWorkday(
        [("Location_Type", "lt", "Remote"), ("locations", "ru", "Remote - United States"),
         ("locations", "sea", "Seattle, WA"), ("locations", "nyc", "New York, NY"),
         ("locationHierarchy2", "rem", "Remote - US")],
        [("Cloud Engineer", "/job/Remote/A", {"Location_Type": ["lt"], "locations": ["ru"]}, "Remote - United States"),
         ("Network Engineer", "/job/Remote/B", {"locations": ["ru"]}, "Remote - United States"),
         ("Security Engineer", "/job/NYC/C", {"locations": ["nyc"], "locationHierarchy2": ["rem"]}, "Remote - US"),
         ("Systems Engineer", "/job/Seattle/D", {"locations": ["sea"]}, "Seattle, WA")])
    with wd_stub(multi):
        rows = splat.src_workday("acme", "wd5", "External", "Acme", "search")
    checks.append(("src_workday: every location parameter with kept facets is read, each posting once",
                   sorted(p["url"].rsplit("/", 1)[1] for p in rows), ["A", "B", "C", "D"]))
    checks.append(("src_workday: one request per zone and parameter",
                   [c.get("appliedFacets") for c in multi.calls[1:]],
                   [{"locations": ["sea"]}, {"Location_Type": ["lt"]}, {"locations": ["ru"]},
                    {"locationHierarchy2": ["rem"]}]))
    checks.append(("wd_zones: local mode keeps oregon and pnw only, a group per zone and parameter",
                   [(z, *f) for z, f, _ in splat.wd_zones(stub(None, {"limit": 1})["facets"], ("oregon", "pnw"))],
                   [("oregon", "locations"), ("oregon", "locationRegion"), ("pnw", "locations")]))

    # A zone whose no-keyword total takes more than WD_READ_ALL_PAGES pages is searched.
    pages = splat.WD_READ_ALL_PAGES
    big = [(f"Payroll Clerk {n}", f"/job/Portland/Clerk_R{n}", {"locations": ["pdx"]}, "Portland, Oregon")
           for n in range(pages * 20 + 1)]
    big += [("Cloud Security Engineer", "/job/Portland/CSE_R1", {"locations": ["pdx"]}, "Portland, Oregon")]
    stub = FakeWorkday([("locations", "pdx", "Portland, Oregon")], big)
    with wd_stub(stub):
        rows = splat.src_workday("acme", "wd5", "External", "Acme", "search")
    texts = [c.get("searchText") for c in stub.calls[1:]]
    checks.append(("src_workday: a big zone gets its first page, then one search per keyword",
                   (texts[0], texts[1:], len(rows)), ("", list(splat.WD_QUERIES), 21)))
    # Exactly WD_READ_ALL_PAGES pages: read whole, no keyword.
    stub = FakeWorkday([("locations", "pdx", "Portland, Oregon")], big[:pages * 20])
    with wd_stub(stub):
        rows = splat.src_workday("acme", "wd5", "External", "Acme", "search")
    checks.append(("src_workday: a zone of WD_READ_ALL_PAGES pages is read whole, stopping at its total",
                   (len(stub.calls), {c.get("searchText") for c in stub.calls}, len(rows)), (1 + pages, {""}, pages * 20)))
    # local mode reads every job under the zone, up to its 1,000 cap.
    stub = FakeWorkday([("locations", "pdx", "Portland, Oregon")], big)
    with wd_stub(stub):
        rows = splat.src_workday("acme", "wd5", "External", "Acme", "local")
    checks.append(("src_workday: local mode reads the zone whole", (len(rows), {c.get("searchText") for c in stub.calls}),
                   (1000, {""})))

    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


def check_workday_runner() -> tuple[int, int]:
    """fetch_sources: the Workday tenants run on their own threads, one per host,
    beside the main pool, and stop at WD_DEADLINE_MIN."""
    checks = []
    pdx = [("locations", "pdx", "Portland, Oregon")]
    one_job = [("Cloud Engineer", "/job/Portland/Cloud_R1", {"locations": ["pdx"]}, "Portland, Oregon")]

    # A Workday tenant waiting on its host does not hold up another source: each
    # waits for the other to start, which only finishes if they run side by side.
    wd_started, other_ran = threading.Event(), threading.Event()
    names: dict = {}
    stub = FakeWorkday(pdx, one_job)

    def slow_host(url, body=None, *a, **k):
        names["workday"] = threading.current_thread().name
        wd_started.set()
        other_ran.wait(5)
        return stub(url, body)

    def other():
        names["other"] = threading.current_thread().name
        wd_started.wait(5)
        other_ran.set()
        return [splat.posting(title="Security Engineer", company="Other", url="https://x.test/1", location="Remote - US")]
    src = [("workday:acme", "Acme", splat.src_workday, ("acme", "wd5", "External", "Acme", "local")),
           ("other", "Other", other, ())]
    with wd_stub(slow_host):
        got = splat.fetch_sources(src)
    checks.append(("fetch_sources: Workday and another source side by side, results in source order",
                   [(s[0], len(rows), err, st) for s, rows, err, _, st in got],
                   [("workday:acme", 1, None, {"requests": 2, "http_429": 0}), ("other", 1, None, None)]))
    checks.append(("fetch_sources: the Workday tenant is not on a main-pool thread",
                   names["workday"].rsplit("_", 1)[0] != names["other"].rsplit("_", 1)[0], True))
    # Its requests and 429s go into the source's stats (jobs.json "sources") and the journal line.
    st = {s[0]: splat.source_stats(s[1], rows, err, 3.0, wd) for s, rows, err, _, wd in got}
    checks.append(("source_stats: a Workday tenant's requests and 429s, nothing new for other sources",
                   ({k: st["workday:acme"].get(k) for k in ("requests", "http_429")}, "requests" in st["other"]),
                   ({"requests": 2, "http_429": 0}, False)))
    checks.append(("source_line: the Workday counts in the journal",
                   [splat.source_line(sid, s).split() for sid, s in st.items()],
                   [["workday:acme", "OK", "1", "[2", "req,", "0", "x429,", "3s]"], ["other", "OK", "1"]]))

    # The deadline: on one host at WD_GAP a turn, two requests a tenant, a deadline
    # at 2 * WD_GAP lets the first tenant finish and fails the rest; another host is not touched.
    real_min = splat.WD_DEADLINE_MIN
    splat.WD_DEADLINE_MIN = 2 * splat.WD_GAP / 60
    src = [("workday:a", "A", splat.src_workday, ("a", "wd1", "S", "A", "local")),
           ("workday:b", "B", splat.src_workday, ("b", "wd1", "S", "B", "local")),
           ("workday:c", "C", splat.src_workday, ("c", "wd1", "S", "C", "local"))]
    try:
        with wd_stub(FakeWorkday(pdx, one_job)):
            got = splat.fetch_sources(src)
    finally:
        splat.WD_DEADLINE_MIN = real_min
    checks.append(("fetch_sources: tenants past the Workday deadline fail, so grace carries them",
                   [(s[0], err) for s, _, err, _, _ in got],
                   [("workday:a", None), ("workday:b", "Workday time budget spent"),
                    ("workday:c", "Workday time budget spent")]))
    stats = {s[0]: {"label": s[1], "ok": err is None} for s, _, err, _, _ in got}
    checks.append(("fetch_sources: a tenant out of time is a source that did not answer",
                   splat.source_answered({"sid": "workday:b"}, stats), False))

    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


def check_workday_pacing() -> tuple[int, int]:
    """Workday limits requests per source IP per host (measured 2026-12-17): every
    request to one host waits WD_GAP after the last, across threads; a 429 rests
    the host WD_BACKOFF and retries, WD_RETRIES times at most."""
    checks = []
    gap, backoff = splat.WD_GAP, splat.WD_BACKOFF

    # Two tenants on one host, four threads each taking turns: never closer than WD_GAP.
    clock = FakeClock()
    pacer = splat.WdPacer(clock=clock, sleep=clock.sleep)
    grants: list[float] = []
    glock = threading.Lock()

    def tenant():
        for _ in range(5):
            t = pacer.wait("wd1")
            with glock:
                grants.append(t)
    threads = [threading.Thread(target=tenant) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    grants.sort()
    checks.append(("pacer: 20 turns on one host from 4 threads, closest two at least WD_GAP apart",
                   (len(grants), min(b - a for a, b in itertools.pairwise(grants)) >= gap), (20, True)))
    # Another host is not held up by the first one's queue.
    checks.append(("pacer: another host takes its first turn at once", pacer.wait("wd5"), clock()))

    # A 429, then the host answers: one retry, WD_BACKOFF after the first try.
    sent: list[float] = []

    def once_limited(url, body=None, *a, **k):
        sent.append(splat._WD.clock())
        if len(sent) == 1:
            raise RuntimeError(LIMITED)
        return {"ok": True}
    st: dict = {}
    with wd_stub(once_limited):
        got = splat.wd_post("wd1", "https://x.wd1.myworkdayjobs.com/jobs", {}, st)
    checks.append(("wd_post: 429 then 200 answers, counted", (got, st), ({"ok": True}, {"requests": 2, "http_429": 1})))
    checks.append(("wd_post: the retry waits WD_BACKOFF", sent[1] - sent[0] >= backoff, True))

    # 429 on every try: WD_RETRIES retries, then the 429 is the tenant's error.
    def always_limited(url, body=None, *a, **k):
        raise RuntimeError(LIMITED)
    st = {}
    with wd_stub(always_limited):
        try:
            splat.wd_post("wd1", "https://x.wd1.myworkdayjobs.com/jobs", {}, st)
            err = None
        except RuntimeError as e:
            err = str(e)
    checks.append(("wd_post: 429 four times fails with the 429", (err, st),
                   (LIMITED, {"requests": 1 + splat.WD_RETRIES, "http_429": 1 + splat.WD_RETRIES})))

    # Other failures: three tries in all, as http_json gives; a 404 once.
    for msg, want in (("URLError: timed out", 3), ("HTTPError: HTTP Error 404: Not Found", 1)):
        def broken(url, body=None, *a, msg=msg, **k):
            raise RuntimeError(msg)
        st = {}
        with wd_stub(broken):
            try:
                splat.wd_post("wd5", "https://x.wd5.myworkdayjobs.com/jobs", {}, st)
            except RuntimeError:
                pass
        checks.append((f"wd_post: {msg} tried", st.get("requests"), want))

    # Past the deadline no turn is given.
    clock = FakeClock()
    pacer = splat.WdPacer(clock=clock, sleep=clock.sleep)
    pacer.deadline = gap * 2
    taken = []
    try:
        for _ in range(5):
            taken.append(pacer.wait("wd1"))
        err = None
    except RuntimeError as e:
        err = str(e)
    checks.append(("pacer: turns end at the deadline", (taken, err), ([0.0, gap], "Workday time budget spent")))

    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


def check_workday_reads() -> tuple[int, int]:
    """The read pass's Workday posting reads take turns on their host like the
    list requests (wd_call, _WD), on their own workers per host (start_reads),
    so ten tenants on wd1 never send 16 reads at once (review, 2026-12-17: the
    live read pass had 262 of 449 Workday rows unread on 429)."""
    checks = []
    gap, backoff = splat.WD_GAP, splat.WD_BACKOFF
    body = {"jobPostingInfo": {"jobDescription": "<p>" + "Cloud work. " * 80 + "</p>", "remoteType": "Remote"}}
    wd1 = [{"url": f"https://{t}.wd1.myworkdayjobs.com/en-US/External/job/Portland/Job_{n}"}
           for t in ("nike", "intel") for n in range(3)]
    wd5 = {"url": "https://acme.wd5.myworkdayjobs.com/External/job/Portland/Job_9"}
    other = {"url": "https://jobs.example.test/1"}
    sent: list = []
    lock = threading.Lock()
    clock = FakeClock()
    limited_once: set = set()

    def fake_get(url, as_json=True, headers=None):
        host = url.split(".")[1]
        with lock:
            sent.append((host, clock(), url))
        if url.endswith("Job_2") and url not in limited_once:
            limited_once.add(url)
            raise RuntimeError(LIMITED)
        return body

    real = splat.host_get, splat._WD
    splat.host_get, splat._WD = fake_get, splat.WdPacer(clock=clock, sleep=clock.sleep)
    try:
        threads = [threading.Thread(target=splat.fetch_posting, args=(p,)) for p in wd1 + [wd5]]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        times = sorted(t for h, t, _ in sent if h == "wd1")
        checks.append(("Workday reads: every read to one host waits its turn, WD_GAP apart across threads",
                       (len(times), min(b - a for a, b in itertools.pairwise(times)) >= gap), (len(wd1) + 2, True)))
        retried = {u: [t for _, t, v in sent if v == u] for u in limited_once}
        checks.append(("Workday reads: a 429 rests the host WD_BACKOFF and reads again",
                       sorted((len(ts), ts[1] - ts[0] >= backoff) for ts in retried.values()), [(2, True), (2, True)]))
        # wd1 has its next turn ahead; a read on another host goes at once.
        now = clock()
        splat.fetch_posting({"url": "https://acme.wd12.myworkdayjobs.com/External/job/Portland/Job_8"})
        checks.append(("Workday reads: another host is not held up by wd1's queue",
                       (splat._WD._next["wd1"] > now, [t for h, t, _ in sent if h == "wd12"]), (True, [now])))
        got = splat.fetch_posting(wd1[0])
        checks.append(("Workday reads: the posting still reads", (got["mode"], len(got["body"]) > 600), ("remote", True)))

        # Past the pass's end no turn is left: "deadline", which fold_read retries tomorrow.
        splat._WD.deadline = clock()
        facts = splat.read_facts({**wd1[0], "title": "Cloud Engineer", "company": "Nike", "track": "eng"}, "")
        checks.append(("Workday reads: a read with no turn left before the deadline is 'deadline'",
                       (facts["read"], facts.get("error")), (False, "deadline")))
    finally:
        splat.host_get, splat._WD = real

    # start_reads: Workday rows on their own workers per host, the rest on the pool.
    names: dict = {}
    todo = [("a", wd1[0]), ("b", wd1[3]), ("c", wd5), ("d", other),
            ("e", {**wd1[1], "body": "x" * splat.READ_MIN}),       # read from its own text: no fetch
            ("f", {**wd1[2], "ref": ("gh", "acme", 1)})]          # fetched through its ref, not Workday
    futs, exs = splat.start_reads(todo, lambda p: names.setdefault(p["url"], threading.current_thread().name))
    concurrent.futures.wait(futs)
    for ex in exs:
        ex.shutdown()
    pool = lambda k: dict(todo)[k]["url"]   # noqa: E731
    where_ran = {k: names[pool(k)].split("_")[0] for k in "abcdef"}
    checks.append(("start_reads: Workday reads on their host's workers, the rest on the pool",
                   (where_ran["a"], where_ran["b"], where_ran["c"], where_ran["d"] == where_ran["e"] == where_ran["f"],
                    where_ran["d"].startswith("wdread")),
                   ("wdread-wd1", "wdread-wd1", "wdread-wd5", True, False)))
    checks.append(("start_reads: every row submitted once", sorted(k for k, _ in futs.values()), list("abcdef")))

    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


def check_workday_30_plus() -> tuple[int, int]:
    """Workday's "Posted 30+ Days Ago" is more than 30 days (probed 2026-11-12:
    "30 Days Ago" was startDate today-30, the youngest "30+" today-31). It gives
    no date and drops in rules_pass, with its aggregator copies; it used to be
    read as exactly 30 days old and stay on the page for good."""
    import inspect as _inspect
    from datetime import timedelta as _td
    today = splat.NOW.date()
    ago = lambda n: (today - _td(days=n)).isoformat()   # noqa: E731

    # src_workday on a stubbed tenant: one Oregon facet, then its jobs.
    listed = [("Cloud Engineer", "/job/Portland/Cloud-Engineer_R1", "Posted 30+ Days Ago"),
              ("Network Engineer", "/job/Portland/Network-Engineer_R2", "Posted 30 Days Ago"),
              ("Systems Engineer", "/job/Portland/Systems-Engineer_R3", "Posted 29 Days Ago"),
              ("Security Engineer", "/job/Portland/Security-Engineer_R4", "Posted Today")]

    def fake(url, body=None, *a, **k):
        body = body or {}
        if body.get("limit") == 1:
            return {"facets": [{"facetParameter": "locations", "values": [{"id": "pdx", "descriptor": "Portland, Oregon"},
                                                                          {"id": "aus", "descriptor": "Austin, Texas"}]}]}
        # Asked with the Oregon zone's facets in one list, and nothing else.
        rows = listed if body.get("appliedFacets") == {"locations": ["pdx"]} else []
        return {"total": len(rows), "jobPostings": [{"title": t, "externalPath": p, "locationsText": "Portland, Oregon",
                                                     "postedOn": o} for t, p, o in rows]}
    with wd_stub(fake):
        wd = {p["title"]: p for p in splat.src_workday("acme", "wd5", "External", "Acme", "local")}

    # rules_pass over the tenant's rows and aggregators' copies.
    base = "https://acme.wd5.myworkdayjobs.com/External/job/Portland/"
    agg_base = "https://acme.wd5.myworkdayjobs.com/en-US/External/job/Portland/"

    def row(sid, title, path, posted=None, origin="company", company="Acme", loc="Portland, Oregon", remote=False, **kw):
        url = path if path.startswith("https://") else (agg_base if origin == "aggregator" else base) + path
        return sid, splat.posting(title=title, company=company, url=url, location=loc, remote=remote, posted=posted,
                                  origin=origin, **kw)
    raw = [
        # An aggregator's fresh-dated copy of the "30+" posting, listed before the
        # Workday row: still dropped, and does not take the row's place.
        row("foorilla", "Cloud Engineer", "Cloud-Engineer_R1", ago(3), "aggregator"),
        row("workday:acme", "Cloud Engineer", "Cloud-Engineer_R1", None, older_than=30),
        # The same posting under another employer name and place: dropped too.
        row("foorilla", "Cloud Engineer", "Cloud-Engineer_R1", ago(3), "aggregator", company="Acme Technology Inc",
            loc="Remote - US", remote=True),
        # Another posting with the same title and place: stays, with its own date.
        row("foorilla", "Cloud Engineer II", "Cloud-Engineer-II_R9", ago(3), "aggregator"),
        # A "30+" remote row: past the 14-day limit too.
        row("workday:acme", "Site Reliability Engineer", "SRE_R5", None, loc="Remote - US", remote=True, older_than=30),
        # "30 Days Ago" is a true date at the edge: it stays, dated.
        row("workday:acme", "Network Engineer", "Network-Engineer_R2", ago(30)),
        # Out of the tracks anyway: dropped by the title rules, not counted.
        row("workday:acme", "Registered Nurse", "Registered-Nurse_R6", None, older_than=30),
        # A member's tip of the "30+" posting keeps its own 30-day life.
        row("tips", "Cloud Engineer", "Cloud-Engineer_R1", ago(2), "member", loc="Seattle, WA"),
        # "More than 7 days" in a 30-day window: kept, and with no date rather than an invented one.
        row("workday:acme", "Help Desk Technician", "Help-Desk_R7", None, older_than=7),
    ]
    cands, older_by_board, n30 = splat.rules_pass(raw, {})
    kept = sorted((p["title"], p["origin"], p["posted"]) for p in cands.values())
    flipped, *_ = splat.rules_pass([raw[1], raw[0]], {})
    main_src = _inspect.getsource(splat.main)

    checks = [
        ("_wd_days: today, yesterday, N days", [splat._wd_days(s) for s in (
            "Posted Today", "Posted Yesterday", "Posted 2 Days Ago", "Posted 29 Days Ago", "Posted 30 Days Ago")],
         [ago(0), ago(1), ago(2), ago(29), ago(30)]),
        ("_wd_days: \"30+\" is no date", [splat._wd_days(s) for s in ("Posted 30+ Days Ago", "", None)], [None] * 3),
        ("_wd_older: only \"N+\" gives a bound", [splat._wd_older(s) for s in (
            "Posted 30+ Days Ago", "Posted 30 Days Ago", "Posted Today", None)], [30, None, None, None]),
        ("src_workday: \"30+\" carries no date and older_than 30; the rest their true dates",
         {t: (p["posted"], p["older_than"]) for t, p in wd.items()},
         {"Cloud Engineer": (None, 30), "Network Engineer": (ago(30), None), "Systems Engineer": (ago(29), None),
          "Security Engineer": (ago(0), None)}),
        ("wd_posting: the locale prefix and site do not matter, the posting does",
         (splat.wd_posting(base + "Cloud-Engineer_R1") == splat.wd_posting(agg_base + "Cloud-Engineer_R1"),
          splat.wd_posting(base + "Cloud-Engineer_R1") == splat.wd_posting(base + "Cloud-Engineer_R1-1"),
          splat.wd_posting("https://jobs.ashbyhq.com/acme/1")),
         (True, False, None)),
        ("rules_pass: \"30+\" rows and their aggregator copies drop; a true 30-day date, another posting and a tip stay",
         kept, sorted([("Cloud Engineer II", "aggregator", ago(3)), ("Network Engineer", "company", ago(30)),
                       ("Cloud Engineer", "member", ago(2)), ("Help Desk Technician", "company", None)])),
        ("rules_pass: counted in rows that would otherwise show, apart from the board dates",
         (n30, older_by_board), (4, 0)),
        ("rules_pass: the copy drops whichever comes first", sorted(p["origin"] for p in flipped.values()), []),
        ("main: workday_30_plus from the rules pass, published with the counts",
         ("cands, older_by_board, workday_30_plus = rules_pass(raw, board_ledger)" in main_src,
          '"workday_30_plus": workday_30_plus' in main_src), (True, True)),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            print(f"{label} = {g!r}, want {w!r}")
            bad += 1
    return bad, len(checks)


def check_amazon() -> tuple[int, int]:
    """src_amazon reads every place a listing names, not only the first (2026-12-17:
    jobs listed in Dallas and Seattle were dropped as Dallas)."""
    def loc(name):
        return splat.json.dumps({"normalizedLocation": name, "city": name.split(",")[0]})
    jobs = [
        {"id_icims": "1", "title": "Cloud Support Engineer", "job_path": "/en/jobs/1", "posted_date": "December 1, 2026",
         "normalized_location": "Dallas, Texas, USA",
         "locations": [loc("Dallas, Texas, USA"), loc("Seattle, Washington, USA"), loc("Dallas, Texas, USA")]},
        {"id_icims": "2", "title": "Network Engineer", "job_path": "/en/jobs/2", "posted_date": "December 1, 2026",
         "normalized_location": "Hillsboro, Oregon, USA", "locations": [loc("Hillsboro, Oregon, USA")]},
        {"id_icims": "3", "title": "Systems Engineer", "job_path": "/en/jobs/3", "posted_date": "December 1, 2026",
         "location": "US, WA, Seattle", "locations": ["not json"]},
    ]
    real = splat.http_json
    splat.http_json = lambda url, *a, **k: {"jobs": jobs}
    try:
        rows = splat.src_amazon()
    finally:
        splat.http_json = real
    got = [(r["location"], splat.where(r["location"], r["remote"])) for r in rows]
    want = [("Dallas, Texas, USA; Seattle, Washington, USA", "pnw"),
            ("Hillsboro, Oregon, USA", "oregon"),
            ("US, WA, Seattle", "pnw")]
    # A multi-place row names its key under the first place alone, its location until
    # 2026-12-17, and carry_jev reuses the answer cached there.
    old_key = splat.jev_key({**rows[0], "location": "Dallas, Texas, USA"})
    prev_keys = [r.get("jev_prev") for r in rows]
    cache = {old_key: {"track": "eng", "level": "mid", "seen": "2026-12-16"}}
    carried = splat.carry_jev({"k": rows[0]}, cache)
    # The searches: each PNW state alone, each new region's states in one call, and a
    # search that hits the 1,000-row cap says so in the run stats.
    calls = []
    full = [{"id_icims": f"s{i}", "title": "Security Engineer", "job_path": f"/en/jobs/s{i}",
             "normalized_location": "Austin, Texas, USA"} for i in range(100)]

    def fake(url, *a, **k):
        q = splat.urllib.parse.parse_qs(splat.urllib.parse.urlsplit(url).query)
        calls.append((q["base_query"][0], tuple(q["normalized_state_name[]"]), int(q["offset"][0])))
        if q["base_query"][0] == "security" and "Texas" in q["normalized_state_name[]"]:
            return {"hits": 2681, "jobs": full}
        return {"hits": 0, "jobs": []}
    real_sleep = splat.time.sleep
    splat.http_json, splat.time.sleep = fake, (lambda s: None)
    try:
        splat.SOURCE_NOTES.pop("amazon", None)
        splat.src_amazon()
        notes = splat.SOURCE_NOTES.pop("amazon", None)
    finally:
        splat.http_json, splat.time.sleep = real, real_sleep
    states = {s for _, s, _ in calls}
    checks = [
        ("src_amazon: every listed place, the first-listed first, each once", got, want),
        ("src_amazon: jev_prev on the multi-place row only, and carry_jev takes its answer",
         (prev_keys, carried, cache.get(splat.jev_key(rows[0]), {}).get("track")), ([old_key, None, None], 1, "eng")),
        ("src_amazon: six state lists, the new regions in one call each",
         sorted(len(s) for s in states), [1, 1, 1, 3, 9, 17]),
        ("src_amazon: DC by the name the API answers to", any("District of Columbia" in s for s in states), True),
        ("src_amazon: the cap, ten pages a search, and the capped search in the stats",
         (max(o for _, _, o in calls), notes), (900, {"capped": ["security in South"]})),
        ("src_amazon: 108 searches, a short one a page, the capped one ten", len(calls), 108 + 9),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            bad += 1
            print(f"{label} = {g!r}, want {w!r}")
    return bad, len(checks)


def check_regions() -> tuple[int, int]:
    """The new regions in the rules pass and on the page (2026-12-17): a row in
    several local zones carries them all, where stays the first, the age rule is
    30 days as for Oregon and WA/ID, and the page counts each region."""
    import inspect as _inspect
    from datetime import timedelta as _td
    today = splat.NOW.date()
    ago = lambda n: (today - _td(days=n)).isoformat()   # noqa: E731

    def gh(n, title, loc, posted, remote=False):
        return "greenhouse:acme", splat.posting(title=title, company="Acme", location=loc, remote=remote, posted=posted,
                                                url=f"https://job-boards.greenhouse.io/acme/jobs/{n}", origin="company")
    cands, _, _ = splat.rules_pass([
        gh(1, "Security Engineer", "Seattle, WA; Austin, TX", ago(3)),
        gh(2, "Network Engineer", "Hillsboro, OR; Austin, TX; New York, NY", ago(3)),
        gh(3, "Cloud Engineer", "Austin, TX", ago(20)),                  # 30 days for a new region
        gh(4, "Systems Engineer", "Phoenix, AZ", ago(31)),               # past 30
        gh(5, "SOC Analyst", "Remote - Texas", ago(20), True),           # past remote's 14
        gh(6, "Help Desk Technician", "Remote - Texas; Austin, TX", ago(3), True),
        gh(7, "Site Reliability Engineer", "New York, NY; Washington, DC", ago(3)),
        # Providence's shape: remote by its flag, its places a list of states.
        gh(8, "Security Engineer II", "WA, United States; TX, United States; OR, United States; NM, United States",
           ago(3), True),
    ], {})
    got = {p["title"]: (p["where"], p.get("regions")) for p in cands.values()}
    remote_too = sorted(p["title"] for p in cands.values() if p.get("also_remote"))
    # A remote twin folds into a new-region row as it does into an Oregon one.
    twins = {"acme|sre|south": {"where": "south", "posted": None}, "acme|sre|remote": {"where": "remote", "posted": None}}
    folded = splat.fold_remote_twins(twins)
    main_src = _inspect.getsource(splat.main)
    checks = [
        ("rules_pass: regions for a row in more than one local zone, where the first",
         got, {"Security Engineer": ("pnw", ["pnw", "south"]),
               "Network Engineer": ("oregon", ["oregon", "northeast", "south"]),
               "Cloud Engineer": ("south", None),
               "Help Desk Technician": ("remote", None),
               "Site Reliability Engineer": ("northeast", ["northeast", "south"]),
               "Security Engineer II": ("oregon", ["oregon", "pnw"])}),
        ("rules_pass: a remote job under Oregon or WA/ID is also_remote, and only it", remote_too,
         ["Security Engineer II"]),
        ("rules_pass: the job id's key keeps the first zone", sorted(k.rsplit("|", 1)[1] for k in cands),
         ["northeast", "oregon", "oregon", "pnw", "remote", "south"]),
        ("fold_remote_twins: a South row takes its remote twin", (folded, twins), (1, {"acme|sre|south": {
            "where": "south", "posted": None, "also_remote": True}})),
        ("main: regions on the page row, and a count for each new region",
         ('jobs[jid]["regions"] = p["regions"]' in main_src,
          'for z in ("northeast", "south", "southwest")' in main_src), (True, True)),
        # Jev and the reader stop at a cap: Oregon and WA/ID first, then the new regions, then remote.
        ("by_zone: home first, source order kept within a rank",
         [r["n"] for r in splat.by_zone([{"n": 1, "where": "remote"}, {"n": 2, "where": "south"},
                                         {"n": 3, "where": "oregon"}, {"n": 4, "where": "northeast"},
                                         {"n": 5, "where": "pnw"}, {"n": 6, "where": "remote"}])],
         [3, 5, 2, 4, 1, 6]),
        ("by_zone: the read pass's (key, row) pairs", [k for k, _ in splat.by_zone(
            [("a", {"where": "remote"}), ("b", {"where": "southwest"}), ("c", {"where": "pnw"})], row=lambda kp: kp[1])],
         ["c", "b", "a"]),
        ("main: both todo lists sorted before their caps",
         ("by_zone([p for p in cands.values() if jev_key(p) not in jev_cache])[:JEV_MAX_PER_RUN]" in main_src,
          "row=lambda kp: kp[1])[:READ_MAX_PER_RUN]" in main_src), (True, True)),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            bad += 1
            print(f"{label} = {g!r}, want {w!r}")
    return bad, len(checks)


def check_region_copies() -> tuple[int, int]:
    """An aggregator's one-place copy of a posting whose multi-region row already
    lists that place goes, so a chip lists the job once (review, 2026-12-17). A
    real main() run, its one source faked, then drop_region_copies alone."""
    import contextlib
    import io
    import json as _json
    import tempfile
    from datetime import timedelta as _td
    today = splat.NOW.date()
    ago = lambda n: (today - _td(days=n)).isoformat()   # noqa: E731
    amazon = "https://www.amazon.jobs/en/jobs/10620629/network-engineer"

    def row(company, loc, url, origin, **kw):
        return splat.posting(title="Network Engineer", company=company, location=loc, url=url, origin=origin,
                             posted=ago(3), **kw)

    def fake():
        return [row("Amazon", "Seattle, Washington, USA; Austin, Texas, USA", amazon, "company"),
                # Foorilla's copy: another slug, no www, a trailing slash.
                row("Amazon.com", "Austin, TX", "https://amazon.jobs/en/jobs/10620629/network-engineer-aws/",
                    "aggregator"),
                row("Amazon.com", "Phoenix, AZ", amazon, "aggregator")]   # a place the row does not list
    saved = (splat.STATE, splat.OUT, splat.STATE_DIR, splat.all_sources, splat.load_board_ledger, sys.argv)
    with tempfile.TemporaryDirectory() as d:
        dpath = Path(d)
        splat.STATE, splat.OUT, splat.STATE_DIR = dpath / "state.json", dpath / "jobs.json", dpath
        splat.all_sources = lambda only, ledger=None: [("fake", "Fake", fake, ())]
        splat.load_board_ledger = lambda: {}
        sys.argv = ["splat.py", "--dry-run", "--no-jev", "--only", "fake", "--dump", str(dpath / "page.json")]
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = splat.main()
            page = _json.loads((dpath / "page.json").read_text(encoding="utf-8"))
        finally:
            (splat.STATE, splat.OUT, splat.STATE_DIR, splat.all_sources, splat.load_board_ledger, sys.argv) = saved
    c = page["counts"]
    got = sorted((j["company"], j["where"], tuple(j.get("regions", ()))) for j in page["jobs"])

    def cand(company, where, origin, regions=None, **kw):
        p = {"company": company, "title": "Network Engineer", "url": "https://careers.example.com/jobs/7",
             "where": where, "origin": origin, "posted": None, **kw}
        return {**p, "regions": regions} if regions else p
    # A company row never goes for an aggregator's; a copy's also_remote and date move to the row it repeats.
    kept = {"a": cand("Example", "pnw", "aggregator", ["pnw", "south"]), "b": cand("Example", "south", "company")}
    moved = {"a": cand("Example", "pnw", "company", ["pnw", "south"]),
             "b": cand("Example", "south", "aggregator", also_remote=True, posted="2026-12-01")}
    drop = getattr(splat, "drop_region_copies", lambda cands: None)
    link = getattr(splat, "posting_link", lambda url: None)
    checks = [
        ("main: the one-place copy goes, the copy in another place stays", (rc, got),
         (0, [("Amazon", "pnw", ("pnw", "south")), ("Amazon.com", "southwest", ())])),
        ("main: region_copies counts it, and US-South counts the job once", (c.get("region_copies"), c["south"]), (1, 1)),
        ("drop_region_copies: a company row stays beside an aggregator's wider row",
         (drop(kept), sorted(kept)), (0, ["a", "b"])),
        ("drop_region_copies: the row kept takes the copy's also_remote and date",
         (drop(moved), moved["a"].get("also_remote"), moved["a"]["posted"]), (1, True, "2026-12-01")),
        ("posting_link: Amazon by job id, else the link less www, case, slash and fragment",
         (link("https://amazon.jobs/jobs/10620629"), link(amazon), link("HTTPS://WWW.Example.com/jobs/7/#apply"),
          link("https://example.com/jobs/7")),
         ("amazon:10620629", "amazon:10620629", "https://example.com/jobs/7", "https://example.com/jobs/7")),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            bad += 1
            print(f"{label} = {g!r}, want {w!r}")
    return bad, len(checks)


# where() on text built to make a regex backtrack: "Seattle " and 112 hyphens took
# 142 s in NAMESAKE (review, 2026-12-17), and a tip can carry any place text. The
# child process times each string; the parent stops it after WHERE_SPEED_BUDGET
# seconds, so a regression fails this check instead of hanging the tests.
WHERE_SPEED_MAX = 0.2      # seconds for one where()
WHERE_SPEED_BUDGET = 60    # seconds for the whole child
WHERE_SPEED_CHILD = """
import importlib.util, json, sys, time
from pathlib import Path
spec = importlib.util.spec_from_file_location("splat", Path(sys.argv[1]) / "splat.py")
splat = importlib.util.module_from_spec(spec)
spec.loader.exec_module(splat)
for i, (loc, flag) in enumerate(json.load(sys.stdin)):
    t = time.perf_counter()
    splat.where(loc, flag)
    print(i, round(time.perf_counter() - t, 4), flush=True)
"""


def where_speed_cases(n: int = 2000) -> list[tuple[str, bool]]:
    """Runs of n hyphens, spaces, dots, apostrophes, commas and mixes after each
    Oregon, WA/ID and new-region name, bare and with a state after them."""
    heads = ["Seattle", "Seattle ", "Portland", "Portland ", "Oregon", "Oregon ", "Washington", "Washington ",
             "Idaho", "Idaho ", "Winston-Salem", "Texas", "Texas ", "New York", "Austin", "Atlanta", "Phoenix",
             "Washington, DC", "TX", "Remote "]
    runs = ["-", " ", ".", "'", ",", " -", "- ", "-.", ".'", ", ", " ,", "a-", "a ", "-a", "' -.,", ", TX "]
    tails = ["", ", Texas", ", TX", ", New York, USA"]
    cases = [(h + (r * n)[:n] + t, False) for h in heads for r in runs for t in tails]
    return cases + [(loc, True) for loc, _ in cases[::len(tails)]]


def check_where_speed() -> tuple[int, int]:
    import json as _json
    import subprocess
    cases = where_speed_cases()
    try:
        r = subprocess.run([sys.executable, "-c", WHERE_SPEED_CHILD, str(ROOT)], input=_json.dumps(cases),
                           capture_output=True, text=True, timeout=WHERE_SPEED_BUDGET)
        out, err, late = r.stdout, r.stderr, None
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err, late = "", WHERE_SPEED_BUDGET
    times = {int(i): float(s) for i, s in (line.split() for line in out.splitlines() if line.strip())}
    slow = [(cases[i][0][:30], s) for i, s in sorted(times.items()) if s > WHERE_SPEED_MAX]
    bad = 0
    if late is not None or len(times) != len(cases):
        bad += 1
        stuck = cases[len(times)][0][:30] if len(times) < len(cases) else "?"
        print(f"where() speed: {len(times)}/{len(cases)} strings done in {late or 'the run'} s; stuck on {stuck!r}...",
              err[-300:])
    if slow:
        bad += 1
        print(f"where() over {WHERE_SPEED_MAX} s on {len(slow)} strings, first {slow[:3]!r}")
    return bad, 2


def check_moved_first_seen() -> tuple[int, int]:
    """A posting whose where moves (a namesake read right, Amazon's full place list)
    gets a new id; main() keeps yesterday's first_seen for it, and counts it neither
    new nor dropped (2026-12-17). A real main() run, its one source faked."""
    import contextlib
    import io
    import json as _json
    import tempfile
    from datetime import timedelta as _td
    today = splat.NOW.date()
    ago = lambda n: (today - _td(days=n)).isoformat()   # noqa: E731
    url = "https://www.amazon.jobs/en/jobs/1"
    old_id = splat.hashlib.sha1(b"amazon|network engineer|pnw").hexdigest()[:12]
    prev = {"jobs": {
        old_id: {"id": old_id, "title": "Network Engineer", "company": "Amazon", "url": url, "location": "Seattle, WA",
                 "where": "pnw", "track": "eng", "level": "mid", "posted": ago(15), "first_seen": ago(15),
                 "last_seen": ago(1), "sid": "fake"},
        "gone00000000": {"id": "gone00000000", "title": "Cloud Engineer", "company": "Amazon",
                         "url": "https://www.amazon.jobs/en/jobs/2", "location": "Seattle, WA", "where": "pnw",
                         "track": "eng", "level": "mid", "posted": ago(15), "first_seen": ago(15),
                         "last_seen": ago(1), "sid": "fake"}}}

    def fake():
        return [splat.posting(title="Network Engineer", company="Amazon", url=url,
                              location="Seattle, WA; Portland, OR", posted=ago(15))]
    saved = (splat.STATE, splat.OUT, splat.STATE_DIR, splat.all_sources, splat.load_board_ledger, sys.argv)
    with tempfile.TemporaryDirectory() as d:
        dpath = Path(d)
        (dpath / "state.json").write_text(_json.dumps(prev), encoding="utf-8")
        splat.STATE, splat.OUT, splat.STATE_DIR = dpath / "state.json", dpath / "jobs.json", dpath
        splat.all_sources = lambda only, ledger=None: [("fake", "Fake", fake, ())]
        splat.load_board_ledger = lambda: {}
        sys.argv = ["splat.py", "--dry-run", "--no-jev", "--only", "fake", "--dump", str(dpath / "page.json")]
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc = splat.main()
            page = _json.loads((dpath / "page.json").read_text(encoding="utf-8"))
        finally:
            (splat.STATE, splat.OUT, splat.STATE_DIR, splat.all_sources, splat.load_board_ledger, sys.argv) = saved
    rows = [(j["where"], j["first_seen"], j["id"] != old_id) for j in page["jobs"]]
    c = page["counts"]
    # API.md describes this carry, not the old "dropped and new" (review, 2026-12-17).
    api = " ".join((ROOT / "API.md").read_text(encoding="utf-8").split())
    checks = [
        ("API.md: a moved posting keeps first_seen and is neither new nor dropped",
         ("keeps that row's `first_seen`, and counts as neither new nor dropped" in api,
          "less those still listed under a new `id`" in api, "the place rules change; the row then counts" in api),
         (True, True, False)),
        ("main: the moved posting keeps its first_seen under its new id", (rc, rows), (0, [("oregon", ago(15), True)])),
        ("main: the moved posting is neither new nor dropped; the gone one is dropped",
         (c["new_today"], c["dropped_since_last_run"], c["carried"]), (0, 1, 0)),
        ("posting_key: company, title and URL, not where",
         splat.posting_key({"company": "Amazon.com", "title": "Network Engineer", "url": url}),
         splat.posting_key({"company": "Amazon", "title": "Network  Engineer", "url": url})),
    ]
    bad = 0
    for label, g, w in checks:
        if g != w:
            bad += 1
            print(f"{label} = {g!r}, want {w!r}")
    return bad, len(checks)


def check_all_oregon() -> tuple[int, int]:
    """A State of Oregon or Multnomah row is in Oregon whatever its text: a bare
    "Phoenix" is Phoenix, Oregon, never Arizona (2026-12-17, the new regions)."""
    texts = ["Phoenix", "Salem", "3 Locations", "Durham", "Remote"]

    def fake(url, body=None, *a, **k):
        return {"jobPostings": [{"title": "Information Systems Specialist 6", "externalPath": f"/job/x/R{i}",
                                 "locationsText": t, "postedOn": "Posted Today"} for i, t in enumerate(texts)]}
    real = splat.http_json
    splat.http_json = fake
    try:
        rows = splat.src_workday("oregon", "wd5", "SOR_External_Career_Site", "State of Oregon", "all_oregon")
    finally:
        splat.http_json = real
    got = [(r["location"], splat.where(r["location"], r["remote"])) for r in rows]
    want = [("Phoenix, Oregon", "oregon"), ("Salem", "oregon"), ("Oregon", "oregon"), ("Durham, Oregon", "oregon"),
            ("Remote, Oregon", "oregon")]
    if got != want:
        print(f"src_workday all_oregon = {got!r}, want {want!r}")
        return 1, 1
    return 0, 1


def check_eightfold() -> int:
    rows = splat.eightfold_rows(EIGHTFOLD_POSITIONS, "jobs.autodesk.com", "Autodesk")
    got = [(r["title"], r["url"], splat.where(r["location"], r["remote"]), r["remote"], r["posted"]) for r in rows]
    want = [("Software Development Manager, Horizontal Services", "https://jobs.autodesk.com/careers/job/1443152973589",
             "oregon", True, "2026-10-28"),
            ("Principal Visual Experience Designer", "https://jobs.autodesk.com/careers/job/1443154213410",
             "oregon", False, "2026-11-01")]
    if got != want:
        print(f"eightfold_rows = {got!r}, want {want!r}")
        return 1
    return 0


# The posting reader (2026-11-09): what code takes from a posting's own text.
PAY_TEXT = [
    ("The base pay range for this position is $120,000 - $150,000 per year.", "$120K–$150K/yr"),
    ("Salary range: $85K–$110K", "$85K–$110K/yr"),
    ("Pay: $25.00 - $32.50 per hour", "$25–$32/hr"),
    ("$43.36 - $58.10 Hourly", "$43–$58/hr"),
    ("Zone A: $150,000 to $200,000. Zone B: $135,000 to $180,000.", "$135K–$200K/yr"),  # pay zones: widest span
    ("between $90,000 and $110,000 annually", "$90K–$110K/yr"),
    ("$120,000.00 - $150,000.00 USD", "$120K–$150K/yr"),
    ("A $5,000 - $10,000 sign-on bonus and a 401(k) match.", None),  # a bonus is not pay
    ("Revenue grew from $5M to $50M last year.", None),
    ("No pay stated here.", None),
    # From the reader audit, 2026-11-09.
    ("USA, WA, Seattle - 115,600.00 - 160,000.00 USD annually", "$116K–$160K/yr"),  # Amazon: no $
    ("USA, CA, Sunnyvale - 122,600.00 - 185,000.00 USD annually\nUSA, WA, Redmond - 99,100.00 - 160,000.00 USD annually",
     "$99K–$185K/yr"),
    ("40 hours / week, Salary Range $121,000/year to $163,700/year.", "$121K–$164K/yr"),
    ("United States of America: Annual Salary USD 123,500 - 285,000 in Tennessee", "$124K–$285K/yr"),
    ("Salary: $122,000", "$122K/yr"),
    ("The salary range for this role is USD $ 195K. This range reflects the base salary only", "$195K/yr"),
    ("The base salary range for this position is $96,000 - $184,000. The estimated on-target earnings, or OTE, "
     "is $120,000 - $230,000.", "$96K–$184K/yr"),  # base beats OTE
]
YEARS_TEXT = [
    ("5+ years of experience in security operations", 5),
    ("Minimum of three (3) years of relevant experience", 3),
    ("2-4 years experience with Linux", 2),
    ("Bachelor's degree and 7 years of professional experience", 7),
    ("We have been in business for 25 years.", None),
    # From the reader audit, 2026-11-09: the first requirement, a bullet that opens with it, never a preferred one.
    ("- 5+ years of technical product or program management experience\n- 7+ years of working directly with "
     "engineering teams experience\n- 3+ years of software development experience", 5),
    ("Bachelor's Degree AND 2+ years technical experience\nOR Master's Degree AND 1+ year(s) technical experience\n"
     "OR 5+ years technical experience", 2),
    ("2 years of experience with software development or 1 year of experience with an advanced degree", 2),
    ("- 3+ years of one of the following related domains: SRE, systems engineering", 3),
    ("5+ years of experience in networking\nPreferred Qualifications\n10+ years of experience at scale", 5),
]
DAYS_TEXT = [
    ("This is a hybrid role, in the office three days a week.", 3),
    ("Work from our Seattle office 4 days per week", 4),
    ("Our team ships 5 days a week.", None),  # no office in the sentence
    ("This role is hybrid, requiring 2-3 days per week on-site at one of the posted locations.", 2),
    ("This role is hybrid, requiring 2x days per week on-site at one of the posted locations.", 2),
]
READER_URLS = [
    (splat.GH_URL, "https://job-boards.greenhouse.io/anthropic/jobs/4567", ("anthropic", "4567")),
    (splat.LEVER_URL, "https://jobs.lever.co/palantir/0a1b2c3d-0000-1111-2222-333344445555/apply",
     (None, "palantir", "0a1b2c3d-0000-1111-2222-333344445555")),
    (splat.WD_URL, "https://gdit.wd5.myworkdayjobs.com/en-US/External_Career_Site/job/Any-Location--Remote/Lead-Cloud-Architect_RQ231565-1",
     ("gdit", "wd5", "External_Career_Site", "job/Any-Location--Remote/Lead-Cloud-Architect_RQ231565-1")),
    (splat.EF_URL, "https://apply.careers.microsoft.com/careers/apply?pid=/careers/job/1970393557053979",
     ("apply.careers.microsoft.com", None, "1970393557053979")),
    (splat.EF_URL, "https://jobs.autodesk.com/careers/job/1443152973589", ("jobs.autodesk.com", "1443152973589", None)),
    (splat.ORACLE_URL, "https://eeho.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/jobsearch/job/349868",
     ("https://eeho.fa.us2.oraclecloud.com", "jobsearch", "349868")),
    (splat.WORKABLE_URL, "https://apply.workable.com/j/6D2ED2A2FC/apply", ("6D2ED2A2FC",)),
    (splat.SMARTR_URL, "https://jobs.smartrecruiters.com/Lakeshore/744000160292019-senior-it-security", ("Lakeshore", "744000160292019")),
]
JSONLD_PAGE = ('<html><script type="application/ld+json">{"@context":"https://schema.org","@type":"JobPosting",'
               '"description":"&lt;p&gt;Run the SOC.&lt;/p&gt;","jobLocationType":"TELECOMMUTE","baseSalary":'
               '{"@type":"MonetaryAmount","currency":"USD","value":{"@type":"QuantitativeValue","minValue":100000,'
               '"maxValue":130000,"unitText":"YEAR"}}}</script></html>')


def check_reader() -> tuple[int, int]:
    bad = total = 0

    def eq(label, got, want):
        nonlocal bad, total
        total += 1
        if got != want:
            bad += 1
            print(f"{label} = {got!r}, want {want!r}")

    for s, want in PAY_TEXT:
        eq(f"pay_from_text({s!r})", splat.pay_from_text(s), want)
    for s, want in YEARS_TEXT:
        eq(f"years_from_text({s!r})", splat.years_from_text(s), want)
    for s, want in DAYS_TEXT:
        eq(f"office_days({s!r})", splat.office_days(s), want)
    for rx, url, want in READER_URLS:
        m = rx.search(url)
        eq(f"{rx.pattern[:24]}… on {url}", m.groups() if m else None, want)
    eq("body_text(double-escaped)", splat.body_text("&lt;p&gt;Line one&lt;/p&gt;&lt;ul&gt;&lt;li&gt;A &amp;amp; B&lt;/li&gt;&lt;/ul&gt;"),
       "Line one\nA & B")
    eq("jsonld_posting", splat.jsonld_posting(JSONLD_PAGE), {"body": "Run the SOC.", "pay": "$100K–$130K/yr", "mode": "remote"})
    eq("snippet(clearance)", splat.snippet("About us.\nMust hold an active TS/SCI clearance.\nGreat perks.", splat.CLR_WORDS),
       "Must hold an active TS/SCI clearance.")
    # The posting's own words replace the company-name clearance guess, but only once it was read.
    j = {"clearance": False, "clearance_check": True}
    splat.apply_read(j, {"read": True, "clr": "none", "pay": "$90K–$110K/yr", "sub": "secops"})
    eq("apply_read(read, no clearance)", j, {"clearance": False, "salary": "$90K–$110K/yr", "sub": "secops", "read": True})
    j = {"clearance": False, "clearance_check": True, "salary": "$1–$2/hr"}
    splat.apply_read(j, {"read": False, "pay": "$90K–$110K/yr", "sub": "grc"})
    eq("apply_read(unread)", j, {"clearance": False, "clearance_check": True, "salary": "$1–$2/hr", "sub": "grc"})
    j = {"clearance": False}
    splat.apply_read(j, {"read": True, "clr": "top_secret"})
    eq("apply_read(top secret)", j, {"clearance": True, "clr": "top_secret", "read": True})
    # Listings supply the URLs the reader fetches: never this box, its network, or metadata.
    for host in ("127.0.0.1", "10.1.2.3", "192.168.1.5", "169.254.169.254", "::1", "localhost"):
        eq(f"public_host({host!r})", splat.public_host(host), False)
    for url in ("http://example.com/job", "https://127.0.0.1:8791/api/splat-intake", "file:///etc/passwd",
                "https://example.com:8791/job"):
        try:
            splat.host_get(url)
            got = "fetched"
        except RuntimeError:
            got = "refused"
        eq(f"host_get({url!r})", got, "refused")

    # From the branch review, 2026-11-09.
    for s, want in REVIEW_PAY:
        eq(f"pay_from_text({s!r})", splat.pay_from_text(s), want)
    for args, want in STRUCTURED_PAY:
        eq(f"structured_pay{args!r}", splat.structured_pay(*args), want)
    for s, want in REVIEW_YEARS:
        eq(f"years_from_text({s!r})", splat.years_from_text(s), want)
    for s, want in REVIEW_DAYS:
        eq(f"office_days({s!r})", splat.office_days(s), want)
    # A number word with a letter re.I folds reads as the number; it raised, and the
    # posting lost every fact the reader had found.
    for fn, s, want in ((splat.years_from_text, "Requirements\n- ſix years of experience in IT support", 6),
                        (splat.years_from_text, "You need at least fıve years of experience", 5),
                        (splat.office_days, "This role is hybrid, in the office thrέe days a week.", None),
                        (splat.office_days, "Hybrid: in the office fıve days a week.", 5)):
        # The reader's parsers must not raise, so a raise is reported as a failure.
        try:
            got = fn(s)
        except Exception as e:  # noqa: BLE001
            got = f"raises {type(e).__name__}"
        eq(f"{fn.__name__}({s!r})", got, want)
    # governmentjobs.com bars automated access (NEOGOV, 2026-11-11): never fetched, a subdomain
    # included; the name in another host's path is not that host.
    eq("NO_FETCH governmentjobs.com", bool(splat.NO_FETCH.search("https://www.governmentjobs.com/careers/portlandor/jobs/1")), True)
    eq("NO_FETCH bare host", bool(splat.NO_FETCH.search("https://governmentjobs.com")), True)
    eq("NO_FETCH on another host", bool(splat.NO_FETCH.search("https://evil.example/governmentjobs.com/careers/a/jobs/1")),
       False)
    eq("NO_FETCH lookalike host", bool(splat.NO_FETCH.search("https://notgovernmentjobs.com/x")), False)
    eq("fetch_posting skips governmentjobs.com", splat.fetch_posting({"url": "https://www.governmentjobs.com/careers/x/jobs/1"}),
       None)
    j = {"clearance": False}
    splat.apply_read(j, {"read": False, "clr": "top_secret"})
    eq("apply_read(unread, top secret)", j, {"clearance": True, "clr": "top_secret"})
    j = {"title": "Systems Administrator - TS/SCI w/ Poly", "clearance": True}
    splat.apply_read(j, {"read": True, "clr": "none"})
    eq("apply_read(title names a clearance)", j["clearance"], True)
    j = {"track": "eng"}
    splat.apply_read(j, {"read": True, "track": "cyber", "sub": "secops"})
    eq("apply_read(Kind from another track)", "sub" in j, False)
    # Hostile pages stay linear: 300 KB of unclosed "<script " and of "<" parse in well under a second each.
    for page in ("<script " * 37_500, "<" * 300_000):
        t0 = time.monotonic()
        splat.jsonld_posting(page)
        splat.body_text(page)
        eq(f"hostile page {page[:9]!r}… parsed fast", time.monotonic() - t0 < 2, True)
    # Jev down: two tries per question, and after JEV_BREAK failed questions no more calls.
    calls = []

    def down(*a, **k):
        calls.append(1)
        raise RuntimeError("HTTPError: HTTP Error 503")

    real, real_sleep = splat.http_json, splat.time.sleep
    splat.http_json, splat.time.sleep = down, (lambda s: None)
    try:
        for _ in range(splat.JEV_BREAK + 5):
            splat.jev_ask({"title": "x"}, {"manager": splat.MANAGER_Q}, "key")
        eq("jev breaker: calls made while Jev is down", len(calls), 2 * splat.JEV_BREAK)
        eq("jev breaker: open", splat.jev_open(), True)
    finally:
        splat.http_json, splat.time.sleep = real, real_sleep
        splat._JEV_FAILS[0] = 0
    # A server that drips its headers a byte at a time is cut off at the fetch deadline.
    eq("fetch deadline on dripped headers", fetch_against_drip(), "TimeoutError")
    return bad, total


def fetch_against_drip() -> str:
    """http_text with a 2 s deadline against a local server that sends one header
    byte every 0.5 s forever (each read stays under the socket timeout)."""
    import socket
    import threading
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    stop = threading.Event()

    def serve():
        conn, _ = srv.accept()
        conn.recv(4096)
        try:
            conn.sendall(b"HTTP/1.1 200 OK\r\n")
            while not stop.is_set():
                conn.sendall(b"X")
                time.sleep(0.5)
        except OSError:
            pass
        finally:
            conn.close()

    threading.Thread(target=serve, daemon=True).start()
    t0 = time.monotonic()
    try:
        splat.http_text(f"http://127.0.0.1:{srv.getsockname()[1]}/", tries=1, timeout=5, limit=1000,
                        opener=splat.PUBLIC, deadline=2)
        got = "answered"
    except RuntimeError as e:
        got = str(e).split(":")[0] if time.monotonic() - t0 < 4 else "too slow"
    finally:
        stop.set()
        srv.close()
    return got


REVIEW_PAY = [
    ("Sign-on bonus: $20,000 - $30,000.\nBase salary: $120,000 - $150,000", "$120K–$150K/yr"),
    ("This role includes a $30,000 - $50,000 sign-on bonus.", None),
    ("Base pay (not including bonus or equity): $100,000 - $130,000", "$100K–$130K/yr"),
    ("In addition to base salary, this role includes a $30,000 sign-on bonus.", None),
    ("Salary: up to $95,000 DOE", None),
    # The recheck, 2026-11-09: a set-aside range never turns into "$120/hr", and real base ranges stay.
    ("Sign-on bonus: $20,000 - $30,000", None),
    ("Salary Range: $120,000 - $150,000 plus bonus and equity", "$120K–$150K/yr"),
    ("Base salary, plus bonus and equity: $150,000 - $200,000", "$150K–$200K/yr"),
    ("Base salary $120,000 - $150,000\nBonus: 10% target", "$120K–$150K/yr"),
    ("Our designing team pays $120,000 - $150,000", "$120K–$150K/yr"),
    ("Sign-on bonus\n$30,000 - $50,000\nBase salary\n$120,000 - $150,000", "$120K–$150K/yr"),  # labels as headings
    ("The base salary range is $96,000 - $184,000 (not including commission).", "$96K–$184K/yr"),
]
STRUCTURED_PAY = [
    ((5000, 7000, "MONTH"), None),  # monthly is not shown as a year
    ((100000, 130000, "YEAR"), "$100K–$130K/yr"),
    ((45, 60, "per-hour-wage"), "$45–$60/hr"),
    ((45, 60, "per-year-salary"), None),  # the size disagrees with the label
    ((90000, 110000, None), "$90K–$110K/yr"),
]
REVIEW_YEARS = [
    ("With over 10 years of experience in the industry, Acme is a leader.\nRequirements\n- 3+ years of experience "
     "in IT support", 3),
    ("Founded 12 years ago, we bring experience to every client.\n- 2+ years in a help desk role", 2),
    ("A 2 year degree and 3 years of experience in networking", 3),
    ("We are looking for someone with 5+ years of experience in cloud security", 5),
    ("Requirements\n- 5+ years of experience supporting users across the US", 5),  # "US" is not "us"
    ("We require 4+ years of experience with Windows Server", 4),
    ("Qualifications\n- 5+ years program management in a technology organization\n- PMP preferred", 5),
]
REVIEW_DAYS = [
    ("This position is hybrid with the flexibility to work remotely up to 2 days per week.", None),
    ("Hybrid: work from home 2 days a week.", None),
    ("Hybrid schedule: in the office 3 days a week.", 3),
    ("Hybrid (3 days/week in office, 2 days remote)", 3),
    ("This is a hybrid role: in the office 3 days a week and remote 2 days a week.", 3),
    ("This role is not remote; on-site 5 days a week in Hillsboro.", 5),
    ("Hybrid: on-site 3 days a week supporting VMware virtualization and storage", 3),
]


def main() -> int:
    reader_bad, reader_total = check_reader()
    board_bad, board_total = check_board_dates()
    title_bad, title_total = check_title_dates()
    board_bad, board_total = board_bad + title_bad, board_total + title_total
    auto_bad, auto_total = check_auto_boards()
    wd30_bad, wd30_total = check_workday_30_plus()
    amazon_bad, amazon_total = check_amazon()
    allor_bad, allor_total = check_all_oregon()
    reg_bad, reg_total = check_regions()
    moved_bad, moved_total = check_moved_first_seen()
    speed_bad, speed_total = check_where_speed()
    copy_bad, copy_total = check_region_copies()
    pace_bad, pace_total = check_workday_pacing()
    read_bad, read_total = check_workday_reads()
    run_bad, run_total = check_workday_runner()
    zone_bad, zone_total = check_workday_zones()
    wd30_bad = wd30_bad + pace_bad + read_bad + run_bad + zone_bad
    wd30_total = wd30_total + pace_total + read_total + run_total + zone_total
    bad = (check_eightfold() + check_usajobs() + check_tips() + check_fold_remote_twins() + reader_bad + board_bad
           + auto_bad + wd30_bad + amazon_bad + allor_bad + reg_bad + moved_bad + speed_bad + copy_bad)
    for args, want in MONEY:
        if splat.money(*args) != want:
            bad += 1
            print(f"money{args!r} = {splat.money(*args)!r}, want {want!r}")
    for summary, want in ASHBY_PAY:
        if splat.ashby_pay(summary) != want:
            bad += 1
            print(f"ashby_pay({summary!r}) = {splat.ashby_pay(summary)!r}, want {want!r}")
    for raw, want in MOJIBAKE:
        if splat.unmojibake(raw) != want:
            bad += 1
            print(f"unmojibake({raw!r}) = {splat.unmojibake(raw)!r}, want {want!r}")
    # posting() repairs every text field a source hands it, and the job id stays put.
    garbled = splat.posting(title="Engineer â\u0080\u0094 Cloud", company="Sothebyâ\u0080\u0099s",
                            location="Remote · MÃ¼nchen", desc="CafÃ©", body="CafÃ©")
    got = tuple(garbled[k] for k in ("title", "company", "location", "desc", "body"))
    if got != ("Engineer — Cloud", "Sotheby’s", "Remote · München", "Café", "Café"):
        bad += 1
        print(f"posting() mojibake fields = {got!r}")
    if splat.norm("Engineer â\u0080\u0094 Cloud") != splat.norm("Engineer — Cloud"):
        bad += 1
        print("norm() differs between a garbled and a repaired title, so the job id would change")
    # A garbled no-break space ("Â" + U+00A0) is half whitespace: text() and body_text()
    # repair it before they fold whitespace, or the fold splits it first.
    html_in = "<p>Weâ\u0080\u0099re hiring.Â Apply</p><p>CafÃ©</p>"
    for fn, want in ((splat.text, "We’re hiring. Apply Café"), (splat.body_text, "We’re hiring. Apply\nCafé")):
        if fn(html_in) != want:
            bad += 1
            print(f"{fn.__name__}({html_in!r}) = {fn(html_in)!r}, want {want!r}")
    for name, pattern, cases in (("AGENCY", splat.AGENCY, AGENCY), ("FEDERAL", splat.FEDERAL, FEDERAL)):
        for company, want in cases:
            if bool(pattern.search(company)) != want:
                bad += 1
                print(f"{name}.search({company!r}) = {not want}, want {want}")
    for loc, flag, want in WHERE:
        # where() must never raise, so a raise is reported as a failure.
        try:
            got = splat.where(loc, flag)
        except Exception as e:  # noqa: BLE001
            got = f"raises {type(e).__name__}"
        if got != want:
            bad += 1
            print(f"where({loc!r}, {flag}) = {got!r}, want {want!r}")
    for loc, flag, want in REGIONS:
        got = splat.regions(loc, flag)
        if got != want:
            bad += 1
            print(f"regions({loc!r}, {flag}) = {got!r}, want {want!r}")
    for loc, flag, want in ALSO_REMOTE:
        got = splat.also_remote(loc, flag) if hasattr(splat, "also_remote") else None
        if got != want:
            bad += 1
            print(f"also_remote({loc!r}, {flag}) = {got!r}, want {want!r}")
    for title, want in TRACK:
        got = splat.rule_track(title)
        if got != want:
            bad += 1
            print(f"rule_track({title!r}) = {got!r}, want {want!r}")
    for title, hint, want in LEVEL:
        got = splat.rule_level(title, hint)
        if got != want:
            bad += 1
            print(f"rule_level({title!r}, {hint!r}) = {got!r}, want {want!r}")
    for title, want in TRACK_SEC_TOPIC:
        got = splat.rule_track(title, True)
        if got != want:
            bad += 1
            print(f"rule_track({title!r}, sec_topic) = {got!r}, want {want!r}")
    for title, tech, want in TRACK_PM:
        got = splat.rule_track(title, tech_employer=tech)
        if got != want:
            bad += 1
            print(f"rule_track({title!r}, tech_employer={tech}) = {got!r}, want {want!r}")
    for title, want in LEVEL_PM:
        got = splat.rule_level(title, None, "pm")
        if got != want:
            bad += 1
            print(f"rule_level({title!r}, track='pm') = {got!r}, want {want!r}")
    for title, sa, want in TRACK_SE:
        got = splat.rule_track(title, tech_employer=sa, sa_employer=sa)
        if got != want:
            bad += 1
            print(f"rule_track({title!r}, sa_employer={sa}) = {got!r}, want {want!r}")
    for title, want in LEVEL_SE:
        got = splat.rule_level(title, None, "se")
        if got != want:
            bad += 1
            print(f"rule_level({title!r}, track='se') = {got!r}, want {want!r}")
    for f, p, want in READ_DUE:
        got = splat.read_due(f, p)
        if got != want:
            bad += 1
            print(f"read_due({f!r}, {p!r}) = {got!r}, want {want!r}")
    for old, facts, err, jf, want in FOLD_READ:
        reads = {"k": dict(old)} if old else {}
        shown = splat.fold_read(reads, "k", dict(facts), facts["track"], err, jf)
        after = reads.get("k")
        if after and after.get("seen") == splat.TODAY:
            after = {**after, "seen": "TODAY"}
        got = ("new" if shown is not None else "cached", after)
        if got != want:
            bad += 1
            print(f"fold_read(old={old!r}, {facts!r}, err={err!r}) = {got!r}, want {want!r}")
    for title, track, f, tech, want in NOT_PRESALES:
        got = splat.not_presales({"title": title, "track": track, "sec_topic": False}, f, tech)
        if got != want:
            bad += 1
            print(f"not_presales({title!r}, {track}, {f!r}) = {got!r}, want {want!r}")
    for where_, f, want in NOT_REMOTE:
        got = splat.not_remote({"where": where_}, f)
        if got != want:
            bad += 1
            print(f"not_remote({where_}, {f!r}) = {got!r}, want {want!r}")
    # A remote listing that names a city in a region still drops when its posting
    # reads hybrid, and the stated reason says so rather than "an office the listing
    # does not name" (review, 2026-12-17).
    for loc, flag in NOT_REMOTE_NAMED:
        w = splat.where(loc, flag)
        got = (w, splat.not_remote({"where": w}, {"read": True, "mode": "hybrid"}))
        if got != ("remote", True):
            bad += 1
            print(f"where/not_remote({loc!r}, {flag}) = {got!r}, want ('remote', True)")
    readme = " ".join((ROOT / "README.md").read_text(encoding="utf-8").split())
    stale = "office the listing does not name"
    if stale in " ".join((splat.not_remote.__doc__ or "").split()) or stale in readme:
        bad += 1
        print(f"not_remote's docstring or README still gives the reason {stale!r}")
    for url, want in MIDDLEMAN_URLS:
        got = bool(splat.MIDDLEMAN.search(url))
        if got != want:
            bad += 1
            print(f"MIDDLEMAN.search({url!r}) = {got!r}, want {want!r}")
    for title, rt, jt, want in CROSS_CONFIRM:
        p = {"title": title, "track": rt, "level": "mid", "clearance": False}
        kept = splat.apply_jev(p, {"track": jt, "level": "mid", "clearance": False})
        got = p["track"] if kept else None
        if got != want:
            bad += 1
            print(f"apply_jev({title!r}, rules {rt}, jev {jt}) = {got!r}, want {want!r}")
    se_subs = [("Sales Engineer", True, "sesec"), ("Security Solutions Engineer", False, "sesec"),
               ("Solutions Architect", False, None)]
    for title, topic, want in se_subs:
        if splat.se_sub(title, topic) != want:
            bad += 1
            print(f"se_sub({title!r}, {topic}) = {splat.se_sub(title, topic)!r}, want {want!r}")
    # Every Kind key is unique across tracks: the page looks a Kind up by its key alone.
    keys = [k for q in splat.SUB_Q.values() for k in q["criteria"] if k != "other"]
    if len(keys) != len(set(keys)) or not set(keys) <= set(splat.SUB_LABEL):
        bad += 1
        print(f"SUB_Q keys not unique or not all labelled: {keys}")
    if not set(splat.CONFIRM) < set(splat.TRACKS) or set(splat.JEV_QUESTIONS["track"]["criteria"]) != set(splat.TRACKS):
        bad += 1
        print("CONFIRM, TRACKS and Jev's track choices disagree")
    for sid, want in TECH_SOURCE:
        if splat.tech_source(sid) != want:
            bad += 1
            print(f"tech_source({sid!r}) = {splat.tech_source(sid)!r}, want {want!r}")
    for title, rt, rl, jt, jl, want in APPLY_JEV:
        p = {"title": title, "track": rt, "level": rl, "clearance": False}
        kept = splat.apply_jev(p, {"track": jt, "level": jl, "clearance": False} if jt else None)
        got = (p["track"], p["level"]) if kept else None
        if got != want:
            bad += 1
            print(f"apply_jev({title!r}, rules {rt}/{rl}, jev {jt}/{jl}) = {got!r}, want {want!r}")
    for a, b in NORM:
        if splat.norm(a) != splat.norm(b):
            bad += 1
            print(f"norm({a!r}) = {splat.norm(a)!r} != norm({b!r}) = {splat.norm(b)!r}")
    total = (len(WHERE) + len(REGIONS) + len(TRACK) + len(TRACK_SEC_TOPIC) + len(TRACK_PM) + len(LEVEL_PM) + len(LEVEL) + len(NORM)
             + len(TECH_SOURCE) + len(APPLY_JEV) + len(MONEY) + len(ASHBY_PAY) + len(MOJIBAKE) + 4 + len(AGENCY) + len(FEDERAL) + 4 + reader_total
             + board_total + auto_total + wd30_total + amazon_total + allor_total + reg_total + moved_total
             + len(TRACK_SE) + len(LEVEL_SE) + len(READ_DUE) + len(se_subs) + 2 + len(FOLD_READ) + len(CROSS_CONFIRM) + len(NOT_PRESALES) + len(NOT_REMOTE) + len(MIDDLEMAN_URLS)
             + len(ALSO_REMOTE) + speed_total + copy_total + len(NOT_REMOTE_NAMED) + 1)
    print(f"{total - bad}/{total} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
