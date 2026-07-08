from django.test import TestCase

from accounts.models import User
from companies.models import Company


class CompanyModelTests(TestCase):
    """Rule 13 gap closure: Company.__str__()."""

    def test_str_returns_name(self):
        employer = User.objects.create_user(
            username="companystr_employer",
            email="companystr@example.com",
            password="Pass1234!",
            role=User.Role.EMPLOYER,
        )
        company = Company.objects.create(employer_profile=employer.employer_profile, name="Acme Corp")
        self.assertEqual(str(company), "Acme Corp")
