"""Realistic mock data fallback so JobOfferGuard demos never crash offline."""

from typing import Dict

KNOWN_ESTABLISHED_COMPANIES = {
    "zoho": ("Zoho Corporation", 15000, 1996, "Bootstrapped / Privately Held", "Chennai, Tamil Nadu, India", "https://www.zoho.com/careers/"),
    "razorpay": ("Razorpay", 3000, 2014, "$741M+ (Series F)", "Bengaluru, Karnataka, India", "https://razorpay.com/jobs/"),
    "infosys": ("Infosys", 317000, 1981, "Public (NSE: INFY)", "Bengaluru, Karnataka, India", "https://www.infosys.com/careers/"),
    "tcs": ("Tata Consultancy Services", 600000, 1968, "Public (NSE: TCS)", "Mumbai, Maharashtra, India", "https://www.tcs.com/careers"),
    "wipro": ("Wipro", 230000, 1945, "Public (NSE: WIPRO)", "Bengaluru, Karnataka, India", "https://careers.wipro.com/"),
    "flipkart": ("Flipkart", 22000, 2007, "Acquired by Walmart", "Bengaluru, Karnataka, India", "https://www.flipkartcareers.com/"),
    "swiggy": ("Swiggy", 5500, 2014, "Public (NSE: SWIGGY)", "Bengaluru, Karnataka, India", "https://careers.swiggy.com/"),
    "zomato": ("Zomato", 4000, 2008, "Public (NSE: ZOMATO)", "Gurugram, Haryana, India", "https://www.zomato.com/careers"),
    "phonepe": ("PhonePe", 5000, 2015, "$1.7B+ Private", "Bengaluru, Karnataka, India", "https://www.phonepe.com/careers/"),
    "freshworks": ("Freshworks", 4900, 2010, "Public (NASDAQ: FRSH)", "Chennai, Tamil Nadu, India", "https://www.freshworks.com/company/careers/"),
    "postman": ("Postman", 1100, 2014, "$433M (Series D)", "Bengaluru, Karnataka, India", "https://www.postman.com/company/careers/"),
    "browserstack": ("BrowserStack", 1000, 2011, "$250M (Series B)", "Mumbai, Maharashtra, India", "https://www.browserstack.com/careers"),
    "zerodha": ("Zerodha", 1200, 2010, "Bootstrapped / Privately Held", "Bengaluru, Karnataka, India", "https://zerodha.com/careers/"),
    "cred": ("CRED", 1500, 2018, "$800M+ (Series F)", "Bengaluru, Karnataka, India", "https://careers.cred.club/"),
    "groww": ("Groww", 1400, 2016, "$393M (Series E)", "Bengaluru, Karnataka, India", "https://groww.in/careers"),
    "hcltech": ("HCLTech", 220000, 1976, "Public (NSE: HCLTECH)", "Noida, Uttar Pradesh, India", "https://www.hcltech.com/careers"),
    "tech mahindra": ("Tech Mahindra", 145000, 1986, "Public (NSE: TECHM)", "Pune, Maharashtra, India", "https://careers.techmahindra.com/"),
    "paytm": ("Paytm", 10000, 2010, "Public (NSE: PAYTM)", "Noida, Uttar Pradesh, India", "https://paytm.com/careers/"),
    "meesho": ("Meesho", 1800, 2015, "$1.1B+ Private", "Bengaluru, Karnataka, India", "https://www.meesho.io/jobs"),
    "nykaa": ("Nykaa", 3000, 2012, "Public (NSE: NYKAA)", "Mumbai, Maharashtra, India", "https://www.nykaa.com/careers"),
}

KNOWN_COMPANIES: Dict[str, Dict] = {
    slug: {
        "crustdata": {
            "found": True,
            "name": name,
            "headcount": hc,
            "founded_year": yr,
            "funding": funding,
            "leadership": [],
            "location": loc,
            "source": "mock_crustdata",
        },
        "olostep": {
            "found": True,
            "website_summary": f"{name} official careers portal and company profile.",
            "search_results": [
                {
                    "title": f"{name} Official Careers",
                    "url": careers_url,
                    "snippet": f"Official careers page for {name}. Candidates are never charged fees for interviews.",
                }
            ],
            "source": "mock_olostep",
        },
    }
    for slug, (name, hc, yr, funding, loc, careers_url) in KNOWN_ESTABLISHED_COMPANIES.items()
}


def get_mock_crustdata(company_name: str, website: str = "") -> Dict:
    """Return mock Crustdata response based on company name or domain."""
    key = (company_name or "").strip().lower()
    for known, data in KNOWN_COMPANIES.items():
        if known in key and ".example" not in (website or "").lower():
            return dict(data["crustdata"])

    if ".example" in (website or "").lower() or "scam" in key or "fraud" in key:
        return {
            "found": False,
            "name": company_name,
            "headcount": None,
            "founded_year": None,
            "funding": None,
            "leadership": [],
            "location": None,
            "source": "mock_crustdata_not_found",
        }

    # Small startup / unknown company fallback
    return {
        "found": False,
        "name": company_name,
        "headcount": None,
        "founded_year": None,
        "funding": None,
        "leadership": [],
        "location": None,
        "source": "mock_crustdata_limited",
    }


def get_mock_olostep(company_name: str, website: str = "") -> Dict:
    """Return mock Olostep search/scrape response."""
    key = (company_name or "").strip().lower()
    for known, data in KNOWN_COMPANIES.items():
        if known in key and ".example" not in (website or "").lower():
            return dict(data["olostep"])

    return {
        "found": False,
        "website_summary": "",
        "search_results": [],
        "source": "mock_olostep_not_found",
    }
