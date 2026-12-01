
from tax_engine.data_loader import load_tax_data
from tax_engine.tax_credits import calculate_basic_personal_amount
from tax_engine.taxable_events import TaxableEvents


def calculate_ontario_surtax(basic_ontario_tax: float, surtax_rules: list) -> float:
    """Calculate Ontario surtax on provincial tax after non-refundable credits."""
    surtax = 0.0
    for rule in surtax_rules:
        surtax += max(0.0, basic_ontario_tax - rule["threshold"]) * rule["rate"]
    return round(surtax, 2)


def calculate_ontario_health_premium(taxable_income: float, schedule: list) -> float:
    """Calculate the Ontario Health Premium using its statutory income tiers."""
    premium = 0.0
    for tier in schedule:
        if taxable_income > tier["from"] and (
            tier["to"] is None or taxable_income <= tier["to"]
        ):
            premium = min(
                tier["cap"],
                tier["base"] + tier["rate"] * (taxable_income - tier["from"]),
            )
            break
    return round(premium, 2)


def calculate_bracket_tax(taxable_income: float, brackets: list) -> float:
    """Calculate progressive income tax before credits."""

    if taxable_income < 0:
        raise ValueError("Taxable income cannot be negative.")

    total_tax = 0.0

    for bracket in brackets:
        lower = bracket["from"]
        upper = bracket["to"]
        rate = bracket["rate"]

        if taxable_income <= lower:
            break

        if upper is None:
            taxable_amount = taxable_income - lower
        else:
            taxable_amount = min(taxable_income, upper) - lower

        total_tax += taxable_amount * rate

    return round(total_tax, 2)


def _calculate_tax_from_income(
    total_income: float,
    province: str,
    year: int,
    rrsp_deduction: float,
    income_breakdown: dict,
    fhsa_deduction: float = 0.0,
    prior_year_net_capital_loss_deduction: float = 0.0,
) -> dict:
    """Calculate federal and provincial income tax after supported credits."""

    if total_income < 0 or rrsp_deduction < 0:
        raise ValueError("Income and RRSP deduction must be non-negative.")

    if rrsp_deduction + fhsa_deduction > total_income:
        raise ValueError("RRSP and FHSA deductions exceed income before deductions.")
    if prior_year_net_capital_loss_deduction < 0:
        raise ValueError("Prior-year net capital loss deduction must be non-negative.")
    if prior_year_net_capital_loss_deduction > income_breakdown.get("taxable_capital_gains", 0):
        raise ValueError("Prior-year net capital loss deduction exceeds taxable capital gains.")

    if province not in ("ON", "QC"):
        raise ValueError("Supported provinces: ON, QC")

    # Step 1: Calculate taxable income
    taxable_income = total_income - rrsp_deduction - fhsa_deduction - prior_year_net_capital_loss_deduction

    # Step 2: Load federal and provincial tax data
    federal_data = load_tax_data("federal", year)
    provincial_data = load_tax_data(province, year)

    # Step 3: Calculate progressive bracket taxes
    federal_tax = calculate_bracket_tax(
        taxable_income, federal_data["brackets"]
    )

    provincial_tax = calculate_bracket_tax(
        taxable_income, provincial_data["brackets"]
    )

    # Step 4: Calculate Basic Personal Amount credits
    federal_bpa_credit = calculate_basic_personal_amount(
        taxable_income, federal_data
    )

    provincial_bpa_credit = calculate_basic_personal_amount(
        taxable_income, provincial_data
    )

    # Step 5: Apply non-refundable tax credits
    federal_tax_after_bpa = max(
        0, round(federal_tax - federal_bpa_credit, 2)
    )

    provincial_tax_after_bpa = max(
        0, round(provincial_tax - provincial_bpa_credit, 2)
    )
    provincial_tax_payable = provincial_tax_after_bpa

    provincial_surtax = 0.0
    ontario_tax_reduction = 0.0
    ontario_health_premium = 0.0
    if province == "ON":
        provincial_surtax = calculate_ontario_surtax(
            provincial_tax_after_bpa, provincial_data["surtax"]
        )
        ontario_tax_before_reduction = round(
            provincial_tax_after_bpa + provincial_surtax, 2
        )
        reduction_amount = provincial_data["tax_reduction_basic"]
        ontario_tax_reduction = min(
            ontario_tax_before_reduction,
            max(0, round(2 * reduction_amount - ontario_tax_before_reduction, 2)),
        )
        ontario_health_premium = calculate_ontario_health_premium(
            taxable_income, provincial_data["health_premium"]["schedule"]
        )
        provincial_tax_payable = max(0, round(
            ontario_tax_before_reduction - ontario_tax_reduction
            + ontario_health_premium, 2
        ))

    # Step 6: Calculate combined tax after BPA
    combined_tax_after_bpa = round(
        federal_tax_after_bpa + provincial_tax_after_bpa, 2
    )
    combined_tax_payable = round(federal_tax_after_bpa + provincial_tax_payable, 2)

    # Step 7: Return tax breakdown
    return {
        "tax_year": year,
        "province": province,
        "annual_income": total_income,
        "total_income_before_deductions": total_income,
        **income_breakdown,
        "rrsp_deduction": rrsp_deduction,
        "fhsa_deduction": fhsa_deduction,
        "prior_year_net_capital_loss_deduction": prior_year_net_capital_loss_deduction,
        "taxable_income": taxable_income,

        # Tax before credits
        "federal_bracket_tax": federal_tax,
        "provincial_bracket_tax": provincial_tax,
        "combined_bracket_tax": round(
            federal_tax + provincial_tax, 2
        ),

        # Basic Personal Amount credits
        "federal_bpa_credit": federal_bpa_credit,
        "provincial_bpa_credit": provincial_bpa_credit,
        "provincial_surtax": provincial_surtax,
        "ontario_tax_reduction": ontario_tax_reduction,
        "ontario_health_premium": ontario_health_premium,

        # Tax after credits
        "federal_tax_after_bpa": federal_tax_after_bpa,
        "provincial_tax_after_bpa": provincial_tax_after_bpa,
        "combined_tax_after_bpa": combined_tax_after_bpa,
        "provincial_tax_payable": provincial_tax_payable,
        "combined_tax_payable": combined_tax_payable,
    }


