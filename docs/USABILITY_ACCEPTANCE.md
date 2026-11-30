# Realistic acceptance questions and actual answers

Historical record for the preceding usability runtime. Current nightly pricing,
clarification continuation and measurements are in the [focused validation report](NIGHTLY_CONTINUATION.md).
Earlier answers, review findings and measurements below are preserved for their recorded revision.

The [questions and criteria](../data/quality/usability/cases.json) were frozen before candidate changes. Answers below are verbatim real inference on Qwen3 8B using the original GPU service. A subsequent type annotation and more specific missing-detail wording do not alter model decisions; production browser validation and final evaluations test the final runtime. Workflow status is separate from answer quality. Reviews assess supplied answer texts and criteria, not independently verified source-level accuracy or human certification.

The reconciled supplied-answer review is **9 pass / 4 partial / 0 fail**. The initial all-pass basic coverage review remains historical evidence; it did not resolve individual citation accuracy. The four partials (weekend, local, ft, f08) are retained from [quality notes](../data/quality/usability/acceptance_quality_notes.json). The [reconciled JSON](../data/quality/usability/acceptance_reconciled.json) records each original answer, verdict and limitation.

## weekend

**Question:** I want to travel to budapest for a weekend. I want to see the main attractions which are worth, i want to taste goulash, i will go with public transportation and taxi. calculate a budget for me for the whole weekend.

**Review:** provisional partial. The useful two-day plan, goulash, transport and unknown budget are supplied, but the final food-price claim adds prices in Hungarian forint or euros beyond its own Eat passage. The cited numerical examples are EUR; no conversion or current verification was established.

**Measured:** 18.027 s backend; 6 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/weekend.json).

Some proposed claims did not pass the grounding or relevance checks and were omitted.

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: visit the Parliament Building, the Museum of Ethnography, and St Stephen's Basilica, which are central attractions in Budapest's Belváros district. [1]

Day 2 suggestion: Andrássy Avenue: explore Andrássy Avenue, a UNESCO World Heritage Site with historic architecture, luxury boutiques, and notable landmarks like the Hungarian State Opera House. [2]

Lecsó Fast Food Restaurant: visit Lecsó Fast Food Restaurant in Angyalföld, which serves traditional Hungarian dishes including goulash. [3]

Ildikó's Kitchen: visit Ildikó's Kitchen in Víziváros, which offers traditional Hungarian food including goulash and pancakes. [4]

When using taxi services in Budapest, negotiate fares before starting the ride, especially after dark, and be cautious of drivers who may charge excessive rates. [5]

Use public transportation for getting around Budapest, with bus lines 100E and 200E serving the airport, and public transport maps available in metro stations and tram stops. [6]

Purchase a public transport ticket, pass, or Budapest Card to avoid fines for not having a ticket, as ticket inspectors may check passengers, especially on Sundays. [7]

Hungarian food, including goulash, is available at reasonable prices, with a budget lunch costing around €4 and an evening meal in a mid-range restaurant costing around €8-14, with prices in Hungarian forint or euros. [8]

Budget status: partially_priced. Currency: HUF. No priced subtotal is available; the requested trip costs remain unresolved.

