"""B728 (owner 31 Dec 09:10 "बड़ा करने वाला जो बटन है वो बहुत छोटा है"): one arrow for everything that opens and shuts, big enough to see and to press.

opened: True = open (up), False = shut (down), None = goes to another page (right). The whole row stays pressable as before; the arrow only shows it."""


def mark(ft, opened, color, size=26):
    I = ft.Icons
    return ft.Icon(I.CHEVRON_RIGHT if opened is None else I.KEYBOARD_ARROW_UP if opened else I.KEYBOARD_ARROW_DOWN, color=color, size=size)


def button(ft, opened, color, fill, small=False):
    """The arrow in its own little frame, for a bar that opens a part of the page; small = for the rows of Home."""
    return ft.Container(content=mark(ft, opened, color, 24 if small else 28), width=30 if small else 38, height=26 if small else 30, alignment=ft.alignment.center, bgcolor=fill, border=ft.border.all(1, color), border_radius=8)
