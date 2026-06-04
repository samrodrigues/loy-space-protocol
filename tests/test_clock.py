import unittest
from datetime import datetime

from loy_space_ble.clock import (
    CANVAS_SIZE,
    GLYPH_HEIGHT,
    render,
    render_time,
    text_width,
)


class FontTest(unittest.TestCase):
    def test_text_width_includes_gaps(self) -> None:
        # "12" at scale 1 = two 3-wide glyphs + one 1-cell gap = 7.
        self.assertEqual(text_width("12", 1), 7)
        self.assertEqual(text_width("1", 1), 3)

    def test_render_single_glyph_pixels(self) -> None:
        # "1" glyph at scale 1, origin (0,0): lit cells per GLYPHS["1"].
        pixels = render("1", 1, 0, 0, (255, 255, 255))
        expected = {(1, 0), (0, 1), (1, 1), (1, 2), (1, 3), (0, 4), (1, 4), (2, 4)}
        self.assertEqual(set(pixels), expected)
        self.assertTrue(all(c == (255, 255, 255) for c in pixels.values()))

    def test_scale_multiplies_pixels(self) -> None:
        one_at_1 = render("8", 1, 0, 0, (1, 2, 3))
        one_at_2 = render("8", 2, 0, 0, (1, 2, 3))
        self.assertEqual(len(one_at_2), len(one_at_1) * 4)


class RenderTimeTest(unittest.TestCase):
    def test_centered_within_canvas(self) -> None:
        pixels = render_time(
            datetime(2026, 6, 1, 9, 5),
            scale=3,
            color=(255, 255, 255),
            twelve_hour=False,
            seconds=False,
        )
        xs = [x for x, _ in pixels]
        ys = [y for _, y in pixels]
        self.assertGreaterEqual(min(xs), 0)
        self.assertLess(max(xs), CANVAS_SIZE)
        self.assertGreaterEqual(min(ys), 0)
        self.assertLess(max(ys), CANVAS_SIZE)
        # roughly vertically centered
        self.assertEqual(min(ys), (CANVAS_SIZE - GLYPH_HEIGHT * 3) // 2)

    def test_twelve_hour_conversion(self) -> None:
        # 13:00 -> "01:00" in 12h mode; the leading digits differ from 24h.
        twelve = render_time(datetime(2026, 6, 1, 13, 0), scale=2, color=(255, 255, 255), twelve_hour=True, seconds=False)
        twenty4 = render_time(datetime(2026, 6, 1, 13, 0), scale=2, color=(255, 255, 255), twelve_hour=False, seconds=False)
        self.assertNotEqual(set(twelve), set(twenty4))

    def test_seconds_widens_output(self) -> None:
        base = render_time(datetime(2026, 6, 1, 9, 5, 7), scale=2, color=(255, 255, 255), twelve_hour=False, seconds=False)
        with_secs = render_time(datetime(2026, 6, 1, 9, 5, 7), scale=2, color=(255, 255, 255), twelve_hour=False, seconds=True)
        base_w = max(x for x, _ in base) - min(x for x, _ in base)
        secs_w = max(x for x, _ in with_secs) - min(x for x, _ in with_secs)
        self.assertGreater(secs_w, base_w)


if __name__ == "__main__":
    unittest.main()
