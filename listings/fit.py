from decimal import Decimal


def estimate_snowboard_fit(length_cm, boot_size_us):
    """Return a rough rider range and boot-width note from the supplied anchor.

    The project heuristic is anchored at 160 cm = 175–190 cm, 155–215 lb.
    It is a starting point only; board models and profiles have their own charts.
    Boot size affects the width guidance, not the height/weight range.
    """
    if not length_cm:
        return None
    return {
        'height_min_cm': length_cm + 15,
        'height_max_cm': length_cm + 30,
        'weight_min_lb': Decimal(length_cm - 5),
        'weight_max_lb': Decimal(length_cm + 55),
        'boot_note': snowboard_boot_note(boot_size_us),
    }


def snowboard_boot_note(boot_size_us):
    if boot_size_us is None:
        return 'Add a boot size to see a board-width fit reminder.'
    if boot_size_us >= Decimal('12'):
        return 'Large boots: check the board waist width and consider a wide model to reduce toe or heel drag.'
    if boot_size_us >= Decimal('10.5'):
        return 'Boot size is near the upper end for many standard-width boards. Check the waist width; a mid-wide or wide model may fit better.'
    return 'Confirm binding fit and boot overhang with the board or binding maker.'
