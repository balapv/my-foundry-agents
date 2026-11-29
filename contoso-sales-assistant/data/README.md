# Synthetic sales data

All records are synthetic. The companies use Microsoft fictitious sample names plus the
invented account **Northstar Manufacturing**. All people, emails (`*.example.com`) and
phone numbers (`555-01xx`) are invented.

## Files

| File | Contents |
|---|---|
| `seed_hero.py` | Hand-authored Northstar Manufacturing records: account profile, contacts, `OPP-24017` and the historical `OPP-24003`, configurations, stakeholder maps, activities |
| `seed_scenarios.py` | Hand-authored records for eight additional evaluation scenarios (`OPP-24023`, `24031`, `24038`, `24042`, `24046`, `24051`, `24054`, `24058`) |
| `generate_data.py` | Deterministic generator (seed `24017`, reference date `2026-11-16`) that writes the JSON files below |
| `sellers.json` | Contoso sellers (`SELLER-1001`…`1008`) |
| `products.json` | Product and service catalog (`PRD-*`, `SVC-*`) |
| `accounts.json` | 30 accounts (`ACC-10001`…`10030`) |
| `contacts.json` | Customer contacts (`CON-3xxxx`) |
| `opportunities.json` | 60 opportunities (`OPP-24001`…`24060`) with stage history |
| `configurations.json` | Product configurations (`CFG-<opportunity number>`) with line items |
| `stakeholders.json` | Seller-maintained stakeholder map for every opportunity |
| `activities.json` | Sales activities (`ACT-5xxxx`), commitments and open questions |

## Regenerate

```powershell
python data\generate_data.py          # write data\*.json
python data\generate_data.py --check  # verify the files match a fresh generation
```

Generation is byte-identical across runs. Edit the seed modules or the generator, then
regenerate. Do not hand-edit the JSON files.

## Boundary

The records are sales-system facts only: profile data, CRM fields, documented stakeholder
roles, and factual meeting and activity summaries. They contain no risk scores, priority
rankings, blocker flags, recommended actions or other interpretation. Tests enforce this
(`tests/test_data.py`, `tests/test_hero.py`).
