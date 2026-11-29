import io

import qrcode
import qrcode.image.svg


def qr_svg(payload: str, box_size: int = 8) -> str:
    """Render a QR code as an inline SVG string.

    The payload is the opaque random verification code only: no name, email,
    booking price or other personal data is encoded in the image.
    """
    code = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=box_size,
        border=2,
    )
    code.add_data(payload)
    code.make(fit=True)
    image = code.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buffer = io.BytesIO()
    image.save(buffer)
    return buffer.getvalue().decode("utf-8")
