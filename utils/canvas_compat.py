"""Compatibility bridge for the drawable-canvas Streamlit component."""

from __future__ import annotations


def install_canvas_image_compatibility() -> None:
    """Restore the image URL helper expected by drawable-canvas 0.9.x."""
    from streamlit.elements import image as streamlit_image

    if hasattr(streamlit_image, "image_to_url"):
        return

    from streamlit.elements.lib.image_utils import (
        AtomicImage,
        Channels,
        ImageFormatOrAuto,
        image_to_url,
    )
    from streamlit.elements.lib.layout_utils import Width, create_layout_config

    def compatible_image_to_url(
        image: AtomicImage,
        width: Width,
        clamp: bool,
        channels: Channels,
        output_format: ImageFormatOrAuto,
        image_id: str,
    ) -> str:
        return image_to_url(
            image,
            create_layout_config(width=width),
            clamp,
            channels,
            output_format,
            image_id,
        )

    setattr(streamlit_image, "image_to_url", compatible_image_to_url)
