# NIST NVD status, CVSS metrics and 2026 enrichment changes

- NVD program page: https://www.nist.gov/itl/nvd
- CVSS metrics: https://nvd.nist.gov/vuln-metrics/cvss
- Accessed: 2026-12-05

## Version/status observations
NIST's 2026 notices describe a risk-based enrichment model beginning 2026-04-15, prioritizing KEV entries and selected government/critical software. NVD records may exist without immediate enrichment. The NVD page also documents 2026-06-17 expansion to include SSVC and CVE affected data, and a 2026-08-26 technical update.

## Servo-system application
Use CVE records and NVD enrichment as inputs, not as sole proof of applicability. Reconcile records with vendor advisories, actual BOM/SBOM, firmware build IDs, configuration and exposure.

## Boundary
No NVD score, CPE match, or missing enrichment must be interpreted in isolation. NVD itself states CVSS is a severity measure, not risk.
