# Website inventory

The proposed study sample contains **100 websites**, with 50 EU e-government sites and 50 e-commerce sites serving EU markets. It includes 10 registered pilot sites and four registered reserve sites.

**Implementation status** tracks the evaluator’s progress as of 19 November 2026.

- **Pilot** and **Reserve** identify registered sites. Original outcomes are from the `baseline` and `reserve` runs in the local `output/pilot/captures.sqlite` database. Counts show successful captures out of attempted pages. [Pilot registry](pilot/sites.csv) · [Reserve registry](pilot/reserve.csv)
- **Proposed** identifies a candidate awaiting evaluator registration and capture.

The 19 November access check led to two replacements. The Dutch-language federal services portal my.belgium.be replaces Belgium.be, which showed a CAPTCHA. Action Netherlands replaces bol, which reported an IP block. Both replacement entry pages rendered with HTTP 200 in the Firefox User-Agent check. my.belgium.be also rendered in the standard Chrome check. Action returned HTTP 403 with the standard Chrome User-Agent. Its Tranco rank is for the parent domain, `action.com`. [Original access comparison](WEBSITE_ACCESS_FIREFOX_UA_REPORT.md) · [Replacement check records](output/website-access/replacements.jsonl)

## E-government (50)

The sample includes a public-service portal for each EU member state and municipal websites in 23 EU capitals. National portal selection drew on the European Commission’s inventory and official public-service sites. [European Commission inventory of one-stop life-event portals](https://reforms-investments.ec.europa.eu/document/download/066285bb-b9b5-472e-ae03-d637d63f3d29_sl?filename=Comparative_Analysis_Report-updated.pdf)

### National portals (27)

| Website | Country | Implementation status | URL |
| --- | --- | --- | --- |
| oesterreich.gv.at | AT | Proposed | <https://www.oesterreich.gv.at/de> |
| my.belgium.be | BE | Replacement entry page verified | <https://my.belgium.be/nl> |
| Bulgarian eGovernment Portal | BG | Proposed | <https://egov.bg/wps/portal/egov/nachalo> |
| gov.hr (e-Citizens) | HR | Proposed | <https://gov.hr/> |
| Gov.cy | CY | Proposed | <https://www.gov.cy/en/> |
| Czech Public Administration Portal | CZ | Proposed | <https://portal.gov.cz/en> |
| Life in Denmark | DK | Pilot – 5/5 pages captured | <https://lifeindenmark.borger.dk/> |
| Estonian State Portal | EE | Pilot – 1/1 pages captured | <https://www.eesti.ee/eraisik/en/avaleht> |
| Suomi.fi | FI | Pilot – 5/5 pages captured | <https://www.suomi.fi/frontpage> |
| Service Public | FR | Proposed | <https://www.service-public.gouv.fr/> |
| Federal Administration Portal (Bundesportal) | DE | Proposed | <https://verwaltung.bund.de/portal/EN> |
| Gov.gr | GR | Proposed | <https://www.gov.gr/en> |
| Magyarország.hu | HU | Proposed | <https://magyarorszag.hu/> |
| Gov.ie | IE | Pilot – robots.txt unavailable | <https://www.gov.ie/en/> |
| National Register of Residents (ANPR) | IT | Proposed | <https://www.anagrafenazionale.interno.it/> |
| Latvija.gov.lv | LV | Proposed | <https://latvija.gov.lv/Home/> |
| Lithuanian eGovernment Gateway | LT | Proposed | <https://spp.epaslaugos.lt/en> |
| Guichet.lu | LU | Proposed | <https://guichet.public.lu/en/citoyens.html> |
| Servizz.gov | MT | Proposed | <https://www.servizz.gov.mt/en/Home> |
| NetherlandsWorldwide | NL | Pilot – 5/5 pages captured | <https://www.netherlandsworldwide.nl/> |
| Gov.pl | PL | Proposed | <https://www.gov.pl/web/gov> |
| Gov.pt | PT | Proposed | <https://www.gov.pt/> |
| ROePAS | RO | Proposed | <https://roepas.ro/ro/> |
| Slovensko.sk | SK | Proposed | <https://www.slovensko.sk/en/title> |
| eUprava | SI | Proposed | <https://e-uprava.gov.si/en.html> |
| General Access Point (Punto de Acceso General) | ES | Proposed | <https://administracion.gob.es/> |
| Information Sverige | SE | Proposed | <https://www.informationsverige.se/en/om-sverige.html> |

### Municipal websites (23)

| Website | Country | Implementation status | URL |
| --- | --- | --- | --- |
| Vienna | AT | Proposed | <https://www.wien.gv.at/en/> |
| City of Brussels | BE | Proposed | <https://www.brussels.be/> |
| Sofia | BG | Proposed | <https://www.sofia.bg/bg/home> |
| Zagreb | HR | Proposed | <https://www.zagreb.hr/> |
| Prague | CZ | Proposed | <https://praha.eu/home> |
| Copenhagen | DK | Proposed | <https://international.kk.dk/> |
| Tallinn | EE | Proposed | <https://www.tallinn.ee/en/> |
| Helsinki | FI | Proposed | <https://www.hel.fi/en> |
| Paris | FR | Proposed | <https://www.paris.fr/> |
| Berlin | DE | Proposed | <https://service.berlin.de/> |
| Athens | GR | Proposed | <https://eservices.cityofathens.gr/> |
| Budapest | HU | Proposed | <https://budapest.hu/varoshaza/fopolgarmesteri-hivatal/ugyintezes> |
| Dublin | IE | Proposed | <https://www.dublincity.ie/> |
| Rome | IT | Proposed | <https://www.comune.roma.it/web/it/home.page> |
| Riga | LV | Proposed | <https://www.riga.lv/en> |
| Vilnius | LT | Proposed | <https://paslaugos.vilnius.lt/> |
| Amsterdam | NL | Proposed | <https://www.amsterdam.nl/en/> |
| Warsaw | PL | Proposed | <https://warszawa19115.pl/> |
| Lisbon | PT | Proposed | <https://servicos.lisboa.pt/entrada> |
| Bratislava | SK | Proposed | <https://bratislava.sk/en> |
| Ljubljana | SI | Proposed | <https://www.ljubljana.si/sl> |
| Madrid | ES | Proposed | <https://sede.madrid.es/portal/site/tramites> |
| Stockholm | SE | Proposed | <https://start.stockholm/en/> |

## E-commerce (50)

The storefronts cover multiple EU markets and retail categories. The table uses global domain ranks from the Tranco ranking window ending 18 November 2026. [Tranco L5KW4](https://tranco-list.eu/list/L5KW4)

| Website | Market | Implementation status | URL | Tranco rank |
| --- | --- | --- | --- | ---: |
| Amazon Germany | DE | Proposed | <https://www.amazon.de/> | 385 |
| IKEA Ireland | IE | Pilot – 5/5 pages captured | <https://www.ikea.com/ie/en/> | 634 |
| eBay Germany | DE | Proposed | <https://www.ebay.de/> | 843 |
| Allegro Poland | PL | Proposed | <https://allegro.pl/> | 849 |
| OTTO | DE | Proposed | <https://www.otto.de/> | 893 |
| H&M Ireland | IE | Reserve – registered, pending | <https://www2.hm.com/en_ie/index.html> | 962 |
| Skroutz | GR | Proposed | <https://www.skroutz.gr/> | 1130 |
| Vinted France | FR | Proposed | <https://www.vinted.fr/> | 1196 |
| Cdiscount | FR | Proposed | <https://www.cdiscount.com/> | 1296 |
| Media Expert | PL | Proposed | <https://www.mediaexpert.pl/> | 1349 |
| Leroy Merlin France | FR | Proposed | <https://www.leroymerlin.fr/> | 1350 |
| Action Netherlands | NL | Pilot – replacement entry page verified with Firefox User-Agent | <https://shop.action.com/nl-nl> | 1411 |
| LEGO Ireland | IE | Reserve – blocked | <https://www.lego.com/en-ie> | 2184 |
| Zalando Germany | DE | Pilot – robots.txt unavailable | <https://en.zalando.de/> | 3056 |
| Zara Spain | ES | Proposed | <https://www.zara.com/es/> | 3302 |
| Fnac | FR | Pilot – robots.txt unavailable | <https://www.fnac.com/> | 4270 |
| Kaufland Germany | DE | Proposed | <https://www.kaufland.de/> | 4713 |
| El Corte Inglés | ES | Proposed | <https://www.elcorteingles.es/> | 5177 |
| Tradeinn Spain | ES | Proposed | <https://www.tradeinn.com/es> | 5540 |
| Mango Spain | ES | Proposed | <https://shop.mango.com/es/es> | 5748 |
| Alza Czechia | CZ | Proposed | <https://www.alza.cz/> | 5760 |
| Empik | PL | Proposed | <https://www.empik.com/> | 5865 |
| MediaMarkt Germany | DE | Proposed | <https://www.mediamarkt.de/> | 6020 |
| Carrefour France | FR | Proposed | <https://www.carrefour.fr/> | 6108 |
| Boozt Sweden | SE | Proposed | <https://www.boozt.com/se/sv> | 6520 |
| Lidl Germany | DE | Proposed | <https://www.lidl.de/> | 6522 |
| Smyths Toys Ireland | IE | Proposed | <https://www.smythstoys.com/ie/en-ie> | 6682 |
| Yoox Italy | IT | Proposed | <https://www.yoox.com/it> | 12432 |
| Albert Heijn | NL | Proposed | <https://www.ah.nl/producten> | 13787 |
| Coolblue Netherlands | NL | Reserve – robots.txt unavailable | <https://www.coolblue.nl/en> | 13928 |
| PcComponentes | ES | Proposed | <https://www.pccomponentes.com/> | 14859 |
| laFeltrinelli | IT | Proposed | <https://www.lafeltrinelli.it/> | 15151 |
| HEMA Netherlands | NL | Proposed | <https://www.hema.nl/> | 15711 |
| Worten Portugal | PT | Proposed | <https://www.worten.pt/> | 17914 |
| Unieuro | IT | Proposed | <https://www.unieuro.it/online/> | 19810 |
| Apotea | SE | Proposed | <https://www.apotea.se/> | 20353 |
| Douglas Germany | DE | Proposed | <https://www.douglas.de/de> | 23808 |
| Altex | RO | Proposed | <https://altex.ro/> | 26990 |
| Sephora France | FR | Proposed | <https://www.sephora.fr/> | 29816 |
| Pigu.lt | LT | Proposed | <https://pigu.lt/lt/> | 32435 |
| Continente | PT | Proposed | <https://www.continente.pt/> | 33808 |
| Zooplus Germany | DE | Proposed | <https://www.zooplus.de/> | 37407 |
| Verkkokauppa.com | FI | Proposed | <https://www.verkkokauppa.com/fi/etusivu> | 38406 |
| Public Greece | GR | Proposed | <https://www.public.gr/> | 43658 |
| Proshop Denmark | DK | Proposed | <https://www.proshop.dk/> | 50868 |
| Notino Czechia | CZ | Proposed | <https://www.notino.cz/> | 50908 |
| Brico Belgium | BE | Proposed | <https://www.brico.be/nl> | 52117 |
| Kaup24 | EE | Proposed | <https://kaup24.ee/et/> | 56632 |
| Decathlon Ireland | IE | Pilot – blocked | <https://www.decathlon.ie/> | 63548 |
| Thomann Ireland | IE | Reserve – 3/5 pages captured, 2 blocked | <https://www.thomann.ie/> | 162700 |
