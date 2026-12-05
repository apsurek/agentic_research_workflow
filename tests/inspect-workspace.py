"""Run with python3 tests/inspect-workspace.py."""
import contextlib
import io
from pathlib import Path
import runpy
import unittest

module = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                            "workflow_tools/manage-workspace/scripts/inspect_workspace.py"))


class Inspection(unittest.TestCase):
    def test_classifications(self):
        for old, local, new, expected in [
            (b'a', b'a', b'a', 'current'),
            (b'a', b'a', b'b', 'upstream update'),
            (b'a', b'b', b'a', 'local customization only'),
            (b'a', b'b', b'b', 'already at proposed state'),
            (None, None, b'b', 'upstream addition'),
            (b'a', None, b'a', 'local deletion'),
            (b'a', None, b'b', 'conflict (addition or deletion)'),
            (b'a', b'a', None, 'upstream removal'),
            (None, b'a', b'b', 'conflict (addition or deletion)'),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(module['classify'](old, local, new), expected)

    def test_preview(self):
        old = b'first\n2\n3\n4\nlast\n'
        local = old.replace(b'first', b'local')
        for proposed, known, expected in [
            (old.replace(b'last', b'release'), True, 'local\n2\n3\n4\nrelease'),
            (old.replace(b'first', b'release'), True, 'Manual reconciliation required'),
            (old, False, 'unknown provenance'),
        ]:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                module['inspect_file']('example', old, local, proposed, known)
            self.assertIn(expected, output.getvalue())


if __name__ == '__main__':
    unittest.main()
