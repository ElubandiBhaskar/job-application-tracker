"""
The front end keeps its own copy of the choice lists (labels for badges and dropdowns).
This test makes sure the copy can't drift away from the models.
"""
import re
from pathlib import Path

from django.test import SimpleTestCase

from tracker.models import Interview, JobApplication

FORMAT_JS = Path(__file__).resolve().parents[2] / "web" / "static" / "js" / "lib" / "format.js"


def js_list(name):
    source = FORMAT_JS.read_text()
    block = re.search(rf"export const {name} = \[(.*?)\n\];", source, re.S).group(1)
    return re.findall(r"value: '([^']+)', label: '([^']+)'", block)


class FrontendConstantsTests(SimpleTestCase):
    def check(self, js_name, choices):
        self.assertEqual(js_list(js_name), [(str(v), str(label)) for v, label in choices], js_name)

    def test_statuses(self):
        self.check("STATUSES", JobApplication.Status.choices)

    def test_work_modes(self):
        self.check("WORK_MODES", JobApplication.WorkMode.choices)

    def test_interview_kinds(self):
        self.check("INTERVIEW_KINDS", Interview.Kind.choices)

    def test_interview_statuses(self):
        self.check("INTERVIEW_STATUSES", Interview.Status.choices)
