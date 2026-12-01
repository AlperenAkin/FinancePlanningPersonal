"""Input models for a deterministic one-year account simulation."""

from dataclasses import dataclass
from enum import Enum
from math import isfinite


class AccountType(str, Enum):
    TFSA = "TFSA"
    RRSP = "RRSP"
    FHSA = "FHSA"
    RESP = "RESP"
    NON_REGISTERED = "non_registered"


@dataclass(frozen=True)
class AccountYearInput:
    """One account's starting balance, cash flows, and annual return.

    Contributions and withdrawals are assumed to occur at the start of the
    year. The annual return is then applied to the resulting invested balance.
    """

    account_id: str
    account_type: AccountType
    opening_balance: float
    contribution: float = 0.0
    withdrawal: float = 0.0
    annual_return: float = 0.0
    rrsp_deduction_claimed: float = 0.0

    def __post_init__(self) -> None:
        if not self.account_id.strip():
            raise ValueError("account_id must not be empty.")

        try:
            account_type = AccountType(self.account_type)
        except ValueError as error:
            raise ValueError(
                "Supported account types: TFSA, RRSP, FHSA, RESP, non_registered"
            ) from error
        object.__setattr__(self, "account_type", account_type)

        numeric_values = {
            "opening_balance": self.opening_balance,
            "contribution": self.contribution,
            "withdrawal": self.withdrawal,
            "annual_return": self.annual_return,
            "rrsp_deduction_claimed": self.rrsp_deduction_claimed,
        }
        for name, value in numeric_values.items():
            if not isfinite(value):
                raise ValueError(f"{name} must be a finite number.")

        for name in ("opening_balance", "contribution", "withdrawal", "rrsp_deduction_claimed"):
            if numeric_values[name] < 0:
                raise ValueError(f"{name} must be non-negative.")

        if self.annual_return <= -1:
            raise ValueError("annual_return must be greater than -1.0.")
        if self.withdrawal > self.opening_balance + self.contribution:
            raise ValueError("Withdrawal exceeds funds available at the start of the year.")

        if account_type != AccountType.RRSP and self.rrsp_deduction_claimed != 0:
            raise ValueError("rrsp_deduction_claimed can only be set for an RRSP.")
        if self.rrsp_deduction_claimed > self.contribution:
            raise ValueError("RRSP deduction claimed cannot exceed this year's contribution in this version.")


@dataclass(frozen=True)
class NonRegisteredAssetYearInput:
    """One non-registered asset's opening position and one-year activity.

    Purchases occur at the start of the year, the price return applies for the
    full year, and a sale occurs at year-end. Interest is supplied as an
    explicit dollar amount and remains as cash in the account.
    """

    asset_id: str
    opening_market_value: float
    opening_acb: float
    purchase_amount: float = 0.0
    annual_price_return: float = 0.0
    sale_fraction: float = 0.0
    interest_income: float = 0.0

    def __post_init__(self) -> None:
        if not self.asset_id.strip():
            raise ValueError("asset_id must not be empty.")

        values = {
            "opening_market_value": self.opening_market_value,
            "opening_acb": self.opening_acb,
            "purchase_amount": self.purchase_amount,
            "annual_price_return": self.annual_price_return,
            "sale_fraction": self.sale_fraction,
            "interest_income": self.interest_income,
        }
        for name, value in values.items():
            if not isfinite(value):
                raise ValueError(f"{name} must be a finite number.")

        for name in (
            "opening_market_value", "opening_acb", "purchase_amount", "interest_income"
        ):
            if values[name] < 0:
                raise ValueError(f"{name} must be non-negative.")

        if self.annual_price_return <= -1:
            raise ValueError("annual_price_return must be greater than -1.0.")
        if not 0 <= self.sale_fraction <= 1:
            raise ValueError("sale_fraction must be between 0 and 1.")
