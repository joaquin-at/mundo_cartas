from django import forms


class RegistrarDevolucionForm(forms.Form):
    referencia = forms.CharField(
        max_length=100,
        label="Comprobante de devolución",
        widget=forms.TextInput(attrs={"class": "torneo-input", "autocomplete": "off"}),
        help_text=(
            "Escribe el código o referencia de la devolución "
            "ya realizada en Transbank."
        ),
    )

    confirmar = forms.BooleanField(
        label="Confirmo que ya realicé la devolución completa en Transbank.",
        required=True,
    )

    def clean_referencia(self):
        return self.cleaned_data["referencia"].strip()