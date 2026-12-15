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
| Own website or app | UC Berkeley, UC Davis, UC San Diego, UC Santa Barbara, UC Merced, Stanford, USC, Pomona College, Occidental, SDSU, Sacramento State | Varies | Not yet: one plug-in each |
| Vendor platforms | UC Irvine (MyDiningHub), Harvey Mudd and LMU (Sodexo / Aramark) | Varies; some need an API key | Not yet |
| PDF or image menus only | Cal State Long Beach, Fresno State, CSUN, Caltech (Google Sheets) | Dish names only, little or no nutrition | Not planned |
| No public online menu found | Cal Poly SLO, Cal Poly Pomona (third-party site to confirm), San José State, SF State, Chapman | — | Needs follow-up |

## Schools supported

| School | Dining locations | Menu system | Email domains |
| --- | --- | --- | --- |
| UCLA | 4 dining halls + 7 takeout spots | UCLA website | ucla.edu, g.ucla.edu |
| UC Santa Cruz | 5 dining halls (discovered automatically) | FoodPro | ucsc.edu |
| UC Riverside | Glasgow, Lothian (discovered automatically) | FoodPro | ucr.edu |
| Claremont McKenna | Collins, Malott, McConnell (5C cross-dining) | Bon Appétit | cmc.edu, *.cmc.edu |
| Scripps | Malott, Collins, McConnell | Bon Appétit | scrippscollege.edu |
| Pitzer | McConnell, Collins, Malott | Bon Appétit | pitzer.edu, students.pitzer.edu |
| Santa Clara University | The Marketplace | Bon Appétit | scu.edu |
| Pepperdine | Waves Café | Bon Appétit | pepperdine.edu |

## Verification

The development sandbox could not reach these sites, so each plug-in is written against
the documented page or API structure and tested against saved samples:

- UCLA: hall page layout used by several active student projects (2026).
- FoodPro: a trimmed real capture of nutrition.sa.ucsc.edu from July 2026, plus the
  label page structure used by FoodPro readers at UMD and UConn.
- Bon Appétit: the `Bamco.menu_items` / `Bamco.dayparts` data embedded in each day page,
  confirmed by an independent project in September 2026.
- Nutrislice: the public `api.nutrislice.com` menu API used by many projects.

The first live run of `python -m app.cli daily` per school is the real test; if a site
changed, the fix is limited to that school's plug-in.
