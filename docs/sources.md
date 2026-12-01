# Sources

Retrieved 2026-10-13. Files: `data/clean/federal_YYYY.json`, `ontario_YYYY.json`, `quebec_YYYY.json` for 2022-2026.

## Official
| Data | Years | URL |
|---|---|---|
| Federal + Ontario brackets | 2022-2024 | https://www.canada.ca/en/revenue-agency/services/tax/individuals/tax-rates-brackets/all-years.html |
| Federal + Ontario brackets | 2025 | https://www.canada.ca/en/revenue-agency/services/tax/individuals/tax-rates-brackets/last-year.html |
| Federal + Ontario brackets | 2026 | https://www.canada.ca/en/revenue-agency/services/tax/individuals/tax-rates-brackets/current-year.html |
| Federal BPA, credit amounts, indexation | 2023-2026 | https://www.canada.ca/en/revenue-agency/services/tax/individuals/frequently-asked-questions-individuals/adjustment-personal-income-tax-benefit-amounts.html |
| Capital gains inclusion rate and capital loss treatment | 2022-2025 | https://www.canada.ca/en/revenue-agency/services/forms-publications/publications/t4037/capital-gains.html |
| FHSA contribution deduction rules | current guidance | https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/first-home-savings-account/tax-deductions-fhsa-contributions.html |
| Applying net capital losses of other years | current guidance | https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/about-your-tax-return/tax-return/completing-a-tax-return/personal-income/line-12700-capital-gains/capital-losses-deductions.html |
| RRSP investment income and withdrawal tax treatment | current guidance | https://www.canada.ca/en/revenue-agency/services/tax/registered-plans-administrators/registered-retirement-savings-plans-registered-retirement-income-funds-rrsps-rrifs/about-registered-retirement-savings-plans-registered-retirement-income-funds-rrsps-rrifs.html |
| FHSA qualifying and taxable withdrawals | current guidance | https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/first-home-savings-account/withdrawals-transfers-out-your-fhsas.html |
| TFSA contributions, earnings and withdrawals | current guidance | https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/tax-free-savings-account/what.html |
| 2026 capital gains inclusion rate (proposed increase cancelled) | 2026 | https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/corporations/whats-new-corporations.html |
| Ontario surtax, tax reduction, Health Premium | 2022-2026 | https://www.canada.ca/en/revenue-agency/services/forms-publications/payroll/t4032-payroll-deductions-tables.html (select Ontario and year) |
| Ontario Health Premium statutory formula | current law | https://www.ontario.ca/laws/statute/07t11 |
| Ontario BPA, surtax thresholds, tax reduction | 2022 | https://data.ontario.ca/datastore/dump/1ee6b3a7-c357-46c2-8aef-27f10ed7126e?format=json |
| Ontario BPA, surtax thresholds, tax reduction | 2023 | https://data.ontario.ca/dataset/6e252f87-6578-4929-a4f0-21b6fc0bfe4f/resource/feaa1663-1067-495a-b8ff-a6de5feeb9f5/download/personal-income-tax-rates-en.csv |
| Ontario BPA, surtax thresholds, tax reduction | 2024 | https://data.ontario.ca/datastore/dump/81e8b36d-dacc-4c1a-8dc8-8b03d5b912a7?format=json |
| Ontario dataset landing page (all years) | all | https://data.ontario.ca/dataset/personal-income-tax-rates-and-credits |

## CPP, CPP2 and EI (official, CRA)
| Data | Years | URL |
|---|---|---|
| CPP rate, max pensionable earnings, exemption, max contribution | 2022-2026 | https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/payroll/payroll-deductions-contributions/canada-pension-plan-cpp/cpp-contribution-rates-maximums-exemptions.html |
| CPP2 (starts 2024) | 2024-2026 | https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/payroll/calculating-deductions/making-deductions/second-additional-cpp-contribution-rates-maximums.html |
| EI standard and Quebec rates | 2022-2026 | https://www.canada.ca/en/revenue-agency/services/tax/businesses/topics/payroll/payroll-deductions-contributions/employment-insurance-ei/ei-premium-rates-maximums.html |

## Quebec (official, Revenu Quebec unless noted)
| Data | Years | URL |
|---|---|---|
| Brackets, BPA, credit amounts, QPP, QPIP | 2023 | https://www.revenuquebec.ca/en/businesses/source-deductions-and-employer-contributions/employers-kit/principal-changes-for-2023/ |
| same | 2024 | https://www.revenuquebec.ca/en/businesses/source-deductions-and-employer-contributions/employers-kit/principal-changes-for-2024-employers-kit/ |
| same | 2025 | https://www.revenuquebec.ca/en/businesses/source-deductions-and-employer-contributions/employers-kit/principal-changes-for-2025-employers-kit/ |
| same | 2026 | https://www.revenuquebec.ca/en/businesses/source-deductions-and-employer-contributions/employers-principal-changes-for-2026/ |
| Thresholds and BPA (Quebec Finance Ministry) | 2022, 2023 | https://cdn-contenu.quebec.ca/cdn-contenu/adm/min/finances/publications-adm/parametres/AUTEN_IncomeTax2023.pdf |

## Unverified or incomplete data - confirm before relying on them
| Data | Years | URL |
|---|---|---|
| Federal 2025 top-up credit on certain non-refundable credits | 2025 | https://www.canada.ca/en/revenue-agency/services/tax/individuals/topics/about-your-tax-return/tax-return/completing-your-return/deductions-credits-expenses/line-34990-top-up-tax-credit.html |
| Quebec 2022 rates 15% / 20% / 24% / 25.75% | 2022 | https://raymondjames.ca/deborahreid/insights/2022/06/07/tax-flash-bulletin-2022-quebec-budget-highlights and https://www.taxtips.ca/priortaxrates/tax-rates-2021-2022/qc.htm |
| Federal 2022 BPA minimum $12,719 | 2022 | https://support.sparkrock.com/en/support/solutions/articles/8000118068-2022-payroll-tax-update-canada |

The Ontario 2025 and 2026 data files are XLSX-only on data.ontario.ca. Download and check them by hand:
https://data.ontario.ca/dataset/personal-income-tax-rates-and-credits

## Still to get
- Federal 2022: other credit amounts (BPA minimum is unverified, see above)
- Quebec 2022: QPP/QPIP figures, age amount and other credit amounts
## Investment universe references
| Instrument or data | Use in prototype | Source |
|---|---|---|
| Illustrative one-year GIC | CDIC GIC eligibility/coverage context; catalog 3% rate is an assumption, not sourced as a live offer | https://www.cdic.ca/depositors/whats-covered/guaranteed-investment-certificates-gics/ |
| VSB Vanguard Canadian Short-Term Bond Index ETF | Issuer fund facts and published risk label mapped to project scale | https://fund-docs.vanguard.com/VSB_Canadian_Short_Term_Bond_Index_ETF_ETF_9553_EN_FACTS.pdf |
| XBB iShares Core Canadian Universe Bond Index ETF | Issuer fund facts and published risk label mapped to project scale | https://www.blackrock.com/ca/investors/en/literature/etf-summary/xbb-facts-en-ca.pdf |
| Monthly adjusted price history | Downloaded through yfinance from Yahoo Finance; historical market data, not a forecast | https://finance.yahoo.com/ |

Risk scores in the catalog are project screening grades. The one-year GIC rate, risk mappings, and synthetic returns are not live financial product terms or recommendations.
