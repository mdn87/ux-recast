"""Shared browser fixture for the offline toolkit tests."""
import os

import pytest


@pytest.fixture(scope="module")
def browser():
    required = os.environ.get("UX_RECAST_BROWSER_TESTS") == "1"
    if required:
        import playwright.sync_api as pw
    else:
        pw = pytest.importorskip("playwright.sync_api")

    with pw.sync_playwright() as driver:
        try:
            instance = driver.chromium.launch()
        except pw.Error as error:
            if required or "Executable doesn't exist" not in str(error):
                raise
            pytest.skip("needs Playwright Chromium")
        try:
            yield instance
        finally:
            instance.close()
