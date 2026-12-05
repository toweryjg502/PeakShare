from django import forms
from django.utils.html import format_html

from .models import Item, ItemPhoto
from .fit import estimate_snowboard_fit

MAX_PHOTO_MB = 5


def validate_photo_sizes(photos):
    for photo in photos:
        if photo.size > MAX_PHOTO_MB * 1024 * 1024:
            raise forms.ValidationError(
                f'Each photo must be under {MAX_PHOTO_MB} MB.'
            )


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    """An image field that accepts several files and returns a list."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault('widget', MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_clean = super().clean
        if isinstance(data, (list, tuple)):
            if not data:
                # Nothing uploaded: let the normal "required" check fire
                return single_clean(None, initial)
            return [single_clean(d, initial) for d in data]
        return [single_clean(data, initial)]


class ItemForm(forms.ModelForm):
    equipment_length_cm = forms.IntegerField(
        required=False, min_value=80, max_value=220,
        label='Equipment length (cm)',
    )
    boot_size_us = forms.DecimalField(
        required=False, min_value=1, max_value=20, decimal_places=1,
        label='Included snowboard boot size (US)',
    )
    ski_waist_width_mm = forms.IntegerField(
        required=False, min_value=40, max_value=150, label='Ski waist width (mm)',
    )
    ski_boot_size_mondo = forms.DecimalField(
        required=False, min_value=15, max_value=35, decimal_places=1,
        label='Included ski boot size (Mondo Point)',
    )
    ski_boot_sole_length_mm = forms.IntegerField(
        required=False, min_value=180, max_value=400,
        label='Ski boot sole length (mm)',
    )
    ski_binding_din_min = forms.DecimalField(
        required=False, min_value=0.5, max_value=20, decimal_places=1,
        label='Binding DIN range minimum',
    )
    ski_binding_din_max = forms.DecimalField(
        required=False, min_value=0.5, max_value=20, decimal_places=1,
        label='Binding DIN range maximum',
    )
    photos = MultipleImageField(
        help_text=f'Upload 1 to {Item.MAX_PHOTOS} photos (hold Ctrl or Cmd to select several). '
                  f'The first one is the cover image.',
    )

    class Meta:
        model = Item
        fields = (
            'category', 'title', 'description', 'daily_price',
            'condition', 'pickup_instructions', 'equipment_length_cm', 'boot_size_us',
            'ski_waist_width_mm', 'ski_boot_size_mondo', 'ski_boot_sole_length_mm',
            'ski_binding_din_min', 'ski_binding_din_max',
            'rider_height_min_cm', 'rider_height_max_cm',
            'rider_weight_min_lb', 'rider_weight_max_lb',
        )

        labels = {
            'equipment_length_cm': 'Equipment length (cm)',
            'rider_height_min_cm': 'Recommended skier height minimum (cm)',
            'rider_height_max_cm': 'Recommended skier height maximum (cm)',
            'rider_weight_min_lb': 'Recommended skier weight minimum (lb)',
            'rider_weight_max_lb': 'Recommended skier weight maximum (lb)',
        }

        help_texts = {
            'equipment_length_cm': 'Enter the length shown on the skis or snowboard.',
            'boot_size_us': 'For snowboard boots included with this board; snowboard boots use US sizing.',
            'rider_height_min_cm': 'Optional lender-provided guidance. Check the exact ski maker chart; this is not a fit guarantee.',
            'rider_height_max_cm': 'Optional lender-provided guidance. Check the exact ski maker chart; this is not a fit guarantee.',
            'rider_weight_min_lb': 'Optional lender-provided guidance. Binding setup must be checked by a qualified ski technician.',
            'rider_weight_max_lb': 'Optional lender-provided guidance. Binding setup must be checked by a qualified ski technician.',
            'ski_boot_sole_length_mm': 'Only if bindings are included. This is printed on many ski boots and is not the same as Mondo Point size.',
            'ski_binding_din_min': 'Optional range printed on the binding. Do not enter a renter-specific setting.',
            'ski_binding_din_max': 'Optional range printed on the binding. A qualified technician must set bindings for each skier.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        category = getattr(self.instance, 'category', None)
        if category and category.slug == 'skis':
            self.fields['equipment_length_cm'].label = 'Ski length (cm)'
        elif category and category.slug == 'snowboards':
            self.fields['equipment_length_cm'].label = 'Snowboard length (cm)'
        for name in ('boot_size_us',):
            self.fields[name].widget.attrs['data-board-field'] = 'true'
        for name in ('ski_waist_width_mm', 'ski_boot_size_mondo', 'ski_boot_sole_length_mm',
                     'ski_binding_din_min', 'ski_binding_din_max'):
            self.fields[name].widget.attrs['data-ski-field'] = 'true'
        for name in ('rider_height_min_cm', 'rider_height_max_cm',
                     'rider_weight_min_lb', 'rider_weight_max_lb'):
            self.fields[name].widget.attrs['data-ski-fit-field'] = 'true'

    def clean(self):
        cleaned = super().clean()
        category = cleaned.get('category')
        category_slug = category.slug if category else ''
        if category_slug == 'snowboards':
            estimate = estimate_snowboard_fit(cleaned.get('equipment_length_cm'))
            if estimate:
                cleaned['rider_height_min_cm'] = estimate['height_min_cm']
                cleaned['rider_height_max_cm'] = estimate['height_max_cm']
                cleaned['rider_weight_min_lb'] = estimate['weight_min_lb']
                cleaned['rider_weight_max_lb'] = estimate['weight_max_lb']
            else:
                for name in ('rider_height_min_cm', 'rider_height_max_cm',
                             'rider_weight_min_lb', 'rider_weight_max_lb'):
                    cleaned[name] = None
            for name in ('ski_waist_width_mm', 'ski_boot_size_mondo', 'ski_boot_sole_length_mm',
                         'ski_binding_din_min', 'ski_binding_din_max'):
                cleaned[name] = None
        elif category_slug == 'skis':
            for name in ('rider_height_min_cm', 'rider_height_max_cm',
                         'rider_weight_min_lb', 'rider_weight_max_lb'):
                cleaned[name] = cleaned.get(name)
            cleaned['boot_size_us'] = None
        else:
            for name in ('rider_height_min_cm', 'rider_height_max_cm',
                         'rider_weight_min_lb', 'rider_weight_max_lb', 'ski_waist_width_mm',
                         'ski_boot_size_mondo', 'ski_boot_sole_length_mm',
                         'ski_binding_din_min', 'ski_binding_din_max', 'boot_size_us'):
                cleaned[name] = None

        din_min = cleaned.get('ski_binding_din_min')
        din_max = cleaned.get('ski_binding_din_max')
        if din_min and din_max and din_min > din_max:
            self.add_error('ski_binding_din_max', 'Maximum binding DIN range must be at least the minimum.')
        return cleaned

    def clean_photos(self):
        photos = self.cleaned_data['photos']
        if len(photos) > Item.MAX_PHOTOS:
            raise forms.ValidationError(
                f'You can upload at most {Item.MAX_PHOTOS} photos.'
            )
        validate_photo_sizes(photos)
        return photos


class PhotoChoiceField(forms.ModelMultipleChoiceField):
    """Shows each existing photo as a thumbnail next to its checkbox."""

    def label_from_instance(self, photo):
        return format_html('<img src="{}" alt="" width="100">', photo.image.url)


class ItemEditForm(forms.ModelForm):
    new_photos = MultipleImageField(
        required=False,
        label='Add photos',
        help_text=f'A listing can have {Item.MAX_PHOTOS} photos in total.',
    )
    remove_photos = PhotoChoiceField(
        queryset=ItemPhoto.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Remove photos',
    )

    class Meta(ItemForm.Meta):
        pass

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only this listing's own photos can be removed
        self.fields['remove_photos'].queryset = self.instance.photos.all()

    def clean(self):
        cleaned = super().clean()
        if 'new_photos' in cleaned and 'remove_photos' in cleaned:
            remaining = (
                self.instance.photos.count()
                - len(cleaned['remove_photos'])
                + len(cleaned['new_photos'])
            )
            if remaining < 1:
                raise forms.ValidationError('A listing needs at least one photo.')
            if remaining > Item.MAX_PHOTOS:
                raise forms.ValidationError(
                    f'A listing can have at most {Item.MAX_PHOTOS} photos. '
                    f'Remove some or upload fewer.'
                )
        return cleaned

    def clean_new_photos(self):
        photos = self.cleaned_data.get('new_photos') or []
        validate_photo_sizes(photos)
        return photos
