from django import template


register = template.Library()


@register.filter
def feet_inches(height_cm):
    if height_cm in (None, ''):
        return '—'
    total_inches = round(float(height_cm) / 2.54)
    feet, inches = divmod(total_inches, 12)
    return f'{feet}\'{inches}"'
