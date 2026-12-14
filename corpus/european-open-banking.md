# European open banking API desk notes

These notes are internal research scaffolding. They name where to verify a claim. They do not invent a price or a certificate.

## Watchlist (Europe, payments and account APIs)

1. **TrueLayer** (United Kingdom) — payments and account-data APIs. Primary site: https://truelayer.com. Pricing is commercial; confirm the live rate card before citing a figure. Security claims belong on the vendor trust or security page.
2. **Tink** (Sweden, Visa) — account aggregation and payment initiation. Primary site: https://tink.com. Public unit prices are not stored in this library.
3. **Yapily** (United Kingdom) — AIS and PIS connectivity. Primary site: https://www.yapily.com. Pricing is typically on request.
4. **Token.io** (United Kingdom) — account-to-account payments. Primary site: https://token.io.
5. **GoCardless** (United Kingdom) — direct debit and instant bank pay. Some products have a public pricing page at https://gocardless.com.
6. **Adyen** (Netherlands) — acquiring and local payment methods. Site: https://www.adyen.com. PCI DSS is in scope for card data; confirm the current Attestation of Compliance on the vendor page.
7. **Mollie** (Netherlands) — European payment methods. Site: https://www.mollie.com. Some per-method fees are published; cite the live page and date.
8. **Plaid** (United States, with a European product) — account connectivity. Site: https://plaid.com.

## How to cite pricing

- Prefer a dated screenshot or a URL of a public pricing page.
- If the vendor only offers enterprise quotes, write “list price unstated” instead of interpolating a number.
- Do not copy a blog’s uncited fee table into a dossier as fact.

## How to cite security and compliance

- ISO 27001, SOC 2, PCI DSS, and similar labels are vendor claims until the trust centre or certificate register is opened.
- For EU financial entities, DORA (Regulation (EU) 2022/2554) applies from 17 January 2025 to ICT risk, incidents, testing, and third-party ICT providers.
- PSD2 (Directive (EU) 2015/2366) and the SCA RTS (Delegated Regulation (EU) 2018/389) remain the core open-banking legal frame for account access and strong customer authentication.
- GDPR (Regulation (EU) 2016/679) still governs personal data in account-information products.
