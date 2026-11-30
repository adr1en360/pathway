# Gate 0.3 data check — raw artefacts

Ran 2026-11-30 by Nora (Muse) on the Relate goal machine. These are the files
behind schema s5.1 / s5.2. Drop this whole `data-check/` folder into
`pathway/data/data-check/`.

## HoosierHelp / Indiana 211

Source repo: https://github.com/yiyang-ian-li/hoosierhelp
(data/indiana211, snapshot retrieved 2026-05-05, see hoosierhelp_README.json)

- `hoosierhelp_indiana211_resources_deduped_full.csv` — 9,987 rows, statewide.
- `indianapolis211_resources.csv` — 1,463 rows, city = Indianapolis.
- Fields (25): agency_id, site_id, site_name, service_name, site_eligibility,
  agency_desc, address_1, address_2, city, zipcode, state_province,
  site_number, site_schedule, site_details, fee_structure, documents_required,
  service_website, service_email, agency_name, latitude, longitude,
  taxonomy_categories, subcategories, counties_served, county_count,
  source_row_count.
- FINDING: no per-record date field of any kind (no verified, assured,
  updated or retrieved date per row). Only the snapshot retrieved_date
  2026-05-05 for the whole extract. Directory layer makes NO freshness claim.

## Feed America HSDS 3.0

Source: https://feedam.org/hsds/v3 (CC BY 4.0). Feed total at pull time:
275,305 services / locations / addresses. No city filter exists, so all
pages were pulled (per_page=1000) and filtered to city=Indianapolis,
state_province=IN.

- `feedamerica_indianapolis_addresses.csv` — 720 rows.
  Fields: id, location_id, attention, address_1, address_2, city, region,
  state_province, postal_code, country, address_type.
- `feedamerica_indianapolis_locations.csv` — 720 rows.
  Fields: id, location_type, url, organization_id, name, alternate_name,
  description, transportation, latitude, longitude, external_identifier,
  external_identifier_type.
- `feedamerica_indianapolis_services.csv` — 720 rows, joined to the
  Indianapolis locations on the numeric id (svc-N <-> loc-N, 1:1 in this feed).
  Fields: id, organization_id, program_id, name, alternate_name, description,
  url, email, status, interpretation_services, application_process,
  fees_description, wait_time, fees, accreditations, eligibility_description,
  minimum_age, maximum_age, assured_date, assurer_email, licenses, alert,
  last_modified.
- FINDINGS: assured_date is null on all 720 Indianapolis services.
  last_modified is present on all 720, range 2026-01-18 to 2026-10-19.
  There is no required_documents field anywhere in the services schema.
