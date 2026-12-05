from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(unique=True)

    class Meta:
        verbose_name_plural = 'categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Item(models.Model):
    MAX_PHOTOS = 5

    class Condition(models.TextChoices):
        LIKE_NEW = 'like_new', 'Like new'
        GOOD = 'good', 'Good'
        FAIR = 'fair', 'Fair'

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='items'
    )
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name='items'
    )
    title = models.CharField(max_length=100)
    description = models.TextField()
    daily_price = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('1.00'))],
    )
    condition = models.CharField(max_length=10, choices=Condition.choices)
    pickup_instructions = models.TextField(
        blank=True,
        help_text='Where and when the renter can pick up and drop off.',
    )
    equipment_length_cm = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text='Ski or snowboard length in centimeters.'
    )
    boot_size_us = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True,
        help_text='US boot size, if boots are included.',
    )
    ski_waist_width_mm = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text='Ski waist width in millimeters.',
    )
    ski_boot_size_mondo = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True,
        help_text='Mondo Point size if ski boots are included.',
    )
    ski_boot_sole_length_mm = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text='Boot sole length in millimeters for binding compatibility.',
    )
    ski_binding_din_min = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True,
        help_text='Lowest DIN value marked on the binding; not a recommended setting.',
    )
    ski_binding_din_max = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True,
        help_text='Highest DIN value marked on the binding; not a recommended setting.',
    )
    rider_height_min_cm = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text='Stored in centimeters; snowboard estimate or optional lender-provided ski guidance.',
    )
    rider_height_max_cm = models.PositiveSmallIntegerField(
        null=True, blank=True,
        help_text='Stored in centimeters; snowboard estimate or optional lender-provided ski guidance.',
    )
    rider_weight_min_lb = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True,
        help_text='Optional recommended rider weight range, in pounds.',
    )
    rider_weight_max_lb = models.DecimalField(
        max_digits=5, decimal_places=1, null=True, blank=True,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} (${self.daily_price}/day)'

    def clean(self):
        from django.core.exceptions import ValidationError

        errors = {}
        if self.equipment_length_cm is not None and not 80 <= self.equipment_length_cm <= 220:
            errors['equipment_length_cm'] = 'Enter an equipment length between 80 and 220 cm.'
        if self.boot_size_us is not None and not 1 <= self.boot_size_us <= 20:
            errors['boot_size_us'] = 'Enter a US boot size between 1 and 20.'
        if self.rider_height_min_cm and self.rider_height_max_cm and self.rider_height_min_cm > self.rider_height_max_cm:
            errors['rider_height_max_cm'] = 'Maximum height must be at least the minimum height.'
        if self.rider_weight_min_lb and self.rider_weight_max_lb and self.rider_weight_min_lb > self.rider_weight_max_lb:
            errors['rider_weight_max_lb'] = 'Maximum weight must be at least the minimum weight.'
        if self.ski_waist_width_mm is not None and not 40 <= self.ski_waist_width_mm <= 150:
            errors['ski_waist_width_mm'] = 'Enter a ski waist width between 40 and 150 mm.'
        if self.ski_boot_sole_length_mm is not None and not 180 <= self.ski_boot_sole_length_mm <= 400:
            errors['ski_boot_sole_length_mm'] = 'Enter a boot sole length between 180 and 400 mm.'
        if self.ski_boot_size_mondo is not None and not 15 <= self.ski_boot_size_mondo <= 35:
            errors['ski_boot_size_mondo'] = 'Enter a Mondo Point size between 15 and 35.'
        for name in ('ski_binding_din_min', 'ski_binding_din_max'):
            value = getattr(self, name)
            if value is not None and not Decimal('0.5') <= value <= Decimal('20'):
                errors[name] = 'Enter a binding DIN range value between 0.5 and 20.'
        if self.ski_binding_din_min and self.ski_binding_din_max and self.ski_binding_din_min > self.ski_binding_din_max:
            errors['ski_binding_din_max'] = 'Maximum binding DIN range must be at least the minimum.'
        if errors:
            raise ValidationError(errors)


class ItemPhoto(models.Model):
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='items/%Y/%m/')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'Photo for {self.item.title}'
