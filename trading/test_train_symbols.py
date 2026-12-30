from django.test import SimpleTestCase

from .management.commands.train_models import is_fx_or_metal


class SymbolFilterTests(SimpleTestCase):
    def test_keeps_forex_and_metals_only(self):
        for pair in (("EUR", "USD"), ("XAU", "USD"), ("AUD", "JPY"), ("XAG", "EUR")):
            self.assertTrue(is_fx_or_metal(*pair), pair)
        for pair in (("BTC", "USD"), ("USD", "USD")):
            self.assertFalse(is_fx_or_metal(*pair), pair)
