"""Recycled GTK rows for the current directory."""

from gi.repository import GLib, Gtk

from .archive import preview_kind
from .widgets import box, ellipsized


class DirectoryView:
    def __init__(self, open_entry):
        self.entries = []
        self.names = Gtk.StringList.new([])
        self.selection = Gtk.SingleSelection.new(self.names)
        self.selection.set_autoselect(False)
        self.selection.set_can_unselect(True)
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self.setup_row)
        factory.connect("bind", self.bind_row)
        self.widget = Gtk.ListView(model=self.selection, factory=factory, single_click_activate=True)
        self.widget.connect("activate", lambda _, index: open_entry(self.entries[index]))

    @staticmethod
    def setup_row(_, item):
        row = box(False, 9)
        row.append(Gtk.Image())
        name = ellipsized("")
        name.set_hexpand(True)
        row.append(name)
        item.set_child(row)

    def bind_row(self, _, item):
        entry = self.entries[item.get_position()]
        icon = "text-x-generic-symbolic"
        if entry.is_dir:
            icon = "folder-symbolic"
        elif preview_kind(entry.path) == "image":
            icon = "image-x-generic-symbolic"
        row = item.get_child()
        row.get_first_child().set_from_icon_name(icon)
        name = item.get_item().get_string()
        row.get_last_child().set_text(name)
        row.get_last_child().set_tooltip_text(name)

    def populate(self, entries):
        self.entries = entries
        # Linux filenames can contain bytes that cannot be passed to GTK as UTF-8.
        names = [entry.path.name.encode("utf-8", "replace").decode("utf-8") for entry in entries]
        self.names.splice(0, self.names.get_n_items(), names)

    def select_path(self, path, focus=False):
        for position, entry in enumerate(self.entries):
            if entry.path != path:
                continue
            self.selection.set_selected(position)
            if focus:
                self.widget.grab_focus()
                if Gtk.get_minor_version() >= 12:
                    self.widget.scroll_to(position, Gtk.ListScrollFlags.FOCUS, None)
                else:
                    self.widget.activate_action("list.scroll-to-item", GLib.Variant("u", position))
            return True
        return False
