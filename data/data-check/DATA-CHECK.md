# Data check — provenance and limits

Run **2026-11-30**. This note backs `docs/schema.md` section 5, which is where the product's data
limits are written into the design. It records what was checked, what was found, and what may and may
not be redistributed.

---

## Feed America — food assistance listings

- **Source:** `https://feedam.org/hsds/v3`, HSDS 3.0 Open Referral feed. Feed total at pull time:
  **275,305** services, locations and addresses. There is no city filter on the API, so every page was
  pulled and then filtered to `city=Indianapolis, state_province=IN`.
- **Licence:** Creative Commons Attribution 4.0 (CC BY 4.0). The three CSV files in this folder are
  redistributed under that licence.
- **Attribution:** Data from [Feed America](https://feedam.org), EIN 92-1761881, used under CC BY 4.0.

| File | Rows | Fields |
|---|---|---|
| `feedamerica_indianapolis_services.csv` | 720 | id, organization_id, program_id, name, alternate_name, description, url, email, status, interpretation_services, application_process, fees_description, wait_time, fees, accreditations, eligibility_description, minimum_age, maximum_age, assured_date, assurer_email, licenses, alert, last_modified |
| `feedamerica_indianapolis_locations.csv` | 720 | id, location_type, url, organization_id, name, alternate_name, description, transportation, latitude, longitude, external_identifier, external_identifier_type |
| `feedamerica_indianapolis_addresses.csv` | 720 | id, location_id, attention, address_1, address_2, city, region, state_province, postal_code, country, address_type |

**Findings that constrain the product**

- `assured_date` is **null on all 720** Indianapolis services.
- `last_modified` is present on all 720, ranging **2026-01-18 to 2026-10-19**.
- There is **no `required_documents` field** anywhere in the services schema.

So the Open Referral "90 days stale" rule, which keys off `assured_date`, cannot be applied. We may show
`last_modified` as "record last changed" but never as "verified", and the food layer must tell a family to
call rather than guess what to bring.

---

## Indiana 211 — directory layer

- **Source data:** Indiana 211's public resource search, snapshot retrieved **2026-05-05**.
- **Reached through:** a third-party extract, `github.com/yiyang-ian-li/hoosierhelp`. That repository
  carries **no licence**, and the underlying data is Indiana 211's.
- **Licence position: the raw rows are not redistributed here.** We have no established right to
  republish them, so this repository ships none of the 211 records, and the two CSV files that were
  briefly committed have been removed. The extract is held privately and is not part of the submission.
  Nothing in the app or the seed script reads it.

**Findings recorded from the check** (the numbers below are the findings; the rows behind them are not
shipped, so they cannot be re-derived from this repository — they are reported as measured, not as
independently reproducible):

- **9,987** rows statewide; **1,463** rows for Indianapolis.
- Fields (25): agency_id, site_id, site_name, service_name, site_eligibility, agency_desc, address_1,
  address_2, city, zipcode, state_province, site_number, site_schedule, site_details, fee_structure,
  documents_required, service_website, service_email, agency_name, latitude, longitude,
  taxonomy_categories, subcategories, counties_served, county_count, source_row_count.
- **No per-record date field of any kind.** No verified, assured, updated or retrieved date exists per
  row; only the snapshot date 2026-05-05 applies to the extract as a whole. The directory layer
  therefore makes **no freshness claim at all**.
- Two fields that are present and useful, and are noted in `docs/schema.md` s5.4: `documents_required`
  (populated on 1,238 of the 1,463 Indianapolis rows, though the commonest value is the unhelpful
  "Nothing needed") and `counties_served` (e.g. `MARION`), which is what a future `SERVES_AREA` edge
  would be built from if we ever ingest these rows lawfully.

---

## What this means for the product

The directory layer is 12 hand-mapped organisations, each cited to a public page and read date, not bulk
rows. No freshness claim is made anywhere in it. The food layer carries the Feed America attribution
above and makes no freshness claim either.
