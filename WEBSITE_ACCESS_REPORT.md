# Website access report

On 19 November 2026, the evaluator reached public page content on **57 of the 100 websites** in the [site inventory](WEBSITES.md). Government sites were accessible at twice the rate of retail sites in this run.

| Sector | Checked | Accessed | Unavailable in this run | Access rate |
| --- | ---: | ---: | ---: | ---: |
| E-government | 50 | 38 | 12 | 76% |
| E-commerce | 50 | 19 | 31 | 38% |
| **Total** | **100** | **57** | **43** | **57%** |

The unavailable results comprise 38 HTTP 403 responses, two HTTP 500 security block pages, two CAPTCHA pages served with HTTP 200, and one browser network error.

## How access was checked

Selenium ran headless Chrome 157.0.8103.80 with a fresh browser profile per site and the evaluator’s regular User-Agent. The check opened one listed URL per site, followed browser redirects, and used a 20-second navigation timeout and a three-second render wait. Eleven ambiguous results received one follow-up with a 30-second timeout and an eight-second wait. A page counted as accessed when the browser visibly rendered public site content. Observations refer to the listed entry pages from this connection during the check.

[Initial browser records](output/website-access/results.jsonl) · [Follow-up records](output/website-access/follow-up.jsonl)

## Unavailable in this run

### E-government (12)

