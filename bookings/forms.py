from django import forms
from django.utils import timezone

from .availability import is_available
from .models import BlackoutDate, Booking, ConditionPhoto

class BookingRequestForm(forms.ModelForm):
    renter_height_feet = forms.IntegerField(min_value=3, max_value=8, label='Height (feet)')
    renter_height_inches = forms.IntegerField(min_value=0, max_value=11, label='Additional inches')
    renter_weight_lb = forms.DecimalField(min_value=50, max_value=500, decimal_places=1, label='Your weight (lb)')
    renter_shoe_size_us = forms.DecimalField(min_value=1, max_value=20, decimal_places=1, label='Your shoe size (US)')
    agreement = forms.BooleanField(
        required=True,
        label='I agree to the PeakShare rental terms shown above and will return the gear as agreed.',
    )
    class Meta:
        model = Booking
        fields = (
            'start_date', 'end_date', 'renter_height_feet', 'renter_height_inches',
            'renter_weight_lb', 'renter_shoe_size_us',
        )
        labels = {
            'renter_weight_lb': 'Your weight (lb)',
            'renter_shoe_size_us': 'Your shoe size (US)',
        }
        help_texts = {
            'renter_weight_lb': 'Shared with the lender to help discuss ski or snowboard fit.',
            'renter_shoe_size_us': 'Shared with the lender to check boot fit. Enter a half size if needed.',
        }
        widgets = {
            'start_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'end_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
        }

    def __init__(self, *args, item, **kwargs):
        super().__init__(*args, **kwargs)
        self.item = item

    def save(self, commit=True):
        booking = super().save(commit=False)
        booking.renter_height_cm = self.renter_height_cm
        if commit:
            booking.save()
            self.save_m2m()
        return booking

    def clean_renter_weight_lb(self):
        value = self.cleaned_data.get('renter_weight_lb')
        if value is not None and not 50 <= value <= 500:
            raise forms.ValidationError('Enter a weight between 50 and 500 lb.')
        return value

    def clean_renter_shoe_size_us(self):
        value = self.cleaned_data.get('renter_shoe_size_us')
        if value is not None and not 1 <= value <= 20:
            raise forms.ValidationError('Enter a US shoe size between 1 and 20.')
        return value

    def clean(self):
        cleaned = super().clean()
        feet = cleaned.get('renter_height_feet')
        inches = cleaned.get('renter_height_inches')
        if feet is not None and inches is not None:
            total_inches = feet * 12 + inches
            if not 36 <= total_inches <= 107:
                raise forms.ValidationError('Enter a height between 3 feet and 8 feet 11 inches.')
            self.renter_height_cm = round(total_inches * 2.54)
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        # If a date is missing or end < start, the field errors / model clean report it
        if not start or not end or end < start:
            return cleaned

        if start < timezone.localdate():
            raise forms.ValidationError("The start date can't be in the past.")
        if (end - start).days + 1 > Booking.MAX_DAYS:
            raise forms.ValidationError(
                f'Rentals are limited to {Booking.MAX_DAYS} days.'
            )
        if not is_available(self.item, start, end):
            raise forms.ValidationError(
                'Those dates are not available. Please pick different dates.'
            )
        return cleaned

class BlackoutDateForm(forms.ModelForm):
    class Meta:
        model = BlackoutDate
        fields = ('start_date', 'end_date', 'reason')
        widgets = {
            'start_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'end_date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
        }

    def __init__(self, *args, item, **kwargs):
        super().__init__(*args, **kwargs)
        self.item = item

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_date')
        end = cleaned.get('end_date')
        # Missing dates and end < start are reported elsewhere
        if not start or not end or end < start:
            return cleaned

        if start < timezone.localdate():
            raise forms.ValidationError("The start date can't be in the past.")
        if Booking.objects.filter(
            item=self.item,
            status=Booking.Status.APPROVED,
            start_date__lte=end,
            end_date__gte=start,
        ).exists():
            raise forms.ValidationError(
                'An approved booking already covers some of those dates. '
                'Cancel that booking first.'
            )
        return cleaned


class ConditionPhotoForm(forms.ModelForm):
    class Meta:
        model = ConditionPhoto
        fields = ('image',)


class DisputeForm(forms.Form):
    reason = forms.CharField(
        max_length=500,
        widget=forms.Textarea(attrs={
            'rows': 2,
            'placeholder': 'Briefly describe the issue (up to 500 characters).',
        }),
    )


class BookingReviewForm(forms.Form):
    rating = forms.ChoiceField(
        choices=[(n, f'{n} star' + ('s' if n != 1 else '')) for n in range(5, 0, -1)],
    )
    comment = forms.CharField(
        required=False, max_length=1000,
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Share a helpful note (optional).'}),
    )


class BookingCancelForm(forms.Form):
    reason = forms.CharField(
        required=False, max_length=500,
        widget=forms.Textarea(attrs={
            'rows': 2,
            'placeholder': 'Reason for cancellation (optional).',
        }),
    )
