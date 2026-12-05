from decimal import Decimal


def estimate_snowboard_fit(length_cm):
    """Estimate a rider height and weight range from snowboard length."""
    if not length_cm:
        return None
    return {
        'height_min_cm': length_cm + 15,
        'height_max_cm': length_cm + 30,
        'weight_min_lb': Decimal(length_cm - 5),
        'weight_max_lb': Decimal(length_cm + 55),
    }
