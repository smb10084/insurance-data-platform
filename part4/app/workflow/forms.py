from datetime import date
from django import forms
from core.models import GeoCounty, ChronicCondition, Account, ZipCounty
from workflow.services.quoting import first_of_next_month

HOSP_CHOICES = [(1000, "$1,000 per admission"), (2000, "$2,000 per admission"), (3000, "$3,000 per admission")]
CI_CHOICES = [(0, "No critical-illness rider"), (10000, "$10,000 lump sum"), (20000, "$20,000 lump sum"), (30000, "$30,000 lump sum"), (50000, "$50,000 lump sum")]


def start_dates():
    d, out = first_of_next_month(), []
    for _ in range(4):
        out.append((d.isoformat(), d.strftime("%B 1, %Y")))
        d = first_of_next_month(d)
    return out


class QuoteForm(forms.Form):
    first_name = forms.CharField(max_length=40)
    last_name = forms.CharField(max_length=40)
    dob = forms.DateField(label="Date of birth", widget=forms.DateInput(attrs={"type": "date"}))
    email = forms.EmailField(required=False)
    county = forms.ModelChoiceField(GeoCounty.objects.order_by("state_code", "county_name"), label="County of residence",
                                    help_text="Pricing uses public health statistics for this county.")
    coverage_start = forms.ChoiceField(choices=[], label="Coverage start")
    hosp_benefit = forms.TypedChoiceField(choices=HOSP_CHOICES, coerce=int, label="Hospital benefit")
    ci_amount = forms.TypedChoiceField(choices=CI_CHOICES, coerce=int, label="Critical-illness rider")
    tobacco = forms.BooleanField(required=False, label="Used tobacco in the last 12 months (rider rating only)")
    account = forms.ModelChoiceField(Account.objects.filter(activity_status="ACTIVE").order_by("account_name"), required=False,
                                     label="Employer account (worksite enrollment)")

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["coverage_start"].choices = start_dates()

    def clean_coverage_start(self):
        return date.fromisoformat(self.cleaned_data["coverage_start"])


class ApplicationForm(forms.Form):
    zip_code = forms.ChoiceField(label="Residence ZIP code")
    conditions = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple,
                                           label="In the last 5 years, have you been diagnosed with or treated for any of these?")
    none_apply = forms.BooleanField(required=False, label="None of these apply to me")
    tobacco = forms.BooleanField(required=False, label="I used tobacco in the last 12 months")
    consent = forms.BooleanField(required=False, label="I authorize the insurer to collect and use my health history, including physician records, "
                                                        "for underwriting this application (HIPAA authorization).")
    evidence = forms.FileField(required=False, label="Attending physician statement (optional, .txt)")
    signed_name = forms.CharField(max_length=80, label="Signature: type your full name")
    attest = forms.BooleanField(label="I confirm the answers are true and complete. I understand that the insurer will check them against "
                                      "medical records and that a false answer can void the policy.")

    def __init__(self, *a, county=None, **k):
        super().__init__(*a, **k)
        self.fields["conditions"].choices = list(ChronicCondition.objects.values_list("condition_code", "condition_name"))
        zips = ZipCounty.objects.filter(county=county).select_related("zip").order_by("zip_id")
        self.fields["zip_code"].choices = [(z.zip_id, f"{z.zip_id} {z.zip.primary_city}") for z in zips]

    def clean(self):
        c = super().clean()
        if not c.get("conditions") and not c.get("none_apply"):
            raise forms.ValidationError("Tick the conditions that apply, or tick 'None of these apply to me'.")
        if c.get("conditions") and c.get("none_apply"):
            raise forms.ValidationError("You ticked conditions and also 'None of these apply'.")
        f = c.get("evidence")
        if f and (f.size > 200_000 or not f.name.lower().endswith(".txt")):
            raise forms.ValidationError("Evidence must be a .txt file under 200 KB.")
        return c


class DecisionForm(forms.Form):
    decision = forms.ChoiceField(choices=[("APPROVE", "Approve as applied"), ("APPROVE_EXCL", "Approve with condition exclusions"), ("DECLINE", "Decline")],
                                 widget=forms.RadioSelect)
    exclusions = forms.MultipleChoiceField(required=False, widget=forms.CheckboxSelectMultiple, label="Exclude claims arising from")
    note = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), label="Decision note (kept in the audit trail)")

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["exclusions"].choices = list(ChronicCondition.objects.values_list("condition_code", "condition_name"))


class SignForm(forms.Form):
    typed_name = forms.CharField(max_length=80, label="Type your full name to sign")
    agree = forms.BooleanField(label="I have read the binder and accept its terms.")


class PayForm(forms.Form):
    method = forms.ChoiceField(choices=[("CARD", "Card"), ("ACH", "Bank account (ACH)")], widget=forms.RadioSelect, initial="CARD")
    number = forms.CharField(max_length=23, label="Card or account number",
                             help_text="Test card 4242 4242 4242 4242 is approved; a number ending 0002 is declined. Only a token and the last 4 digits are stored.")


class ApproveForm(forms.Form):
    effective_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}), label="Effective date (first of a month)")
    note = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}), label="Review note")
    action = forms.ChoiceField(choices=[("approve", "Approve"), ("reject", "Reject")], widget=forms.HiddenInput)
