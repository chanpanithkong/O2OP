"""Role & permission catalogue (SRS 2.2).

Two kinds of module:
  - GLOBAL_MODULES: decided by the user's own role (platform screens, merchant applications).
  - BUSINESS_MODULES: decided only by active duty grants (role x shop x outlet x period). A Super Admin has
    no grant, so they cannot browse orders, drawers or payments of a merchant (SRS 2.2 boundary).

Flags: V=view C=create U=update D=delete A=approve J=reject P=process(post/issue/start/deliver)
       R=reverse X=cancel/void E=export/print M=manage(all of the above)
"""
import re
from typing import Dict, List, Tuple

CORE_MODULES: List[str] = ["dashboard", "users", "roles", "settings", "notifications", "reports"]
GLOBAL_MODULES: List[str] = CORE_MODULES + ["merchants"]

BUSINESS_MODULES: List[str] = [
    "shops",  # shop, outlets, tables, stations, terminals, staff duties
    "receivers",  # settlement destination (maker-checker)
    "catalog",
    "qr_codes",
    "orders",
    "kitchen",
    "pos",
    "shifts",
    "inventory",
    "payments",
    "delivery",
    "b2b",
    "settlements",
    "loyalty",
    "telegram",
]

MODULES: List[str] = GLOBAL_MODULES + BUSINESS_MODULES

# Role code -> (Name EN, Name KM, Description)
ROLE_DEFINITIONS: Dict[str, Tuple[str, str, str]] = {
    "SUPER_ADMIN": ("Super Admin", "អ្នកគ្រប់គ្រងប្រព័ន្ធ", "Reviews merchants, suspends service, manages platform users and settings"),
    "MERCHANT_OWNER": ("Merchant Owner", "ម្ចាស់ហាង", "Manages own shops, outlets, catalog, prices and staff"),
    "CASHIER": ("Cashier", "អ្នកគិតលុយ", "Sells, accepts orders, releases goods and runs a drawer shift"),
    "KITCHEN": ("Kitchen / Packing", "ផ្ទះបាយ / វេចខ្ចប់", "Prepares and packs station tickets"),
    "FINANCE": ("Finance Officer", "មន្ត្រីហិរញ្ញវត្ថុ", "Reviews payments, refunds, drawer variances and stock differences"),
}

# Roles that may be given as a duty inside a shop.
DUTY_ROLES: List[str] = ["MERCHANT_OWNER", "CASHIER", "KITCHEN", "FINANCE"]

DEFAULT_RBAC_MATRIX: Dict[str, Dict[str, str]] = {
    "SUPER_ADMIN": {**{m: "V,C,U,D,A,J,P,R,X,E,M" for m in CORE_MODULES}, "merchants": "V,A,J"},
    "MERCHANT_OWNER": {
        "dashboard": "V",
        "notifications": "V,U",
        "reports": "V,C,E",
        "merchants": "V,C,U",
        "shops": "V,C,U,D,M",
        "receivers": "V,C,A,J",
        "catalog": "V,C,U,D,A,E,M",
        "qr_codes": "V,C,U,E",
        "orders": "V,U,P,X",
        "kitchen": "V,P",
        "pos": "V,C,P,A",
        "shifts": "V,C,P,A",
        "inventory": "V,C,U,A",
        "payments": "V,C,A,J,P",
        "delivery": "V,C,U,P,M",
        "b2b": "V,C,U,A,E,M",
        "settlements": "V,C,A,E",
        "loyalty": "V,C,U,D,M",
        "telegram": "V,C,U,M",
    },
    "CASHIER": {
        "dashboard": "V",
        "notifications": "V,U",
        "catalog": "V",
        "orders": "V,U,P,X",
        "kitchen": "V",
        "pos": "V,C,P",
        "shifts": "V,C,P",
        "inventory": "V,C",
        "payments": "V,C",
        "delivery": "V,P",
        "settlements": "V,C",
        "loyalty": "V",
    },
    "KITCHEN": {
        "dashboard": "V",
        "notifications": "V,U",
        "kitchen": "V,P",
        "inventory": "V",
    },
    "FINANCE": {
        "dashboard": "V",
        "notifications": "V,U",
        "reports": "V,C,E",
        "receivers": "V,A,J",
        "orders": "V",
        "shifts": "V,A",
        "inventory": "V,A",
        "payments": "V,C,A,J,P,E",
        "b2b": "V,C,U,A,E",
        "settlements": "V,C,A,E,M",
        "loyalty": "V",
    },
}


def parse_flags(flag_str: str) -> dict[str, bool]:
    """Accepts "V,C,U" or compact SRS form "VCUDAJPXE"; dashes/blank mean no access."""
    flags = set(re.sub(r"[^VCUDAJPRXEM]", "", (flag_str or "").upper()))
    return {
        "can_view": "V" in flags,
        "can_create": "C" in flags,
        "can_update": "U" in flags,
        "can_delete": "D" in flags,
        "can_approve": "A" in flags,
        "can_reject": "J" in flags,
        "can_process": "P" in flags,
        "can_reverse": "R" in flags,
        "can_cancel": "X" in flags,
        "can_export": "E" in flags,
        "can_manage": "M" in flags,
    }
