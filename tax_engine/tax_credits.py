
def calculate_basic_personal_amount(
    taxable_income: float,
    tax_data: dict
) -> float:
    """
    Calculate the Basic Personal Amount (BPA) credit.
    Supports fixed and income-dependent BPA values.
    """

    bpa = tax_data["basic_personal_amount"]
    credit_rate = tax_data["credit_rate"]

    if isinstance(bpa, (int, float)):
        amount = bpa

    elif isinstance(bpa, dict):
        maximum = bpa["max"]
        minimum = bpa["min"]
        phase_out_start = bpa["phase_out_start"]
        phase_out_end = bpa["phase_out_end"]

        if taxable_income <= phase_out_start:
            amount = maximum

        elif taxable_income >= phase_out_end:
            amount = minimum

        else:
            proportion = (
                (taxable_income - phase_out_start)
                / (phase_out_end - phase_out_start)
            )

            amount = maximum - proportion * (maximum - minimum)

    else:
        raise ValueError("Unsupported BPA format.")

    return round(amount * credit_rate, 2)