def calculate_tax(
    annual_income: float,
    province: str,
    year: int,
    rrsp_deduction: float = 0,
) -> dict:
    """Calculate tax from ordinary income, preserving the original API."""
    inclusion_rate = load_tax_data("federal", year)["capital_gains_inclusion_rate"]
    return _calculate_tax_from_income(
        total_income=annual_income,
        province=province,
        year=year,
        rrsp_deduction=rrsp_deduction,
        income_breakdown={
            "ordinary_income": annual_income,
            "interest_income": 0.0,
            "rrsp_withdrawals": 0.0,
            "realized_capital_gains": 0.0,
            "realized_capital_losses": 0.0,
            "net_capital_gain_before_inclusion": 0.0,
            "capital_gains_inclusion_rate": inclusion_rate,
            "taxable_capital_gains": 0.0,
            "unused_net_capital_loss": 0.0,
        },
    )


def calculate_tax_from_events(
    events: TaxableEvents,
    province: str,
    year: int,
) -> dict:
    """Calculate tax from explicit annual income and investment events.

    Interest and RRSP withdrawals are ordinary income. Current-year realized
    losses offset current-year realized gains; excess losses are reported as
    an unused net capital loss and do not reduce other income. An explicitly
    supplied, already adjusted prior-year loss deduction then reduces taxable
    income up to the remaining taxable capital gains.
    """
    if not isinstance(events, TaxableEvents):
        raise TypeError("events must be a TaxableEvents instance.")

    federal_data = load_tax_data("federal", year)
    inclusion_rate = federal_data["capital_gains_inclusion_rate"]
    net_capital_gain = (
        events.realized_capital_gains - events.realized_capital_losses
    )
    taxable_capital_gains = round(max(0.0, net_capital_gain) * inclusion_rate, 2)
    unused_net_capital_loss = round(max(0.0, -net_capital_gain) * inclusion_rate, 2)
    total_income = (
        events.ordinary_income
        + events.interest_income
        + events.rrsp_withdrawals
        + taxable_capital_gains
    )

    return _calculate_tax_from_income(
        total_income=total_income,
        province=province,
        year=year,
        rrsp_deduction=events.rrsp_deduction,
        fhsa_deduction=events.fhsa_deduction,
        prior_year_net_capital_loss_deduction=events.prior_year_net_capital_loss_deduction,
        income_breakdown={
            "ordinary_income": events.ordinary_income,
            "interest_income": events.interest_income,
            "rrsp_withdrawals": events.rrsp_withdrawals,
            "realized_capital_gains": events.realized_capital_gains,
            "realized_capital_losses": events.realized_capital_losses,
            "net_capital_gain_before_inclusion": round(net_capital_gain, 2),
            "capital_gains_inclusion_rate": inclusion_rate,
            "taxable_capital_gains": taxable_capital_gains,
            "unused_net_capital_loss": unused_net_capital_loss,
        },
    )
