"""Optional tray app: shows status, toggle killswitch. Uses pystray (optional)."""
from __future__ import annotations


def main() -> None:
    try:
        import pystray  # type: ignore
        from PIL import Image, ImageDraw  # type: ignore
    except ImportError:
        print("Install pystray + pillow for tray UI: pip install pystray pillow")
        return
    from .config import load_config
    from .security import killswitch

    load_config()
    killswitch.start()

    def _icon(color: str) -> "Image.Image":
        img = Image.new("RGB", (64, 64), color)
        d = ImageDraw.Draw(img)
        d.ellipse((8, 8, 56, 56), fill="white")
        return img

    def on_engage(icon, item):
        killswitch.engage(); icon.icon = _icon("red")

    def on_reset(icon, item):
        killswitch.reset(); icon.icon = _icon("green")

    def on_quit(icon, item):
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Engage Kill Switch", on_engage),
        pystray.MenuItem("Reset Kill Switch", on_reset),
        pystray.MenuItem("Quit", on_quit),
    )
    icon = pystray.Icon("agent-toolkit", _icon("green"), "agent-toolkit", menu)
    icon.run()


if __name__ == "__main__":
    main()
