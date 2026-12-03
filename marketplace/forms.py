from decimal import Decimal
from django import forms
from accounts.forms import StyledFormMixin
from .category_data import PRODUCE_CATEGORIES
from .models import Category, Complaint, Inquiry, Order, ProduceListing


class ProduceListingForm(StyledFormMixin, forms.ModelForm):
    harvest_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}),
    )

    class Meta:
        model = ProduceListing
        fields = [
            'category',
            'title',
            'description',
            'price_per_unit',
            'unit',
            'available_quantity',
            'min_order_quantity',
            'quality_grade',
            'harvest_date',
            'location',
            'image',
            'status',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        category_field = self.fields['category']
        category_field.required = True
        category_field.widget.attrs['required'] = True

        available_categories = []
        for name, _icon in PRODUCE_CATEGORIES:
            category = Category.objects.filter(name__iexact=name, is_active=True).first()
            if category is not None:
                available_categories.append((name, category))

        category_ids = [category.pk for _, category in available_categories]
        category_field.queryset = Category.objects.filter(pk__in=category_ids)
        category_field.choices = [
            ('', 'Select a category'),
            *[(category.pk, name) for name, category in available_categories],
        ]

        self.legacy_category_name = None
        if self.instance.pk and self.instance.category_id not in category_ids:
            self.legacy_category_name = self.instance.category.name

        self._apply_widget_classes()
        self.fields['title'].widget.attrs['placeholder'] = 'e.g. Organic Sharbati Wheat / Fresh Nashik Onions'
        self.fields['description'].widget.attrs['placeholder'] = 'Describe freshness, farming practice, packaging, and pickup/delivery notes...'
        self.fields['description'].widget.attrs['rows'] = 4
        self.fields['location'].widget.attrs['placeholder'] = 'e.g. Nashik, Maharashtra'
        self.fields['image'].widget.attrs['class'] = 'kc-input kc-file-input'
        # Farmers should not manually mark their own listing as flagged
        self.fields['status'].choices = [
            choice for choice in ProduceListing.Status.choices
            if choice[0] != ProduceListing.Status.FLAGGED
        ]


class OrderCreateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Order
        fields = ['quantity', 'delivery_address', 'notes']

    def __init__(self, *args, listing=None, **kwargs):
        self.listing = listing
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
        self.fields['quantity'].widget.attrs.update({
            'step': '0.5',
            'min': str(listing.min_order_quantity if listing else '1'),
        })
        self.fields['delivery_address'].widget.attrs['placeholder'] = 'Full delivery address with pincode & landmark'
        self.fields['notes'].widget.attrs.update({
            'rows': 2,
            'placeholder': 'Optional packaging or delivery timing instructions...',
        })

    def clean_quantity(self):
        qty = self.cleaned_data['quantity']
        if self.listing:
            if qty < self.listing.min_order_quantity:
                raise forms.ValidationError(
                    f'Minimum order quantity is {self.listing.min_order_quantity} {self.listing.unit}.'
                )
            if qty > self.listing.available_quantity:
                raise forms.ValidationError(
                    f'Only {self.listing.available_quantity} {self.listing.unit} currently available.'
                )
        elif qty <= Decimal('0'):
            raise forms.ValidationError('Quantity must be greater than zero.')
        return qty


class InquiryCreateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ['subject', 'message']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
        self.fields['subject'].widget.attrs['placeholder'] = 'e.g. Bulk rate for 500 kg delivery?'
        self.fields['message'].widget.attrs.update({
            'rows': 3,
            'placeholder': 'Ask about harvest freshness, bulk discount, transport, or sample availability...',
        })


class InquiryReplyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Inquiry
        fields = ['farmer_reply']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
        self.fields['farmer_reply'].required = True
        self.fields['farmer_reply'].widget.attrs.update({
            'rows': 2,
            'placeholder': 'Write your reply to the buyer...',
        })


class ComplaintCreateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ['related_order', 'category', 'priority', 'subject', 'description']

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            if user.is_farmer:
                self.fields['related_order'].queryset = Order.objects.filter(farmer=user)
            elif user.is_buyer:
                self.fields['related_order'].queryset = Order.objects.filter(buyer=user)
        self.fields['related_order'].required = False
        self.fields['related_order'].empty_label = 'General / Not linked to a specific order'
        self._apply_widget_classes()
        self.fields['subject'].widget.attrs['placeholder'] = 'Brief summary of your issue'
        self.fields['description'].widget.attrs.update({
            'rows': 3,
            'placeholder': 'Share clear details so the Kisan Connect Admin team can resolve this quickly...',
        })


class CategoryForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'icon', 'description', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
        self.fields['name'].widget.attrs['placeholder'] = 'e.g. Organic Vegetables'
        self.fields['icon'].widget.attrs['placeholder'] = 'e.g. 🥬'
        self.fields['description'].widget.attrs.update({
            'rows': 2,
            'placeholder': 'Short description of crops in this category...',
        })


class ComplaintResolutionForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Complaint
        fields = ['status', 'admin_notes']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_classes()
        self.fields['admin_notes'].widget.attrs.update({
            'rows': 2,
            'placeholder': 'Add resolution note or action taken...',
        })
