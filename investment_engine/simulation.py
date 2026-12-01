"""One-year deterministic account balance simulation."""

from dataclasses import dataclass

from investment_engine.models import (
    AccountType,
    AccountYearInput,
    NonRegisteredAssetYearInput,
)


@dataclass(frozen=True)
class AccountYearResult:
    account_id: str
    account_type: AccountType
    opening_balance: float
    contribution: float
    withdrawal: float
    balance_before_return: float
    annual_return: float
    investment_growth: float
    closing_balance: float
    rrsp_deduction_claimed: float


@dataclass(frozen=True)
class AnnualPortfolioResult:
    accounts: tuple[AccountYearResult, ...]
    opening_total: float
    contributions_total: float
    withdrawals_total: float
    investment_growth_total: float
    closing_total: float
    rrsp_contributions: float
    rrsp_deduction_claimed: float
    rrsp_withdrawals: float


@dataclass(frozen=True)
class NonRegisteredAssetYearResult:
    asset_id: str
    opening_market_value: float
    opening_acb: float
    purchase_amount: float
    market_value_before_sale: float
    annual_price_return: float
    sale_fraction: float
    sale_proceeds: float
    acb_disposed: float
    realized_capital_gain: float
    realized_capital_loss: float
    interest_income: float
    ending_market_value: float
    ending_acb: float
    ending_cash: float
    ending_value: float


@dataclass(frozen=True)
class NonRegisteredYearResult:
    assets: tuple[NonRegisteredAssetYearResult, ...]
    interest_income: float
    sale_proceeds: float
    realized_capital_gains: float
    realized_capital_losses: float
    ending_value: float


def _money(value: float) -> float:
    return round(value, 2)


def simulate_year(accounts: list[AccountYearInput]) -> AnnualPortfolioResult:
    """Apply start-of-year cash flows and fixed returns to account balances."""
    if not accounts:
        raise ValueError("At least one account is required.")

    account_ids = [account.account_id for account in accounts]
    if len(account_ids) != len(set(account_ids)):
        raise ValueError("account_id values must be unique within a simulation.")

    results = []
    for account in accounts:
        balance_before_return = (
            account.opening_balance + account.contribution - account.withdrawal
        )
        growth = balance_before_return * account.annual_return
        closing_balance = balance_before_return + growth
        results.append(AccountYearResult(
            account_id=account.account_id,
            account_type=account.account_type,
            opening_balance=_money(account.opening_balance),
            contribution=_money(account.contribution),
            withdrawal=_money(account.withdrawal),
            balance_before_return=_money(balance_before_return),
            annual_return=account.annual_return,
            investment_growth=_money(growth),
            closing_balance=_money(closing_balance),
            rrsp_deduction_claimed=_money(account.rrsp_deduction_claimed),
        ))

    return AnnualPortfolioResult(
        accounts=tuple(results),
        opening_total=_money(sum(item.opening_balance for item in results)),
        contributions_total=_money(sum(item.contribution for item in results)),
        withdrawals_total=_money(sum(item.withdrawal for item in results)),
        investment_growth_total=_money(sum(item.investment_growth for item in results)),
        closing_total=_money(sum(item.closing_balance for item in results)),
        rrsp_contributions=_money(sum(
            item.contribution for item in results
            if item.account_type == AccountType.RRSP
        )),
        rrsp_deduction_claimed=_money(sum(
            item.rrsp_deduction_claimed for item in results
        )),
        rrsp_withdrawals=_money(sum(
            item.withdrawal for item in results
            if item.account_type == AccountType.RRSP
        )),
    )


def simulate_non_registered_assets(
    assets: list[NonRegisteredAssetYearInput],
) -> NonRegisteredYearResult:
    """Calculate interest and realized gains/losses for non-registered assets.

    Cost base is allocated proportionally to the fraction sold, which models
    average adjusted cost base for one pool of identical property. Losses are
    reported separately and no superficial-loss adjustment is applied.
    """
    if not assets:
        raise ValueError("At least one non-registered asset is required.")

    asset_ids = [asset.asset_id for asset in assets]
    if len(asset_ids) != len(set(asset_ids)):
        raise ValueError("asset_id values must be unique within a simulation.")

    results = []
    for asset in assets:
        market_value_before_sale = (
            asset.opening_market_value + asset.purchase_amount
        ) * (1 + asset.annual_price_return)
        acb_before_sale = asset.opening_acb + asset.purchase_amount
        sale_proceeds = market_value_before_sale * asset.sale_fraction
        acb_disposed = acb_before_sale * asset.sale_fraction
        realized_result = sale_proceeds - acb_disposed
        ending_market_value = market_value_before_sale - sale_proceeds
        ending_acb = acb_before_sale - acb_disposed
        ending_cash = sale_proceeds + asset.interest_income

        results.append(NonRegisteredAssetYearResult(
            asset_id=asset.asset_id,
            opening_market_value=_money(asset.opening_market_value),
            opening_acb=_money(asset.opening_acb),
            purchase_amount=_money(asset.purchase_amount),
            market_value_before_sale=_money(market_value_before_sale),
            annual_price_return=asset.annual_price_return,
            sale_fraction=asset.sale_fraction,
            sale_proceeds=_money(sale_proceeds),
            acb_disposed=_money(acb_disposed),
            realized_capital_gain=_money(max(0, realized_result)),
            realized_capital_loss=_money(max(0, -realized_result)),
            interest_income=_money(asset.interest_income),
            ending_market_value=_money(ending_market_value),
            ending_acb=_money(ending_acb),
            ending_cash=_money(ending_cash),
            ending_value=_money(ending_market_value + ending_cash),
        ))

    return NonRegisteredYearResult(
        assets=tuple(results),
        interest_income=_money(sum(item.interest_income for item in results)),
        sale_proceeds=_money(sum(item.sale_proceeds for item in results)),
        realized_capital_gains=_money(sum(
            item.realized_capital_gain for item in results
        )),
        realized_capital_losses=_money(sum(
            item.realized_capital_loss for item in results
        )),
        ending_value=_money(sum(item.ending_value for item in results)),
    )
