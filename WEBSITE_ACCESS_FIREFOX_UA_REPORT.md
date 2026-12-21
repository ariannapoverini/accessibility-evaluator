# Website access with a Firefox User Agent

The Firefox User-Agent run on 19 November 2026 reached public page content on **84 of 100 sites**. The repeat reached 27 additional sites and all 57 sites reached with the [Chrome User-Agent](WEBSITE_ACCESS_REPORT.md).

| Sector | Sites | Chrome User-Agent accessed | Firefox User-Agent accessed | Change |
| --- | ---: | ---: | ---: | ---: |
| E-government | 50 | 38 | 43 | +5 |
| E-commerce | 50 | 19 | 41 | +22 |
| **Total** | **100** | **57** | **84** | **+27** |

The 16 unavailable results comprised twelve HTTP 403 responses, two verification or rejection pages served with HTTP 200, an HTTP 404 after a redirect, and one browser network error. bol again reported an IP block.

## Capture settings

Selenium used headless Chrome 157.0.8103.80 for both runs. The repeat used the same 100 listed entry URLs, fresh profiles, viewport, connection, locale, and crawler identifier. The browser sent this User-Agent, verified against a local HTTP server.

```text
Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:158.0) Gecko/20100101 Firefox/158.0 AccessibilityEvaluator/0.1
```

