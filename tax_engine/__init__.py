"""Tax calculation interfaces."""

from tax_engine.tax_calculator import calculate_tax, calculate_tax_from_events
from tax_engine.taxable_events import TaxableEvents

__all__ = ["TaxableEvents", "calculate_tax", "calculate_tax_from_events"]