| Website | Market | HTTP | Observation |
| --- | --- | ---: | --- |
| [Belgium.be](<https://www.belgium.be/en>) | BE | 200 | Human-verification CAPTCHA |
| [Gov.gr](<https://www.gov.gr/en>) | GR | 403 | Access denied |
| [Gov.ie](<https://www.gov.ie/en/>) | IE | 403 | Request blocked |
| [Lithuanian eGovernment Gateway](<https://spp.epaslaugos.lt/en>) | LT | 403 | Security-verification challenge |
| [Servizz.gov](<https://www.servizz.gov.mt/en/Home>) | MT | 403 | Security block page |
| [Gov.pt](<https://www.gov.pt/>) | PT | 500 | Security block page |
| [City of Brussels](<https://www.brussels.be/>) | BE | 403 | Forbidden response |
| [Prague](<https://praha.eu/home>) | CZ | 200 | Human-verification CAPTCHA |
| [Tallinn](<https://www.tallinn.ee/en/>) | EE | 403 | Security-verification challenge |
| [Rome](<https://www.comune.roma.it/web/it/home.page>) | IT | 500 | Security block page |
| [Vilnius](<https://paslaugos.vilnius.lt/>) | LT | 403 | Security block page |
| [Madrid](<https://sede.madrid.es/portal/site/tramites>) | ES | 403 | Access denied |

### E-commerce (31)

| Website | Market | HTTP | Observation |
| --- | --- | ---: | --- |
| [eBay Germany](<https://www.ebay.de/>) | DE | 403 | eBay error page |
| [Allegro Poland](<https://allegro.pl/>) | PL | 403 | First visit timed out. Follow-up returned 403. |
| [H&M Ireland](<https://www2.hm.com/en_ie/index.html>) | IE | 403 | Access denied |
| [bol](<https://www.bol.com/nl/nl/>) | NL | 403 | Site reported an IP block |
| [Skroutz](<https://www.skroutz.gr/>) | GR | 403 | Security block page |
| [Cdiscount](<https://www.cdiscount.com/>) | FR | 403 | Access blocked |
| [Media Expert](<https://www.mediaexpert.pl/>) | PL | 403 | Human-verification challenge |
| [Leroy Merlin France](<https://www.leroymerlin.fr/>) | FR | 403 | Forbidden response with a blank body |
| [LEGO Ireland](<https://www.lego.com/en-ie>) | IE | 403 | Security-verification challenge |
| [Zalando Germany](<https://en.zalando.de/>) | DE | 403 | First visit timed out. Follow-up returned a site error page. |
| [Zara Spain](<https://www.zara.com/es/>) | ES | 403 | Access denied |
| [Fnac](<https://www.fnac.com/>) | FR | 403 | Maintenance page |
| [Kaufland Germany](<https://www.kaufland.de/>) | DE | 403 | Security block page |
| [El Corte Inglés](<https://www.elcorteingles.es/>) | ES | 403 | Access denied |
| [Alza Czechia](<https://www.alza.cz/>) | CZ | 403 | Human-verification challenge |
| [MediaMarkt Germany](<https://www.mediamarkt.de/>) | DE | 403 | Human-verification CAPTCHA |
| [Carrefour France](<https://www.carrefour.fr/>) | FR | 403 | Human-verification CAPTCHA |
| [Smyths Toys Ireland](<https://www.smythstoys.com/ie/en-ie>) | IE | 403 | Forbidden response with a blank body |
| [Yoox Italy](<https://www.yoox.com/it>) | IT | 403 | Access denied |
| [Albert Heijn](<https://www.ah.nl/producten>) | NL | 403 | Access denied |
| [Coolblue Netherlands](<https://www.coolblue.nl/en>) | NL | 403 | Forbidden response with minimal visible content |
| [PcComponentes](<https://www.pccomponentes.com/>) | ES | 403 | Security-verification challenge |
| [Worten Portugal](<https://www.worten.pt/>) | PT | 403 | Security-verification challenge |
| [Apotea](<https://www.apotea.se/>) | SE | 403 | Security-verification challenge |
| [Douglas Germany](<https://www.douglas.de/de>) | DE | 403 | Access denied |
| [Altex](<https://altex.ro/>) | RO | — | Chrome network error (`ERR_HTTP2_PROTOCOL_ERROR`) |
| [Sephora France](<https://www.sephora.fr/>) | FR | 403 | Access denied |
| [Public Greece](<https://www.public.gr/>) | GR | 403 | Access denied |
| [Proshop Denmark](<https://www.proshop.dk/>) | DK | 403 | Security block page |
| [Notino Czechia](<https://www.notino.cz/>) | CZ | 403 | Security-verification challenge |
| [Decathlon Ireland](<https://www.decathlon.ie/>) | IE | 403 | Security-verification challenge |

## Accessed

### E-government (38)

| Website | Market | HTTP | Observation |
| --- | --- | ---: | --- |
| [oesterreich.gv.at](<https://www.oesterreich.gv.at/de>) | AT | 200 | — |
| [Bulgarian eGovernment Portal](<https://egov.bg/wps/portal/egov/nachalo>) | BG | 200 | — |
| [gov.hr (e-Citizens)](<https://gov.hr/>) | HR | 200 | — |
| [Gov.cy](<https://www.gov.cy/en/>) | CY | 200 | — |
| [Czech Public Administration Portal](<https://portal.gov.cz/en>) | CZ | 200 | — |
| [Life in Denmark](<https://lifeindenmark.borger.dk/>) | DK | 200 | — |
| [Estonian State Portal](<https://www.eesti.ee/eraisik/en/avaleht>) | EE | 200 | Rendered at the [redirect destination](<https://www.eesti.ee/en/avaleht-eraisik>). |
| [Suomi.fi](<https://www.suomi.fi/frontpage>) | FI | 200 | — |
| [Service Public](<https://www.service-public.gouv.fr/>) | FR | 200 | — |
| [Federal Administration Portal (Bundesportal)](<https://verwaltung.bund.de/portal/EN>) | DE | 200 | Portal content visible on review. Automated main-text extraction returned zero words. |
| [Magyarország.hu](<https://magyarorszag.hu/>) | HU | 200 | — |
| [National Register of Residents (ANPR)](<https://www.anagrafenazionale.interno.it/>) | IT | 200 | — |
| [Latvija.gov.lv](<https://latvija.gov.lv/Home/>) | LV | 200 | — |
| [Guichet.lu](<https://guichet.public.lu/en/citoyens.html>) | LU | 200 | — |
| [NetherlandsWorldwide](<https://www.netherlandsworldwide.nl/>) | NL | 200 | — |
| [Gov.pl](<https://www.gov.pl/web/gov>) | PL | 200 | — |
| [ROePAS](<https://roepas.ro/ro/>) | RO | 200 | — |
| [Slovensko.sk](<https://www.slovensko.sk/en/title>) | SK | 200 | — |
| [eUprava](<https://e-uprava.gov.si/en.html>) | SI | 200 | — |
| [General Access Point (Punto de Acceso General)](<https://administracion.gob.es/>) | ES | 200 | — |
| [Information Sverige](<https://www.informationsverige.se/en/om-sverige.html>) | SE | 200 | — |
| [Vienna](<https://www.wien.gv.at/en/>) | AT | 200 | — |
| [Sofia](<https://www.sofia.bg/bg/home>) | BG | 200 | — |
| [Zagreb](<https://www.zagreb.hr/>) | HR | 200 | — |
| [Copenhagen](<https://international.kk.dk/>) | DK | 200 | Public page visible with a consent banner. |
| [Helsinki](<https://www.hel.fi/en>) | FI | 200 | Redirected to a [Finnish city page](<https://kopio.hel.fi/fi.html>). |
| [Paris](<https://www.paris.fr/>) | FR | 200 | — |
| [Berlin](<https://service.berlin.de/>) | DE | 200 | — |
| [Athens](<https://eservices.cityofathens.gr/>) | GR | 200 | — |
| [Budapest](<https://budapest.hu/varoshaza/fopolgarmesteri-hivatal/ugyintezes>) | HU | 200 | — |
| [Dublin](<https://www.dublincity.ie/>) | IE | 200 | — |
| [Riga](<https://www.riga.lv/en>) | LV | 200 | — |
| [Amsterdam](<https://www.amsterdam.nl/en/>) | NL | 200 | — |
| [Warsaw](<https://warszawa19115.pl/>) | PL | 200 | — |
| [Lisbon](<https://servicos.lisboa.pt/entrada>) | PT | 200 | — |
| [Bratislava](<https://bratislava.sk/en>) | SK | 200 | — |
| [Ljubljana](<https://www.ljubljana.si/sl>) | SI | 200 | — |
| [Stockholm](<https://start.stockholm/en/>) | SE | 200 | — |

### E-commerce (19)

| Website | Market | HTTP | Observation |
| --- | --- | ---: | --- |
| [Amazon Germany](<https://www.amazon.de/>) | DE | 200 | — |
| [IKEA Ireland](<https://www.ikea.com/ie/en/>) | IE | 200 | — |
| [OTTO](<https://www.otto.de/>) | DE | 200 | Public page visible with a consent banner. |
| [Vinted France](<https://www.vinted.fr/>) | FR | 200 | — |
| [Tradeinn Spain](<https://www.tradeinn.com/es>) | ES | 200 | — |
| [Mango Spain](<https://shop.mango.com/es/es>) | ES | 200 | Public page visible with a consent banner. |
| [Empik](<https://www.empik.com/>) | PL | 200 | — |
| [Boozt Sweden](<https://www.boozt.com/se/sv>) | SE | 200 | — |
| [Lidl Germany](<https://www.lidl.de/>) | DE | 200 | First visit timed out. Follow-up rendered the storefront. |
| [laFeltrinelli](<https://www.lafeltrinelli.it/>) | IT | 200 | — |
| [HEMA Netherlands](<https://www.hema.nl/>) | NL | 200 | — |
| [Unieuro](<https://www.unieuro.it/online/>) | IT | 200 | Public page visible with a consent banner. |
| [Pigu.lt](<https://pigu.lt/lt/>) | LT | 200 | — |
| [Continente](<https://www.continente.pt/>) | PT | 200 | — |
| [Zooplus Germany](<https://www.zooplus.de/>) | DE | 200 | — |
| [Verkkokauppa.com](<https://www.verkkokauppa.com/fi/etusivu>) | FI | 200 | — |
| [Brico Belgium](<https://www.brico.be/nl>) | BE | 200 | — |
| [Kaup24](<https://kaup24.ee/et/>) | EE | 200 | — |
| [Thomann Ireland](<https://www.thomann.ie/>) | IE | 200 | — |
