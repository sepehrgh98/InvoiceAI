"""All checks, by the name used in config.yaml.

The pipeline looks up each name listed under `checks:` here and creates that check.
"""

from invoiceai.core.checks.arithmetic import LineMath, LineSum, TaxMath, Total
from invoiceai.core.checks.consistency import CurrencyMatch
from invoiceai.core.checks.dates import Dates
from invoiceai.core.checks.fields import AmbiguousFormat, RequiredFields, Unreadable

ALL_CHECKS = (
    Unreadable,
    RequiredFields,
    AmbiguousFormat,
    LineMath,
    LineSum,
    TaxMath,
    Total,
    Dates,
    CurrencyMatch,
)

CHECKS = {check.name: check for check in ALL_CHECKS}
