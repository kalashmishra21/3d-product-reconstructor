import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "capture_inference.py"
SPEC = importlib.util.spec_from_file_location("capture_inference", SCRIPT)
capture = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(capture)


def payload():
    return {"ok": True, "prediction": {
        "schema_version": 3, "model": "TripoSR",
        "vertices": [[0., 0., 0.], [1., 0., 0.], [0., 1., 1.]],
        "faces": [[0, 1, 2]],
        "vertex_colors": [[255, 0, 0, 255], [0, 255, 0, 255], [0, 0, 255, 255]],
    }}


class CaptureValidationTests(unittest.TestCase):
    def test_valid_render_geometry_contract(self):
        result = capture.validate(payload())
        self.assertEqual((result["vertices"], result["faces"], result["colors"]), (3, 1, 3))
        self.assertEqual(result["bounds_max"], [1., 1., 1.])

    def test_rejects_invalid_face_index(self):
        value = payload()
        value["prediction"]["faces"] = [[0, 1, 3]]
        with self.assertRaisesRegex(ValueError, "invalid_face_indices"):
            capture.validate(value)

    def test_rejects_nan_and_color_mismatch(self):
        value = payload()
        value["prediction"]["vertices"][0][0] = float("nan")
        with self.assertRaisesRegex(ValueError, "invalid_vertices"):
            capture.validate(value)
        value = payload()
        value["prediction"]["vertex_colors"].pop()
        with self.assertRaisesRegex(ValueError, "vertex_color_count_mismatch"):
            capture.validate(value)


if __name__ == "__main__":
    unittest.main(verbosity=2)