The header follows Mozilla’s desktop Firefox format. [Firefox User-Agent reference](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/User-Agent/Firefox#macos)

The first pass used a 20-second navigation timeout and a three-second render wait. Nine ambiguous results received a follow-up with a 30-second timeout and an eight-second wait. A site counted as accessed when its public page content rendered. The runs occurred at different times, so the comparison measures observed reachability under each configuration.

[Browser records](output/website-access/firefox-ua.jsonl) · [Follow-up records](output/website-access/firefox-ua-follow-up.jsonl)

## Changes in reachability

| Website | Market | Chrome User-Agent | Firefox User-Agent | HTTP | Firefox User-Agent observation |
| --- | --- | --- | --- | ---: | --- |
| [Gov.gr](<https://www.gov.gr/en>) | GR | Unavailable | Accessed | 200 | Public page rendered |
| [Gov.ie](<https://www.gov.ie/en/>) | IE | Unavailable | Accessed | 200 | Public page rendered |
| [Servizz.gov](<https://www.servizz.gov.mt/en/Home>) | MT | Unavailable | Accessed | 200 | Public page rendered |
| [Gov.pt](<https://www.gov.pt/>) | PT | Unavailable | Accessed | 200 | Public page rendered |
| [City of Brussels](<https://www.brussels.be/>) | BE | Unavailable | Accessed | 200 | Public page rendered |
| [eBay Germany](<https://www.ebay.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [H&M Ireland](<https://www2.hm.com/en_ie/index.html>) | IE | Unavailable | Accessed | 200 | Public page rendered |
| [Skroutz](<https://www.skroutz.gr/>) | GR | Unavailable | Accessed | 200 | Public page rendered |
| [Cdiscount](<https://www.cdiscount.com/>) | FR | Unavailable | Accessed | 200 | Public page rendered |
| [Media Expert](<https://www.mediaexpert.pl/>) | PL | Unavailable | Accessed | 200 | Public page rendered |
| [LEGO Ireland](<https://www.lego.com/en-ie>) | IE | Unavailable | Accessed | 200 | Public page rendered |
| [Zalando Germany](<https://en.zalando.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [Zara Spain](<https://www.zara.com/es/>) | ES | Unavailable | Accessed | 200 | Public page rendered |
| [Kaufland Germany](<https://www.kaufland.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [El Corte Inglés](<https://www.elcorteingles.es/>) | ES | Unavailable | Accessed | 200 | Public page rendered |
| [MediaMarkt Germany](<https://www.mediamarkt.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [Carrefour France](<https://www.carrefour.fr/>) | FR | Unavailable | Accessed | 200 | Public page rendered |
| [Yoox Italy](<https://www.yoox.com/it>) | IT | Unavailable | Accessed | 200 | Storefront visible with a consent banner. |
| [Coolblue Netherlands](<https://www.coolblue.nl/en>) | NL | Unavailable | Accessed | 200 | Public page rendered |
| [PcComponentes](<https://www.pccomponentes.com/>) | ES | Unavailable | Accessed | 200 | Public page rendered |
| [Worten Portugal](<https://www.worten.pt/>) | PT | Unavailable | Accessed | 200 | Storefront visible with a consent banner. |
| [Altex](<https://altex.ro/>) | RO | Unavailable | Accessed | 200 | Public page rendered |
| [Sephora France](<https://www.sephora.fr/>) | FR | Unavailable | Accessed | 200 | Public page rendered |
| [Public Greece](<https://www.public.gr/>) | GR | Unavailable | Accessed | 200 | Public page rendered |
| [Proshop Denmark](<https://www.proshop.dk/>) | DK | Unavailable | Accessed | 200 | Public page rendered |
| [Notino Czechia](<https://www.notino.cz/>) | CZ | Unavailable | Accessed | 200 | Public page rendered |
| [Decathlon Ireland](<https://www.decathlon.ie/>) | IE | Unavailable | Accessed | 200 | Public page rendered |

## E-government results

| Website | Market | Chrome User-Agent | Firefox User-Agent | HTTP | Firefox User-Agent observation |
| --- | --- | --- | --- | ---: | --- |
| [oesterreich.gv.at](<https://www.oesterreich.gv.at/de>) | AT | Accessed | Accessed | 200 | Public page rendered |
| [Belgium.be](<https://www.belgium.be/en>) | BE | Unavailable | Unavailable | 200 | Human-verification CAPTCHA |
| [Bulgarian eGovernment Portal](<https://egov.bg/wps/portal/egov/nachalo>) | BG | Accessed | Accessed | 200 | Public page rendered |
| [gov.hr (e-Citizens)](<https://gov.hr/>) | HR | Accessed | Accessed | 200 | Public page rendered |
| [Gov.cy](<https://www.gov.cy/en/>) | CY | Accessed | Accessed | 200 | Public page rendered |
| [Czech Public Administration Portal](<https://portal.gov.cz/en>) | CZ | Accessed | Accessed | 200 | Public page rendered |
| [Life in Denmark](<https://lifeindenmark.borger.dk/>) | DK | Accessed | Accessed | 200 | Public page rendered |
| [Estonian State Portal](<https://www.eesti.ee/eraisik/en/avaleht>) | EE | Accessed | Accessed | 200 | Rendered at the [redirect destination](<https://www.eesti.ee/en/avaleht-eraisik>). |
| [Suomi.fi](<https://www.suomi.fi/frontpage>) | FI | Accessed | Accessed | 200 | Public page rendered |
| [Service Public](<https://www.service-public.gouv.fr/>) | FR | Accessed | Accessed | 200 | Public page rendered |
| [Federal Administration Portal (Bundesportal)](<https://verwaltung.bund.de/portal/EN>) | DE | Accessed | Accessed | 200 | Portal content visible on review. Automated main-text extraction returned zero words. |
| [Gov.gr](<https://www.gov.gr/en>) | GR | Unavailable | Accessed | 200 | Public page rendered |
| [Magyarország.hu](<https://magyarorszag.hu/>) | HU | Accessed | Accessed | 200 | Public page rendered |
| [Gov.ie](<https://www.gov.ie/en/>) | IE | Unavailable | Accessed | 200 | Public page rendered |
| [National Register of Residents (ANPR)](<https://www.anagrafenazionale.interno.it/>) | IT | Accessed | Accessed | 200 | Public page rendered |
| [Latvija.gov.lv](<https://latvija.gov.lv/Home/>) | LV | Accessed | Accessed | 200 | Public page rendered |
| [Lithuanian eGovernment Gateway](<https://spp.epaslaugos.lt/en>) | LT | Unavailable | Unavailable | 403 | Security-verification challenge |
| [Guichet.lu](<https://guichet.public.lu/en/citoyens.html>) | LU | Accessed | Accessed | 200 | Public page rendered |
| [Servizz.gov](<https://www.servizz.gov.mt/en/Home>) | MT | Unavailable | Accessed | 200 | Public page rendered |
| [NetherlandsWorldwide](<https://www.netherlandsworldwide.nl/>) | NL | Accessed | Accessed | 200 | Public page rendered |
| [Gov.pl](<https://www.gov.pl/web/gov>) | PL | Accessed | Accessed | 200 | Public page rendered |
| [Gov.pt](<https://www.gov.pt/>) | PT | Unavailable | Accessed | 200 | Public page rendered |
| [ROePAS](<https://roepas.ro/ro/>) | RO | Accessed | Accessed | 200 | Public page rendered |
| [Slovensko.sk](<https://www.slovensko.sk/en/title>) | SK | Accessed | Accessed | 200 | Public page rendered |
| [eUprava](<https://e-uprava.gov.si/en.html>) | SI | Accessed | Accessed | 200 | Public page rendered |
| [General Access Point (Punto de Acceso General)](<https://administracion.gob.es/>) | ES | Accessed | Accessed | 200 | Public page rendered |
| [Information Sverige](<https://www.informationsverige.se/en/om-sverige.html>) | SE | Accessed | Accessed | 200 | Public page rendered |
| [Vienna](<https://www.wien.gv.at/en/>) | AT | Accessed | Accessed | 200 | Public page rendered |
| [City of Brussels](<https://www.brussels.be/>) | BE | Unavailable | Accessed | 200 | Public page rendered |
| [Sofia](<https://www.sofia.bg/bg/home>) | BG | Accessed | Accessed | 200 | Public page rendered |
| [Zagreb](<https://www.zagreb.hr/>) | HR | Accessed | Accessed | 200 | Public page rendered |
| [Prague](<https://praha.eu/home>) | CZ | Unavailable | Unavailable | 200 | Request rejection page served with HTTP 200 |
| [Copenhagen](<https://international.kk.dk/>) | DK | Accessed | Accessed | 200 | Public page visible with a consent banner. |
| [Tallinn](<https://www.tallinn.ee/en/>) | EE | Unavailable | Unavailable | 403 | Security-verification challenge |
| [Helsinki](<https://www.hel.fi/en>) | FI | Accessed | Accessed | 200 | Redirected to a [Finnish city page](<https://kopio.hel.fi/fi.html>). |
| [Paris](<https://www.paris.fr/>) | FR | Accessed | Accessed | 200 | Public page rendered |
| [Berlin](<https://service.berlin.de/>) | DE | Accessed | Accessed | 200 | Public page rendered |
| [Athens](<https://eservices.cityofathens.gr/>) | GR | Accessed | Accessed | 200 | Public page rendered |
| [Budapest](<https://budapest.hu/varoshaza/fopolgarmesteri-hivatal/ugyintezes>) | HU | Accessed | Accessed | 200 | Public page rendered |
| [Dublin](<https://www.dublincity.ie/>) | IE | Accessed | Accessed | 200 | Public page rendered |
| [Rome](<https://www.comune.roma.it/web/it/home.page>) | IT | Unavailable | Unavailable | — | Chrome network error (`ERR_SOCKET_NOT_CONNECTED`) |
| [Riga](<https://www.riga.lv/en>) | LV | Accessed | Accessed | 200 | Public page rendered |
| [Vilnius](<https://paslaugos.vilnius.lt/>) | LT | Unavailable | Unavailable | 403 | Security-verification challenge |
| [Amsterdam](<https://www.amsterdam.nl/en/>) | NL | Accessed | Accessed | 200 | Public page rendered |
| [Warsaw](<https://warszawa19115.pl/>) | PL | Accessed | Accessed | 200 | Public page rendered |
| [Lisbon](<https://servicos.lisboa.pt/entrada>) | PT | Accessed | Accessed | 200 | Public page rendered |
| [Bratislava](<https://bratislava.sk/en>) | SK | Accessed | Accessed | 200 | Public page rendered |
| [Ljubljana](<https://www.ljubljana.si/sl>) | SI | Accessed | Accessed | 200 | Public page rendered |
| [Madrid](<https://sede.madrid.es/portal/site/tramites>) | ES | Unavailable | Unavailable | 404 | HTTP 404 error |
| [Stockholm](<https://start.stockholm/en/>) | SE | Accessed | Accessed | 200 | Public page rendered |

## E-commerce results

| Website | Market | Chrome User-Agent | Firefox User-Agent | HTTP | Firefox User-Agent observation |
| --- | --- | --- | --- | ---: | --- |
| [Amazon Germany](<https://www.amazon.de/>) | DE | Accessed | Accessed | 200 | Public page rendered |
| [IKEA Ireland](<https://www.ikea.com/ie/en/>) | IE | Accessed | Accessed | 200 | Public page rendered |
| [eBay Germany](<https://www.ebay.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [Allegro Poland](<https://allegro.pl/>) | PL | Unavailable | Unavailable | 403 | Forbidden response |
| [OTTO](<https://www.otto.de/>) | DE | Accessed | Accessed | 200 | Storefront visible with a consent banner. |
| [H&M Ireland](<https://www2.hm.com/en_ie/index.html>) | IE | Unavailable | Accessed | 200 | Public page rendered |
| [bol](<https://www.bol.com/nl/nl/>) | NL | Unavailable | Unavailable | 403 | Site reported an IP block |
| [Skroutz](<https://www.skroutz.gr/>) | GR | Unavailable | Accessed | 200 | Public page rendered |
| [Vinted France](<https://www.vinted.fr/>) | FR | Accessed | Accessed | 200 | Public page rendered |
| [Cdiscount](<https://www.cdiscount.com/>) | FR | Unavailable | Accessed | 200 | Public page rendered |
| [Media Expert](<https://www.mediaexpert.pl/>) | PL | Unavailable | Accessed | 200 | Public page rendered |
| [Leroy Merlin France](<https://www.leroymerlin.fr/>) | FR | Unavailable | Unavailable | 403 | Forbidden response |
| [LEGO Ireland](<https://www.lego.com/en-ie>) | IE | Unavailable | Accessed | 200 | Public page rendered |
| [Zalando Germany](<https://en.zalando.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [Zara Spain](<https://www.zara.com/es/>) | ES | Unavailable | Accessed | 200 | Public page rendered |
| [Fnac](<https://www.fnac.com/>) | FR | Unavailable | Unavailable | 403 | Forbidden response |
| [Kaufland Germany](<https://www.kaufland.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [El Corte Inglés](<https://www.elcorteingles.es/>) | ES | Unavailable | Accessed | 200 | Public page rendered |
| [Tradeinn Spain](<https://www.tradeinn.com/es>) | ES | Accessed | Accessed | 200 | Public page rendered |
| [Mango Spain](<https://shop.mango.com/es/es>) | ES | Accessed | Accessed | 200 | Storefront visible with a consent banner. |
| [Alza Czechia](<https://www.alza.cz/>) | CZ | Unavailable | Unavailable | 403 | Security-verification challenge |
| [Empik](<https://www.empik.com/>) | PL | Accessed | Accessed | 200 | Public page rendered |
| [MediaMarkt Germany](<https://www.mediamarkt.de/>) | DE | Unavailable | Accessed | 200 | Public page rendered |
| [Carrefour France](<https://www.carrefour.fr/>) | FR | Unavailable | Accessed | 200 | Public page rendered |
| [Boozt Sweden](<https://www.boozt.com/se/sv>) | SE | Accessed | Accessed | 200 | Public page rendered |
| [Lidl Germany](<https://www.lidl.de/>) | DE | Accessed | Accessed | 200 | First visit timed out. Public page rendered |
| [Smyths Toys Ireland](<https://www.smythstoys.com/ie/en-ie>) | IE | Unavailable | Unavailable | 403 | Forbidden response |
| [Yoox Italy](<https://www.yoox.com/it>) | IT | Unavailable | Accessed | 200 | Storefront visible with a consent banner. |
| [Albert Heijn](<https://www.ah.nl/producten>) | NL | Unavailable | Unavailable | 403 | Forbidden response |
| [Coolblue Netherlands](<https://www.coolblue.nl/en>) | NL | Unavailable | Accessed | 200 | Public page rendered |
| [PcComponentes](<https://www.pccomponentes.com/>) | ES | Unavailable | Accessed | 200 | Public page rendered |
| [laFeltrinelli](<https://www.lafeltrinelli.it/>) | IT | Accessed | Accessed | 200 | Public page rendered |
| [HEMA Netherlands](<https://www.hema.nl/>) | NL | Accessed | Accessed | 200 | Public page rendered |
| [Worten Portugal](<https://www.worten.pt/>) | PT | Unavailable | Accessed | 200 | Storefront visible with a consent banner. |
| [Unieuro](<https://www.unieuro.it/online/>) | IT | Accessed | Accessed | 200 | Storefront visible with a consent banner. |
| [Apotea](<https://www.apotea.se/>) | SE | Unavailable | Unavailable | 403 | Security-verification challenge |
| [Douglas Germany](<https://www.douglas.de/de>) | DE | Unavailable | Unavailable | 403 | Forbidden response |
| [Altex](<https://altex.ro/>) | RO | Unavailable | Accessed | 200 | Public page rendered |
| [Sephora France](<https://www.sephora.fr/>) | FR | Unavailable | Accessed | 200 | Public page rendered |
| [Pigu.lt](<https://pigu.lt/lt/>) | LT | Accessed | Accessed | 200 | Public page rendered |
| [Continente](<https://www.continente.pt/>) | PT | Accessed | Accessed | 200 | Public page rendered |
| [Zooplus Germany](<https://www.zooplus.de/>) | DE | Accessed | Accessed | 200 | Public page rendered |
| [Verkkokauppa.com](<https://www.verkkokauppa.com/fi/etusivu>) | FI | Accessed | Accessed | 200 | Public page rendered |
| [Public Greece](<https://www.public.gr/>) | GR | Unavailable | Accessed | 200 | Public page rendered |
| [Proshop Denmark](<https://www.proshop.dk/>) | DK | Unavailable | Accessed | 200 | Public page rendered |
| [Notino Czechia](<https://www.notino.cz/>) | CZ | Unavailable | Accessed | 200 | Public page rendered |
| [Brico Belgium](<https://www.brico.be/nl>) | BE | Accessed | Accessed | 200 | Public page rendered |
| [Kaup24](<https://kaup24.ee/et/>) | EE | Accessed | Accessed | 200 | Public page rendered |
| [Decathlon Ireland](<https://www.decathlon.ie/>) | IE | Unavailable | Accessed | 200 | Public page rendered |
| [Thomann Ireland](<https://www.thomann.ie/>) | IE | Accessed | Accessed | 200 | Public page rendered |
