import unittest
from ui.overlay import (
    get_system_monitors,
    calculate_corner_position,
    resolve_non_overlapping_position,
)


def _rects_overlap(r1, r2) -> bool:
    x1, y1, w1, h1 = r1
    x2, y2, w2, h2 = r2
    return not (x1 + w1 <= x2 or x2 + w2 <= x1 or y1 + h1 <= y2 or y2 + h2 <= y1)


class TestOverlay(unittest.TestCase):

    def test_get_system_monitors(self):
        monitors = get_system_monitors()
        self.assertIsInstance(monitors, list)
        self.assertGreater(len(monitors), 0)
        first = monitors[0]
        self.assertTrue(first["is_primary"])
        self.assertIn("width", first)
        self.assertIn("height", first)
        self.assertIn("left", first)
        self.assertIn("top", first)

    def test_calculate_corner_position_default(self):
        x, y = calculate_corner_position(monitor_index=0, width=380, height=195, corner="top_right")
        monitors = get_system_monitors()
        prim = monitors[0]
        expected_x = prim["left"] + prim["width"] - 380 - 24
        expected_y = prim["top"] + 32
        self.assertEqual(x, expected_x)
        self.assertEqual(y, expected_y)

    def test_calculate_corner_position_custom_coords(self):
        custom = (123, 456)
        x, y = calculate_corner_position(monitor_index=0, width=380, height=195, custom_coords=custom)
        self.assertEqual((x, y), custom)

    def test_calculate_corner_positions_all_corners(self):
        monitors = get_system_monitors()
        m = monitors[0]
        corners = ["top_left", "top_right", "bottom_left", "bottom_right"]
        for c in corners:
            x, y = calculate_corner_position(monitor_index=0, width=300, height=150, corner=c)
            self.assertIsInstance(x, int)
            self.assertIsInstance(y, int)

    def test_recursive_overlay_swap_never_overlaps(self):
        """Simula 6 reemplazos alternados sin cerrar el popup hermano; nunca deben solaparse."""
        modes = [
            ("top_right", None, 432, 260, 392, 204),
            ("bottom_right", None, 432, 260, 392, 204),
            # Simulación de escalado DPI 125% con coordenadas personalizadas
            ("top_right", (1200, 100), 540, 325, 490, 255),
        ]

        for corner, custom, hw, hh, sw, sh in modes:
            high_rect = None
            sens_rect = None
            for step in range(6):
                if step % 2 == 0:
                    # Reemplazar Highscore mientras Sens (si existe) sigue abierto
                    hx, hy = resolve_non_overlapping_position(
                        monitor_index=0,
                        width=hw,
                        height=hh,
                        corner=corner,
                        custom_coords=custom,
                        occupied_rect=sens_rect,
                    )
                    high_rect = (hx, hy, hw, hh)
                    if sens_rect is not None:
                        self.assertFalse(
                            _rects_overlap(high_rect, sens_rect),
                            f"Highscore overlapped Sens at step {step} ({corner}): {high_rect} vs {sens_rect}",
                        )
                else:
                    # Reemplazar Sens mientras Highscore sigue abierto
                    sx, sy = resolve_non_overlapping_position(
                        monitor_index=0,
                        width=sw,
                        height=sh,
                        corner=corner,
                        custom_coords=custom,
                        occupied_rect=high_rect,
                    )
                    sens_rect = (sx, sy, sw, sh)
                    self.assertFalse(
                        _rects_overlap(high_rect, sens_rect),
                        f"Sens overlapped Highscore at step {step} ({corner}): {high_rect} vs {sens_rect}",
                    )


if __name__ == "__main__":
    unittest.main()
