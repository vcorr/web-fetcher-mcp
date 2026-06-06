# Fixed test corpus — 4 URLs, agreed before coding (spec §9)
# Replace with exact URLs before Phase 4 e2e validation.

PROSE_ARTICLE = "https://en.wikipedia.org/wiki/Kia_EV6"

# Nettiauto listing: tests table preservation (primary acceptance criterion)
NETTIAUTO_LISTING = "https://www.nettiauto.com/kia/ev6"

# Verkkokauppa product: tests JS render wait + metadata extraction
VERKKOKAUPPA_PRODUCT = "https://www.verkkokauppa.com/fi/product/831721/LG-27-4K-UHD-IPS-naytt"

# Bot-protected page: expected to fail gracefully
BOT_PROTECTED = "https://www.cloudflare.com/robots.txt"
