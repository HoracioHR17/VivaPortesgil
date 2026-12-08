from django import forms


class EntrarForm(forms.Form):
    correo = forms.EmailField(label="Correo electrónico")
    password = forms.CharField(label="Contraseña", widget=forms.PasswordInput)
