import customtkinter as ctk

from patcher.ui.widgets import ScrollArea, tinted


def test_tinted_darkens_a_color_towards_black():
    assert [tinted("#FF7A00", strength) for strength in (1, 0.5, 0)] == ["#FF7A00", "#803D00", "#000000"]


def test_scroll_area_has_no_scrollbar_before_it_knows_its_height(tk_root):
    area = ScrollArea(tk_root)
    ctk.CTkFrame(area, height=600).pack()
    tk_root.update()

    assert area._scrollbar.winfo_manager() == ""


def test_scroll_area_scrolls_only_a_page_taller_than_itself(tk_root):
    tk_root.geometry("300x200")
    tk_root.deiconify()
    area = ScrollArea(tk_root)
    area.pack(fill="both", expand=True)
    short_page = ctk.CTkFrame(area, height=50)
    tall_page = ctk.CTkFrame(area, height=600)

    short_page.pack(fill="both", expand=True)
    tk_root.update()
    short = (area._scrollbar.winfo_manager(), short_page.winfo_height() >= area._parent_canvas.winfo_height())

    short_page.pack_forget()
    tall_page.pack(fill="both", expand=True)
    tk_root.update()
    area._parent_canvas.yview_moveto(1)
    tall = (area._scrollbar.winfo_manager(), area._parent_canvas.yview()[1])

    assert (short, tall) == (("", True), ("grid", 1.0))
