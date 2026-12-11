import unittest
from pathlib import Path


class TestCalendarComponent(unittest.TestCase):
    def test_each_rendered_script_gets_a_fresh_scope(self):
        component = Path(__file__).with_name(
            "week_calendar_component"
        ).joinpath("index.html").read_text(encoding="utf-8")

        self.assertIn("script.textContent = `(() => {", component)
        self.assertIn("${oldScript.textContent}", component)
        self.assertIn("})();`;", component)


if __name__ == "__main__":
    unittest.main()
