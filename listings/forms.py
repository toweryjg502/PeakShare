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


def configure_equipment_fields(form):
    category = getattr(form.instance, 'category', None)
    if category and category.slug == 'skis':
        form.fields['equipment_length_cm'].label = 'Ski length (cm)'
        form.fields['equipment_length_cm'].help_text = 'Enter the ski length in centimeters.'
    elif category and category.slug == 'snowboards':
        form.fields['equipment_length_cm'].label = 'Snowboard length (cm)'
        form.fields['equipment_length_cm'].help_text = 'Enter the snowboard length in centimeters.'
    form.fields['boot_size_us'].widget.attrs['data-board-field'] = 'true'
    form.fields['ski_boot_size_mondo'].widget.attrs['data-ski-field'] = 'true'
    for name in ('rider_height_min_cm', 'rider_height_max_cm',
                 'rider_weight_min_lb', 'rider_weight_max_lb'):
        form.fields[name].widget = forms.HiddenInput()


def clean_equipment_fields(cleaned):
    category = cleaned.get('category')
    category_slug = category.slug if category else ''
    fit_fields = (
        'rider_height_min_cm', 'rider_height_max_cm',
        'rider_weight_min_lb', 'rider_weight_max_lb',
    )
    if category_slug == 'snowboards':
        estimate = estimate_snowboard_fit(cleaned.get('equipment_length_cm'))
        for name, key in zip(fit_fields, (
            'height_min_cm', 'height_max_cm', 'weight_min_lb', 'weight_max_lb',
        )):
            cleaned[name] = estimate[key] if estimate else None
        cleaned['ski_boot_size_mondo'] = None
    elif category_slug == 'skis':
        for name in fit_fields:
            cleaned[name] = None
        cleaned['boot_size_us'] = None
    else:
        for name in (*fit_fields, 'ski_boot_size_mondo', 'boot_size_us'):
            cleaned[name] = None
    return cleaned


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
    ski_boot_size_mondo = forms.DecimalField(
        required=False, min_value=15, max_value=35, decimal_places=1,
        label='Included ski boot size (Mondo Point)',
    )
    photos = MultipleImageField(
        help_text=f'Upload 1 to {Item.MAX_PHOTOS} photos (hold Ctrl or Cmd to select several). '
                  f'The first one is the cover image.',
    )

    class Meta:
        model = Item
        fields = (
            'category', 'title', 'description', 'condition', 'daily_price',
            'pickup_instructions', 'equipment_length_cm', 'boot_size_us',
            'ski_boot_size_mondo',
            'rider_height_min_cm', 'rider_height_max_cm',
            'rider_weight_min_lb', 'rider_weight_max_lb',
        )

        labels = {
            'equipment_length_cm': 'Equipment length (cm)',
        }

        help_texts = {
            'equipment_length_cm': 'Enter the length shown on the skis or snowboard.',
            'boot_size_us': 'For snowboard boots included with this board; snowboard boots use US sizing.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        configure_equipment_fields(self)

    def clean(self):
        cleaned = super().clean()
        return clean_equipment_fields(cleaned)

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
        configure_equipment_fields(self)
        # Only this listing's own photos can be removed
        self.fields['remove_photos'].queryset = self.instance.photos.all()

    def clean(self):
        cleaned = super().clean()
        cleaned = clean_equipment_fields(cleaned)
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
