import customtkinter as ctk

from patcher.ui.widgets import CheckList, ScrollArea, tinted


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


def test_check_list_shows_its_scrollbar_only_when_needed_and_keeps_its_right_margin(tk_root):
    tk_root.geometry("300x200")
    tk_root.deiconify()
    check_list = CheckList(tk_root)
    check_list.pack(fill="both", expand=True)
    canvas = check_list._parent_canvas

    ctk.CTkFrame(check_list, height=50).pack()
    tk_root.update()
    right_margin = check_list._parent_frame.winfo_width() - canvas.winfo_x() - canvas.winfo_width()
    short = (check_list._scrollbar.winfo_manager(), right_margin == canvas.winfo_x() > 0)

    ctk.CTkFrame(check_list, height=600).pack()
    tk_root.update()
    tall = check_list._scrollbar.winfo_manager()

    assert (short, tall) == (("", True), "grid")
