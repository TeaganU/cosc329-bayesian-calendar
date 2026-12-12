import unittest
from pathlib import Path

COMPONENT_FILE = (
    Path(__file__).resolve().parents[1]
    / "week_calendar_component"
    / "index.html"
)


class TestCalendarComponent(unittest.TestCase):
    def test_each_rendered_script_gets_a_fresh_scope(self):
        component = COMPONENT_FILE.read_text(encoding="utf-8")

        self.assertIn("script.textContent = `(() => {", component)
        self.assertIn("${oldScript.textContent}", component)
        self.assertIn("})();`;", component)

    def test_component_returns_typed_calendar_actions(self):
        component = COMPONENT_FILE.read_text(encoding="utf-8")

        self.assertIn('type: "study_start"', component)
        self.assertIn('type: "calendar_event"', component)


if __name__ == "__main__":
    unittest.main()
