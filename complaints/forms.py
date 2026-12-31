from django import forms
from .models import Complaint

# Form for registering customer complaints
class ComplaintForm(forms.ModelForm):

    class Meta:

        # Connect form with Complaint model
        model = Complaint

        # Only these fields will be entered by the customer
        fields = ['description', 'image']

        # Customize the appearance of input fields
        widgets = {
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Describe your problem in detail...'
            }),

            'image': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*'
            }),
        }

    # Validate uploaded image size
    def clean_image(self):

        image = self.cleaned_data.get('image')

        # Restrict image size to 2 MB
        if image and image.size > 2 * 1024 * 1024:
            raise forms.ValidationError(
                "Image size must be less than or equal to 2 MB."
            )

        return image