- Accommodation (nights and room price unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Meals including requested food (meal count and prices unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Attraction admission (paid areas and ticket categories unverified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Public transport (ticket/pass choice and usage unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Taxi (ride count, distance and waiting time unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

To complete the estimate, provide the traveler count, accommodation nights, ticket/pass choices and taxi usage, plus assumed prices with explicit per-person/group and per-day/one-time units. Submit the original request together with those details; each request is independent.

Constraint verification is limited to the quoted evidence and arithmetic; full compliance is not confirmed: public transportation; taxi.

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

Unresolved checks: prices_or_price_basis_unverified.

Use Budapest's local currency, HUF (Hungarian forints), for the budget; no currency conversion is assumed.

Assume two sightseeing days for the weekend; accommodation nights and travel dates remain unspecified.

## local

**Question:** I want to travel to budapest for a weekend. I want to see the main attractions which are worth, i want to taste goulash, i will go with public transportation and taxi. calculate a budget for me for the whole weekend. Currency is local please.

**Review:** provisional partial. Coverage and HUF resolution succeed, but the food-price claim adds payment/currency wording not established by its individual Eat passage. The source examples remain historical EUR amounts.

**Measured:** 17.518 s backend; 6 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/local.json).

Some proposed claims did not pass the grounding or relevance checks and were omitted.

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: visit the Parliament Building, the Museum of Ethnography, and St Stephen's Basilica in the Central (Belváros) of Pest. [1]

Day 2 suggestion: Andrássy Avenue: explore Andrássy Avenue, a UNESCO World Heritage Site with Neo-Renaissance architecture and luxury boutiques. [2]

Lecsó Fast Food Restaurant: visit Lecsó Fast Food Restaurant in Angyalföld, known for its traditional Hungarian dishes and goulash. [3]

Ildikó's Kitchen: try Ildikó's Kitchen in Víziváros, which serves traditional Hungarian food including goulash and pancakes. [4]

When using taxi services in Budapest, negotiate fares before starting the ride, especially after dark, and be cautious of drivers taking passengers to different locations for higher fares. [5]

Use public transportation in Budapest, with bus lines 100E and 200E serving the airport, and public transport maps available in metro stations and tram stops. [6]

Purchase a public transport ticket, pass, or Budapest Card for a care-free trip, as ticket inspectors may check for compliance, especially on Sundays. [7]

Hungarian food, including goulash, is available at reasonable prices, with a budget lunch around €4 and an evening meal in a mid-range restaurant around €8-14, with prices in Hungarian forint or euros. [8]

Budget status: partially_priced. Currency: HUF. No priced subtotal is available; the requested trip costs remain unresolved.

- Accommodation (nights and room price unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Meals including requested food (meal count and prices unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Attraction admission (paid areas and ticket categories unverified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Public transport (ticket/pass choice and usage unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Taxi (ride count, distance and waiting time unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

To complete the estimate, provide the traveler count, accommodation nights, ticket/pass choices and taxi usage, plus assumed prices with explicit per-person/group and per-day/one-time units. Submit the original request together with those details; each request is independent.

Constraint verification is limited to the quoted evidence and arithmetic; full compliance is not confirmed: public transportation; taxi.

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

Unresolved checks: prices_or_price_basis_unverified.

Use Budapest's local currency, HUF (Hungarian forints), for the budget; no currency conversion is assumed.

Assume two sightseeing days for the weekend; accommodation nights and travel dates remain unspecified.

## huf

**Question:** I want to travel to budapest for a weekend. I want to see the main attractions which are worth, i want to taste goulash, i will go with public transportation and taxi. calculate a budget for me for the whole weekend. Use HUF.

**Review:** provisional pass. Both days, a goulash restaurant, public transport and taxi material are present; historical EUR food examples are not converted or added to the HUF total.

**Measured:** 18.850 s backend; 7 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/huf.json).

Some proposed claims did not pass the grounding or relevance checks and were omitted.

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: visit the Parliament Building, the Museum of Ethnography, and St Stephen's Basilica in the Central (Belváros) of Pest. [1]

Day 2 suggestion: Andrássy Avenue: explore Andrássy Avenue, a UNESCO World Heritage Site with Neo-Renaissance architecture and luxury boutiques. [2]

Ildikó's Kitchen: visit Ildikó's Kitchen, a traditional Hungarian restaurant that serves goulash and pancakes. [3]

Hungarian food, including goulash, is available at mid-range restaurants with prices around €8-14 for an evening meal. [4]

When using taxi services in Budapest, negotiate fares before starting the ride and be cautious of overcharging, especially at night. [5]

For public transportation, consider purchasing a Budapest Card for convenience and to avoid fines for not having a ticket. [6]

Public transport in Budapest includes buses, trams, and the metro, with maps available in metro stations and tram stops. [7]

Tabáni Gösser Restaurant: For a splurge on food, visit Tabáni Gösser Restaurant, which offers traditional Hungarian cuisine. [8]

Budget status: partially_priced. Currency: HUF. No priced subtotal is available; the requested trip costs remain unresolved.

- Accommodation (nights and room price unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Meals including requested food (meal count and prices unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Attraction admission (paid areas and ticket categories unverified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Public transport (ticket/pass choice and usage unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Taxi (ride count, distance and waiting time unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

To complete the estimate, provide the traveler count, accommodation nights, ticket/pass choices and taxi usage, plus assumed prices with explicit per-person/group and per-day/one-time units. Submit the original request together with those details; each request is independent.

Constraint verification is limited to the quoted evidence and arithmetic; full compliance is not confirmed: public transportation; taxi.

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

Unresolved checks: prices_or_price_basis_unverified.

Assume two sightseeing days for the weekend; accommodation nights and travel dates remain unspecified.

## ft

**Question:** I want to travel to budapest for a weekend. I want to see the main attractions which are worth, i want to taste goulash, i will go with public transportation and taxi. calculate a budget for me for the whole weekend. Please use Ft.

**Review:** provisional partial. The food-price claim gives EUR examples and then says with prices in HUF, an unsupported/ambiguous currency qualification. The actual calculator preserves HUF and unknown totals correctly; the answer still provides both days and all requested topics.

**Measured:** 16.660 s backend; 6 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/ft.json).

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: visit the Parliament Building, the Museum of Ethnography, and St Stephen's Basilica in the Central (Belváros) of Pest. [1]

Day 2 suggestion: Andrássy Avenue: explore Andrássy Avenue, a UNESCO World Heritage Site with Neo-Renaissance architecture and luxury boutiques. [2]

Lecsó Fast Food Restaurant: visit Lecsó Fast Food Restaurant in Angyalföld, known for its traditional Hungarian dishes and goulash. [3]

Ildikó's Kitchen: try Ildikó's Kitchen in Víziváros, which serves traditional Hungarian food including goulash and pancakes. [4]

Tabáni Gösser Restaurant: visit Tabáni Gösser Restaurant in Víziváros, which serves traditional Hungarian cuisine. [5]

Use a Budapest Card for public transportation to avoid fines and enjoy unlimited travel on buses, trams, and the metro. [6]

When using a taxi, negotiate the fare before starting the ride and ensure you have Hungarian forint or euros for payment. [7]

Hungarian food, including goulash, is affordable with budget lunches around €4 and mid-range dinners around €8-14, with prices in HUF. [8]

Public transport in Budapest includes bus lines 100E and 200E for the airport, with special fares applicable on 100E. [9]

Tourist Information Centre – City Park: The Tourist Information Centre – City Park offers free maps, guidebooks, and information about city parks and sightseeing tickets. [10]

Budget status: partially_priced. Currency: HUF. No priced subtotal is available; the requested trip costs remain unresolved.

- Accommodation (nights and room price unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Meals including requested food (meal count and prices unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Attraction admission (paid areas and ticket categories unverified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Public transport (ticket/pass choice and usage unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Taxi (ride count, distance and waiting time unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

To complete the estimate, provide the traveler count, accommodation nights, ticket/pass choices and taxi usage, plus assumed prices with explicit per-person/group and per-day/one-time units. Submit the original request together with those details; each request is independent.

Constraint verification is limited to the quoted evidence and arithmetic; full compliance is not confirmed: public transportation; taxi.

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

Unresolved checks: prices_or_price_basis_unverified.

Assume two sightseeing days for the weekend; accommodation nights and travel dates remain unspecified.

## forints

**Question:** I want to travel to budapest for a weekend. I want to see the main attractions which are worth, i want to taste goulash, i will go with public transportation and taxi. calculate a budget for me for the whole weekend. Estimate in Hungarian forints.

**Review:** provisional pass. Both days and all requested topics are supplied, with five explicit unknown budget categories and no complete affordability claim.

**Measured:** 17.432 s backend; 6 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/forints.json).

Some proposed claims did not pass the grounding or relevance checks and were omitted.

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: visit the Parliament Building, the Museum of Ethnography, and St Stephen's Basilica in the Central (Belváros) of Pest. [1]

Day 2 suggestion: Andrássy Avenue: explore Andrássy Avenue, a UNESCO World Heritage Site with Neo-Renaissance architecture and luxury boutiques. [2]

Lecsó Fast Food Restaurant: visit Lecsó Fast Food Restaurant in Angyalföld, known for its traditional Hungarian dishes and goulash. [3]

Ildikó's Kitchen: try Ildikó's Kitchen in Víziváros, which serves traditional Hungarian food including goulash and pancakes. [4]

When using taxi services in Budapest, negotiate the fare before starting the ride and be cautious of overcharging, especially after dark. [5]

Use public transportation in Budapest, with bus lines 100E and 200E serving the airport and public transport maps available in metro stations and tram stops. [6]

Purchase a public transport ticket, pass, or Budapest Card for a care-free trip, as ticket inspectors may check for compliance. [7]

Hungarian food, including goulash, is available at reasonable prices, with a budget lunch costing around €4 and an evening meal costing €8-14 in mid-range restaurants. [8]

Budget status: partially_priced. Currency: HUF. No priced subtotal is available; the requested trip costs remain unresolved.

- Accommodation (nights and room price unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Meals including requested food (meal count and prices unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Attraction admission (paid areas and ticket categories unverified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Public transport (ticket/pass choice and usage unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Taxi (ride count, distance and waiting time unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

To complete the estimate, provide the traveler count, accommodation nights, ticket/pass choices and taxi usage, plus assumed prices with explicit per-person/group and per-day/one-time units. Submit the original request together with those details; each request is independent.

Constraint verification is limited to the quoted evidence and arithmetic; full compliance is not confirmed: public transportation; taxi.

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

Unresolved checks: prices_or_price_basis_unverified.

Assume two sightseeing days for the weekend; accommodation nights and travel dates remain unspecified.

## mixed

**Question:** We are two travelers spending two days in Budapest. Suggest the main sights and somewhere to taste goulash. We will use public transport and taxis. Estimate our costs in EUR; we have no fixed spending ceiling.

**Review:** provisional pass. Two days, sights, named goulash restaurants, transport/taxi and unresolved EUR budget categories are supplied. The diagnostic answer redundantly asks for traveler count although two was extracted; final presentation wording was subsequently corrected without changing model decisions.

**Measured:** 18.430 s backend; 6 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/mixed.json).

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: visit the Parliament Building, the Museum of Ethnography, and St Stephen's Basilica in the Central (Belváros) of Pest, which is the administrative and business centre of Budapest. [1]

Day 2 suggestion: Andrássy Avenue: explore Andrássy Avenue, an iconic boulevard in Budapest, lined with Neo-Renaissance mansions and townhouses, and recognized as a UNESCO World Heritage Site. [2]

Lecsó Fast Food Restaurant: For goulash, visit Lecsó Fast Food Restaurant in Angyalföld, which serves traditional Hungarian fare including different types of goulash, with friendly English-speaking staff and a menu in English. [3]

Use public transport in Budapest by purchasing a ticket, pass, or Budapest Card to avoid fines, as ticket inspectors may check passengers, especially on Sundays. [4]

When using taxis in Budapest, negotiate fares before starting the ride, especially after dark, and be cautious of drivers who may charge exorbitant rates or take passengers to different locations. [5]

Ildikó's Kitchen: For goulash, visit Ildikó's Kitchen in Víziváros, which serves traditional Hungarian food including goulash and pancakes, with a menu in English. [6]

Hungarian food, including goulash, is often considered a local specialty, with prices ranging from €4 for a budget lunch to €8-14 for a mid-range evening meal, with above €20 per person considered expensive. [7]

Budget status: partially_priced. Currency: EUR. No priced subtotal is available; the requested trip costs remain unresolved.

- Accommodation (nights and room price unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Meals including requested food (meal count and prices unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Attraction admission (paid areas and ticket categories unverified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Public transport (ticket/pass choice and usage unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Taxi (ride count, distance and waiting time unspecified): unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

To complete the estimate, provide the traveler count, accommodation nights, ticket/pass choices and taxi usage, plus assumed prices with explicit per-person/group and per-day/one-time units. Submit the original request together with those details; each request is independent.

Constraint verification is limited to the quoted evidence and arithmetic; full compliance is not confirmed: public transport; taxis.

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

Unresolved checks: prices_or_price_basis_unverified.

## hotel

**Question:** Calculate only an assumed hotel cost of 40 EUR per group per day for 2 days, against a 100 EUR budget. No sightseeing recommendations.

**Review:** provisional pass. 80 EUR from 40 per group per day times two days, against 100 EUR; one analyzer call, calculator only.

**Measured:** 1.883 s backend; 1 model calls; workflow `completed`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/hotel.json).

Budget status: within_budget. Known subtotal: 80–80 EUR.

- Calculate only an assumed hotel cost of 40 EUR per group per day: 80–80 EUR; original price: 40.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

Destination defaults to the indexed Budapest corpus.

## ambiguous

**Question:** Calculate hotel 40 EUR for two days.

**Review:** provisional pass. No unit is guessed; explicit per-person/group and per-day/one-time basis is requested. The clarification remains wordier than necessary and redundantly mentions duration.

**Measured:** 3.705 s backend; 2 model calls; workflow `needs_clarification`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/ambiguous.json).

Specify travelers, duration and an explicit per-person/group and per-day/one-time price basis for: Calculate hotel 40 EUR for two days.

Destination defaults to the indexed Budapest corpus.

## attraction

**Question:** What can I see at the House of Terror in Budapest?

**Review:** provisional pass. The actual named House of Terror listing supports the Nazi/communist headquarters and basement-prison description. No current access is guaranteed.

**Measured:** 7.627 s backend; 4 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/attraction.json).

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Museum of Terror's House or House of Terror: The House of Terror in Budapest, located at VI. Andrássy út 60, was used by both Nazis and the communist-led Political Police/State Security Police as headquarters. It features a basement with a labyrinth of prisons where many people were jailed, starved, or beaten to death. [1]

Andrássy Avenue: The House of Terror is located on Andrássy Avenue, which is an iconic boulevard in Budapest, recognized as a UNESCO World Heritage Site. It links Erzsébet Square with the Városliget and is lined with Neo-Renaissance mansions and townhouses. [2]

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

## restaurant

**Question:** Where can I taste goulash in Budapest? Suggest a restaurant.

**Review:** provisional pass. Three named restaurants have individual goulash/tofu-goulash passages, with historical-source qualification.

**Measured:** 7.061 s backend; 4 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/restaurant.json).

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Lecsó Fast Food Restaurant: Lecsó Fast Food Restaurant on XIII. Szent István körút 10 is a good place to taste goulash in Budapest, offering different types of goulash as part of its à la carte menu. [1]

Ildikó's Kitchen: Ildikó's Kitchen on I, Fő utca 8 is a restaurant in Budapest where you can eat traditional Hungarian food, including goulash and pancakes. [2]

Edeni Vegan: Edeni Vegan on Iskola utca 31 is a cafeteria-style vegan restaurant in Budapest that recommends tofu goulash, with staff available to explain the dishes. [3]

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

## f06

**Question:** Suggest a three-day Budapest itinerary focused on museums and historic architecture. Cite the evidence for each day and do not invent travel times.

**Review:** provisional pass. All three days contain varied sourced museum/architecture suggestions and no invented journey durations. National Museum appears through duplicate corpus records on multiple days, which reduces itinerary quality; routes and daily feasibility remain unchecked.

**Measured:** 19.132 s backend; 5 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/f06.json).

Some proposed claims did not pass the grounding or relevance checks and were omitted.

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: National Museum: visit the National Museum in Józsefváros, which is one of the richest museums in Central Europe with five major divisions including archaeology, Middle Ages, modern era, numismatics, and historical paintings. [1]

Day 1 suggestion: Hungarian National Museum: visit the Hungarian National Museum in Erzsébetváros, which presents the relics dedicated to the history of Hungary and was inaugurated in 1802. [2]

Day 1 suggestion: visit the Applied Arts museum, which is located near Kálvin tér and is accessible by metro. [3]

Day 1 suggestion: Hauszmann House: visit the Hauszmann House in Víziváros, a three-storey house built in 1892 in Eclectic style by Hungarian architect Alajos Hauszmann. [4]

Day 2 suggestion: Dwelling Houses: visit the Dwelling Houses in Óbuda, which include one-story eclectic neo-classical houses with balconies and classicism-style corner houses built around 1780. [5]

Day 2 suggestion: Museum of Fine Arts: visit the Museum of Fine Arts in Városliget, which has a collection made up of older additions such as those from Buda Castle, the Esterházy and Zichy estates, as well as donations from individual collectors. [6]

Day 2 suggestion: visit the National Museum in Józsefváros, which was the fourth largest museum in Europe when it opened and became the symbol of the 1848-1849 Revolution. [7]

Day 3 suggestion: visit the Liszt Museum, which is the former home of Ferenc Liszt, the most famous Hungarian composer, and includes a collection of his personal objects and instruments. [8]

Day 3 suggestion: Foundry Museum: visit the Foundry Museum in North Buda, which is a preserved 18th-century foundry and part of the Hungarian Museum of Science, Technology and Transport. [9]

Day 3 suggestion: Town Hall: visit the Town Hall in Kőbánya, which is a historical building located at Szent László tér 29. [10]

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

## f08

**Question:** Plan two days in Budapest around Roman archaeology and museums for 2 travelers, with a 200 EUR ceiling. Calculate assumed hotel 45 EUR per group per day and meals 10 EUR per person per day. Keep any unknown admission costs unresolved.

**Review:** provisional partial. Both tools, two days and the 130 EUR known subtotal are correct. The Hungarian National Museum claim adds Józsefváros, while its own cited listing is headed Budapest/Erzsébetváros and states only Múzeum körút. Cross-passage location support is insufficient for this individual citation. Unselected church listings also clutter the unknown-cost breakdown.

**Measured:** 21.632 s backend; 5 model calls; workflow `partial`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/f08.json).

Some proposed claims did not pass the grounding or relevance checks and were omitted.

Historical Wikivoyage suggestions; prices, fares, access and availability below are not current verification:

Day 1 suggestion: National Museum: The National Museum in Budapest is one of the richest museums in Central Europe, featuring five major divisions including archaeology, Middle Ages, modern era, numismatics, and historical paintings, along with an archaeological library containing over 100,000 volumes. [1]

Day 1 suggestion: Hercules Villa: The Hercules Villa in Óbuda is an archaeological site that showcases the ruins of a Roman villa, with admission prices of 500 HUF for adults and 250 HUF for seniors and students. [2]

Day 1 suggestion: Porta Principalis Dextra: The Porta Principalis Dextra in Óbuda is an archaeological site that features the remains of the camp from the 2nd-3rd century CE, including Officers flats, tabernas, and the camp big baths, and is free to visit. [3]

Day 2 suggestion: Cella Trichora: The Cella Trichora in Óbuda is a site of late-Roman Christian cemetery and the ruins of an early Christian chapel, built around 360 CE, and is free to visit. [4]

Day 2 suggestion: Hungarian National Museum: The Hungarian National Museum in Józsefváros presents the relics dedicated to the history of Hungary, and was inaugurated in 1802. [5]

Day 2 suggestion: The National Museum in Budapest was the fourth largest museum in Europe when it opened and became a symbol of the 1848-1849 Revolution, with commemorations held on National Day (March 15). [6]

Budget status: partially_priced. Known subtotal: 130–130 EUR.

- Hotel: 90–90 EUR; original price: 45 EUR.

- Meals: 40–40 EUR; original price: 10 EUR.

- National Museum: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: €5.5, €3, photo €2, concert €5, Budapest-card discount.

- Hercules Villa: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: Adult: 500 HUF; senior, student: 250 HUF.

- Cella Trichora: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: Free to visit.

- Our Lady of the Stone Roman Catholic Parish Church: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Herminamező Holy Spirit Roman Catholic Parish Church: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Porta Principalis Dextra: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: Free to visit.

- Saint Anthony of Padua Roman Catholic Parish Church: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

- Saint Donatus Roman Catholic Chapel: unknown: Unknown or unsupported source price; requires an explicit price/category; original price: not supplied.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

To complete the estimate, provide the traveler count, accommodation nights, ticket/pass choices and taxi usage, plus assumed prices with explicit per-person/group and per-day/one-time units. Submit the original request together with those details; each request is independent.

These suggestions use historical Wikivoyage revisions. Prices, opening hours and availability remain unverified. Any day assignments are suggestions, not a feasibility-checked route.

Unresolved checks: prices_or_price_basis_unverified.

## f09

**Question:** Calculate my two-day Budapest budget for 2 travelers. Assumed hotel is 40 EUR per group per day, meals 15 EUR per person per day, and optional spa 30 EUR per person once. Ceiling 150 EUR. If over budget, you may remove only the optional spa.

**Review:** provisional pass. Actual over-budget calculation precedes one authorized optional-spa removal and recalculation to 140 EUR; no mandatory cost is omitted.

**Measured:** 3.176 s backend; 1 model calls; workflow `completed`.

[Raw response, citations and trace](../data/quality/usability/acceptance_release/f09.json).

Budget status: within_budget. Known subtotal: 140–140 EUR.

- Hotel: 80–80 EUR; original price: 40 EUR.

- Meals: 60–60 EUR; original price: 15 EUR.

Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.

User prices are supplied assumptions, not independently verified current offers.

Wikivoyage prices are historical source claims, never verified current prices.

Optional costs removed after validation: spa.

