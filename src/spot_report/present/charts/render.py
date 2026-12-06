"""Turn a matplotlib figure into SVG text, identical for identical input.

:func:`render_svg` creates a ``Figure`` (no ``pyplot``), lets a drawing function fill
it, and saves it as SVG inside ``rc_context``. There is no file I/O: the result is a
string. ``svg_data_uri`` wraps it for an ``<img src>`` in a template (the stylesheet
sizes ``figure.fig img`` to the width of the figure box).
"""

from __future__ import annotations

import base64
import io
from collections.abc import Callable

from matplotlib import rc_context
from matplotlib.figure import Figure

from spot_report.present.charts.style import ChartStyle

__all__ = ["render_svg", "svg_data_uri"]

#: Space around the plot area and between plot elements, in inches (constrained layout).
LAYOUT_PAD_IN = 0.06


def render_svg(
    style: ChartStyle, height_in: float, draw: Callable[[Figure], None]
) -> str:
    """Draw one chart of the style's width and ``height_in`` inches and return its SVG.

    ``draw`` receives the empty figure (constrained layout, paper background). The same
    drawing gives the same text, byte for byte: fixed hash salt, text as outlines, no
    date, a fixed creator.
    """
    with rc_context(style.rc_params()):
        figure = Figure(figsize=(style.width_in, height_in), layout="constrained")
        figure.get_layout_engine().set(
            w_pad=LAYOUT_PAD_IN, h_pad=LAYOUT_PAD_IN, wspace=0.02, hspace=0.02
        )
        draw(figure)
        buffer = io.BytesIO()
        figure.savefig(buffer, format="svg", metadata=dict(style.metadata))
    return buffer.getvalue().decode("utf-8")


def svg_data_uri(svg: str) -> str:
    """The SVG text as a ``data:`` URI for an ``<img>`` element."""
    payload = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{payload}"
