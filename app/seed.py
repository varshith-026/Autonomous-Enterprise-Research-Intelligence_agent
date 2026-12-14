"""Desk ledger shipped with the product.

Rows describe where to verify a claim. They do not invent prices or certificates.
"""

from __future__ import annotations

VENDORS: list[tuple] = [
    (
        "TrueLayer",
        "United Kingdom",
        "Europe",
        "Open banking",
        "Payments and account-data APIs",
        "Usage-based commercial terms. Confirm the current rate card on the vendor site before citing a figure.",
        "Security claims must be read on the vendor trust page. Do not cite a certificate that page does not show.",
        "https://truelayer.com",
        1,
    ),
    (
        "Tink",
        "Sweden",
        "Europe",
        "Open banking",
        "Account aggregation and payment initiation",
        "Enterprise packaging under Visa. Public list pricing was not copied into this ledger.",
        "Confirm current attestations on the Tink or Visa trust materials before citing them.",
        "https://tink.com",
        2,
    ),
    (
        "Yapily",
        "United Kingdom",
        "Europe",
        "Open banking",
        "Account information and payment initiation APIs",
        "Pricing is on request. A per-call price is not stored here and must not be inferred.",
        "Confirm compliance attestations on the vendor site. This ledger does not assert a current certificate.",
        "https://www.yapily.com",
        3,
    ),
    (
        "Token.io",
        "United Kingdom",
        "Europe",
        "Open banking",
        "Account-to-account payments",
        "Enterprise agreements. No public unit price is stored in this ledger.",
        "Verify current certifications on the vendor trust page.",
        "https://token.io",
        4,
    ),
    (
        "GoCardless",
        "United Kingdom",
        "Europe",
        "Bank payments",
        "Direct debit and instant bank pay",
        "Some products have a public pricing page. Open that page and cite the figure and date.",
        "PCI scope and security notes must be taken from the vendor's own security pages.",
        "https://gocardless.com",
        5,
    ),
    (
        "Salt Edge",
        "Canada",
        "Europe",
        "Open banking",
        "Account-information connections, including European coverage",
        "Packaging is published as plans. Confirm figures on the vendor pricing page before citing them.",
        "Verify ISO and regulatory claims on the vendor site. Headquarters are in Canada.",
        "https://www.saltedge.com",
        6,
    ),
    (
        "Adyen",
        "Netherlands",
        "Europe",
        "Payment processing",
        "Card acquiring and local payment methods",
        "Interchange-plus and contract pricing. Cite only a figure printed on a primary page.",
        "PCI DSS is in scope for card data. Confirm the current Attestation of Compliance separately.",
        "https://www.adyen.com",
        7,
    ),
    (
        "Mollie",
        "Netherlands",
        "Europe",
        "Payment processing",
        "European payment methods for platforms and merchants",
        "Public per-method fees exist for some products. Cite the live page, not this ledger.",
        "Confirm security and compliance statements on the vendor site.",
        "https://www.mollie.com",
        8,
    ),
    (
        "Plaid",
        "United States",
        "Europe",
        "Open banking",
        "Account connectivity, with a European product",
        "Pricing is commercial. This ledger does not store a European list price.",
        "Treat trust-center claims as vendor statements until the page is opened.",
        "https://plaid.com",
        9,
    ),
]

REGULATIONS: list[tuple] = [
    (
        "PSD2",
        "European Union",
        "Directive (EU) 2015/2366 sets payment-services rules, including access to account data for regulated providers and strong customer authentication.",
        "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32015L2366",
    ),
    (
        "SCA RTS",
        "European Union",
        "Commission Delegated Regulation (EU) 2018/389 sets regulatory technical standards for strong customer authentication and common and secure open standards of communication.",
        "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32018R0389",
    ),
    (
        "GDPR",
        "European Union",
        "Regulation (EU) 2016/679 governs personal data. An open-banking vendor processing account data needs a stated role, lawful basis, and transfer position.",
        "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679",
    ),
    (
        "DORA",
        "European Union",
        "Regulation (EU) 2022/2554 on digital operational resilience applies from 17 January 2025. Financial entities must manage ICT risk, incidents, testing, and third-party ICT providers.",
        "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32022R2554",
    ),
]

VENDOR_NAMES: list[str] = [row[0] for row in VENDORS]
