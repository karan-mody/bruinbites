# School coverage

Every school publishes dining menus differently, so BruinBites reads menus through
**menu sources**: one plug-in per menu system. Once a system has a plug-in, adding another
school that uses it is a configuration entry, not new code.

Research done December 2026 from each school's public dining pages and from open-source
projects that read the same systems. Nothing here has been run against the live sites
yet (see "Verification" below).

## Menu systems

| Menu system | Used by (California) | Data available | Plug-in |
| --- | --- | --- | --- |
| UCLA Dining website | UCLA | Menus, diet icons, full nutrition per dish | Built |
| FoodPro (nutrition portal) | UC Santa Cruz, UC Riverside | Menus, diet/allergen icons, full nutrition label per dish | Built |
| Bon Appétit (cafebonappetit.com) | Claremont McKenna, Scripps, Pitzer, Santa Clara, Pepperdine | Menus, diet icons, full nutrition per dish | Built |
| Nutrislice | None confirmed in California yet (Yale, Johns Hopkins, Vanderbilt and many others nationally) | Menus, diet/allergen icons, full nutrition | Built |
| Cal Dining website (cal-dining plugin) | UC Berkeley | Today's menus, diet/allergen icons, no nutrition numbers | Built |
| UC Davis dining commons pages | UC Davis | Week menus, diet icons, nutrition per dish | Built |
| HDH dining pages | UC San Diego | Menus a week ahead, nutrition page per dish | Built |
| UCSB week menu page | UC Santa Barbara | Week menus, diet tags, no nutrition numbers | Built |
| MyDiningHub (Compass, GraphQL) | UC Irvine | Menus, allergens and diets, full nutrition | Built |
| bigZpoon allergen widget | UC Merced | Loaded by JavaScript in the browser; no public data feed found | Not yet |
| Own website or app | Stanford, USC, Pomona College, Occidental, SDSU, Sacramento State | Varies | Not yet: one plug-in each |
| Vendor platforms | Harvey Mudd and LMU (Sodexo / Aramark) | Varies; some need an API key | Not yet |
| PDF or image menus only | Cal State Long Beach, Fresno State, CSUN, Caltech (Google Sheets) | Dish names only, little or no nutrition | Not planned |
| No public online menu found | Cal Poly SLO, Cal Poly Pomona (third-party site to confirm), San José State, SF State, Chapman | — | Needs follow-up |

## Schools supported

| School | Dining locations | Menu system | Verify with |
| --- | --- | --- | --- |
| UCLA | Bruin Plate, De Neve, Epicuria at Covel, Spice Kitchen + 7 takeout spots | UCLA website | @ucla.edu, @g.ucla.edu |
| UC Berkeley | Café 3, Clark Kerr, Crossroads, Foothill | Cal Dining website | @berkeley.edu |
| UC Davis | Segundo, Tercero, Cuarto, Latitude | UC Davis pages | @ucdavis.edu |
| UC Irvine | Brandywine, The Anteatery | MyDiningHub | @uci.edu |
| UC San Diego | 64 Degrees, Canyon Vista, Club Med, Foodworx, OceanView, Pines, Sixth College, Café Ventanas, The Bistro | HDH pages | @ucsd.edu |
| UC Santa Barbara | Carrillo, De La Guerra, Portola, Ortega | UCSB week menus | @ucsb.edu |
| UC Santa Cruz | Cowell/Stevenson, Crown/Merrill, Porter/Kresge, Rachel Carson/Oakes, College Nine/John R. Lewis | FoodPro | @ucsc.edu |
| UC Riverside | Lothian, Glasgow | FoodPro | @ucr.edu |
| Claremont McKenna | Collins, plus Malott and McConnell (5C cross-dining) | Bon Appétit | @cmc.edu |
| Scripps | Malott, plus Collins and McConnell | Bon Appétit | @scrippscollege.edu |
| Pitzer | McConnell, plus Collins and Malott | Bon Appétit | @pitzer.edu |
| Santa Clara University | The Marketplace | Bon Appétit | @scu.edu |
| Pepperdine | Waves Café | Bon Appétit | @pepperdine.edu |

Subdomains of a school's domain also count (for example @students.pitzer.edu or
@umail.ucsb.edu).

### The UC system

Every UC campus with undergraduate dining is covered except UC Merced:

- **UC Merced** shows its Pavilion and Yablokoff Wallace menus only through a third-party
  allergen widget (bigZpoon) that loads in the browser. No public data feed was found,
  so it needs a browser-based reader or a data agreement with UC Merced Dining.
- **UCSF** is a graduate and health sciences campus with no undergraduate dining halls,
  so there is nothing to add.
- **UC Berkeley and UC Santa Barbara** publish menus and diet icons but no nutrition
  numbers, so their protein values come from BruinBites' hand-entered estimates (marked
  "est." on the site). UC Berkeley's page also shows only today's menu.

## Adding a school

1. If its menu system already has a plug-in (`backend/app/sources/`), add a
   `SchoolConfig` to `backend/app/schools.py` with its halls, email domains and the
   plug-in's settings (a FoodPro `locationNum`, a Bon Appétit café URL, a Nutrislice
   district and school). That's it: the API, sign-up and website pick it up.
2. Otherwise write a plug-in: a class with `fetch_menu(school, hall, date)` returning
   `ParsedItem`s, and `fetch_nutrition(school, recipe_id)` if nutrition lives on a
   separate page. Keep the parsing in pure functions and test them against a saved page.

Next in line: UT Austin and the Ivy League. Several of them (Yale, and many others
nationally) use Nutrislice, which already has a plug-in, so they mostly need
configuration once their district and school ids are confirmed.

## Verification

The development sandbox could not reach any of these sites, so each plug-in is written
against the documented page or API structure and tested against synthetic sample pages
shaped like the real ones (`backend/tests/fixtures/sources/`):

- UCLA: hall page layout used by several active student projects (2026).
- FoodPro: the short menu, long menu and nutrition label layouts used by the UCSC and UCR
  portals (both handled: UCR links each dish to its label on the short menu, UCSC only on
  each meal's long menu).
- Bon Appétit: the `Bamco.menu_items` / `Bamco.dayparts` data embedded in each café's day
  page, confirmed by an independent project in September 2026.
- Nutrislice: the public `api.nutrislice.com` weekly menu API.
- UC Berkeley, UC Davis, UC San Diego, UC Santa Barbara and UC Irvine: the page and API
  layouts used by active student projects for those campuses (fall 2026), and each
  campus's public menu pages.

The first live run of `python -m app.cli daily --school <slug>` per school is the real
test. If a site changed, the fix is limited to that school's plug-in.
