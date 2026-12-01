"""Structured annual income and investment events for tax calculation."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class TaxableEvents:
    """Annual cash/income events before tax-law transformations.

    Realized capital gains and losses are non-negative gross amounts. Current-
    year losses offset current-year gains. Prior-year losses are supplied as
    an already adjusted taxable-dollar deduction and cannot exceed taxable
    gains. RRSP withdrawals are treated as ordinary income; RRSP and FHSA
    deductions are supplied separately.
    """

    ordinary_income: float = 0.0
    interest_income: float = 0.0
    realized_capital_gains: float = 0.0
    realized_capital_losses: float = 0.0
    rrsp_withdrawals: float = 0.0
    rrsp_deduction: float = 0.0
    fhsa_deduction: float = 0.0
    prior_year_net_capital_loss_deduction: float = 0.0

    def __post_init__(self) -> None:
        values = {
            "ordinary_income": self.ordinary_income,
            "interest_income": self.interest_income,
            "realized_capital_gains": self.realized_capital_gains,
            "realized_capital_losses": self.realized_capital_losses,
            "rrsp_withdrawals": self.rrsp_withdrawals,
            "rrsp_deduction": self.rrsp_deduction,
            "fhsa_deduction": self.fhsa_deduction,
            "prior_year_net_capital_loss_deduction": self.prior_year_net_capital_loss_deduction,
        }
        for name, value in values.items():
            if not isfinite(value):
                raise ValueError(f"{name} must be a finite number.")
            if value < 0:
                raise ValueError(f"{name} must be non-negative.")
