"""Responsive archive browser; directory, text and image reads run off the GTK thread."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from .archive import list_directory, preview_kind, read_text
from .widgets import box, button, clear, ellipsized, label, scroll


def load_image(path, max_width, max_height, zoom=None):
    if not path.is_file():
        raise OSError("Ścieżka nie wskazuje zwykłego pliku.")
    image_format, width, height = GdkPixbuf.Pixbuf.get_file_info(str(path))
    if image_format is None or width <= 0 or height <= 0:
        raise ValueError("Nie można rozpoznać formatu obrazu.")
    if image_format.get_name() not in ("jpeg", "png"):
        raise ValueError("Obsługiwane formaty obrazu to JPEG i PNG.")
    scale = min(max_width / width, max_height / height, 1.0) if zoom is None else zoom
    requested_width, requested_height = max(1, round(width * scale)), max(1, round(height * scale))
    if requested_width * requested_height > 32_000_000 or max(requested_width, requested_height) > 16000:
        raise ValueError("Obraz jest za duży w tej skali. Użyj dopasowania lub otwórz go w systemie.")
    if width * height > 120_000_000:
        raise ValueError("Rozdzielczość obrazu przekracza limit podglądu.")
    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), requested_width, requested_height, True)
    pixbuf = pixbuf.apply_embedded_orientation()
    return pixbuf, scale, width, height


class ArchiveView(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.window = window
        self.directory = Path.home()
        self.selected = None
        self.directory_generation = 0
        self.preview_generation = 0
        self.pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="zemos-archive")
        self.compact = None
        self.showing_preview = False
        self.zoom = None
        self.image_scale = 1.0
        self.stopped = False

        header = box(False)
        header.append(label("ARCHIWUM", "heading"))
        self.path_label = ellipsized(str(self.directory), "muted")
        self.path_label.set_hexpand(True)
        header.append(self.path_label)
        self.append(header)

        self.panes = box(False, 12)
        self.panes.set_vexpand(True)
        self.append(self.panes)
        self.directory_panel = box(spacing=8)
        self.directory_panel.add_css_class("panel")
        self.directory_panel.set_size_request(230, -1)
        self.panes.append(self.directory_panel)
        toolbar = box(False, 6)
        self.up = button("Wyżej", self.go_up, icon="go-up-symbolic")
        toolbar.append(self.up)
        toolbar.append(button("Folder…", lambda: self.window.open_chooser(True)))
        self.directory_panel.append(toolbar)
        self.folder_actions = box(False, 6)
        self.folder_actions.append(button("W systemie", lambda: self.window.open_external(self.directory)))
        self.folder_actions.append(button("Przypnij", lambda: self.window.edit_shortcut(
            target=self.directory, kind="folder", section="archive")))
        self.directory_panel.append(self.folder_actions)
        self.saved = Gtk.Expander(label="Zapisane skróty")
        self.saved_list = box(spacing=5)
        saved_scroll = scroll(self.saved_list)
        saved_scroll.set_min_content_height(100)
        saved_scroll.set_max_content_height(160)
        saved_scroll.set_propagate_natural_height(True)
        self.saved.set_child(saved_scroll)
        self.directory_panel.append(self.saved)
        self.list_status = label("", "muted", True)
        self.directory_panel.append(self.list_status)
        self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, activate_on_single_click=True)
        self.rows.connect("row-activated", self.activate_row)
        self.directory_panel.append(scroll(self.rows))

        self.preview_panel = box(spacing=10)
        self.preview_panel.add_css_class("panel")
        self.preview_panel.set_hexpand(True)
        self.panes.append(self.preview_panel)
        self.preview_header = box(False)
        self.back = button("Wróć", self.close_preview, icon="go-previous-symbolic")
        self.preview_header.append(self.back)
        self.preview_title = ellipsized("Podgląd", "subheading")
        self.preview_title.set_hexpand(True)
        self.preview_header.append(self.preview_title)
        self.preview_panel.append(self.preview_header)
        self.preview_actions = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                                           min_children_per_line=1, max_children_per_line=4,
                                           column_spacing=6, row_spacing=6)
        self.preview_panel.append(self.preview_actions)
        self.preview_body = box(spacing=8)
        self.preview_body.set_vexpand(True)
        self.preview_panel.append(self.preview_body)
        self.add_tick_callback(self.on_tick)
        self.reset_preview()
        self.navigate(self.directory)

    def on_tick(self, *_):
        compact = self.get_width() < 710
        if compact != self.compact:
            self.compact = compact
            self.update_layout()
        return GLib.SOURCE_CONTINUE

    def update_layout(self):
        self.panes.set_orientation(Gtk.Orientation.VERTICAL if self.compact else Gtk.Orientation.HORIZONTAL)
        self.directory_panel.set_hexpand(bool(self.compact))
        self.directory_panel.set_vexpand(True)
        self.directory_panel.set_visible(not self.compact or not self.showing_preview)
        self.preview_panel.set_visible(not self.compact or self.showing_preview)
        self.back.set_visible(bool(self.compact) or self.showing_preview)

    def submit(self, function, args, callback):
        if self.stopped:
            return
        future = self.pool.submit(function, *args)

        def finish(task):
            try:
                result, error = task.result(), None
            except Exception as exc:
                result, error = None, exc
            if not self.stopped:
                GLib.idle_add(callback, result, error)

        future.add_done_callback(finish)

    def navigate(self, path, select=None):
        self.directory_generation += 1
        generation = self.directory_generation
        self.directory = Path(path)
        self.path_label.set_text(str(path))
        self.path_label.set_tooltip_text(str(path))
        self.up.set_sensitive(self.directory.parent != self.directory)
        clear(self.rows)
        self.list_status.set_text("Odczyt folderu…")
        self.close_preview()

        def loaded(entries, error):
            if self.stopped or generation != self.directory_generation:
                return GLib.SOURCE_REMOVE
            if error:
                self.list_status.set_text(f"Nie można odczytać folderu: {error}")
                return GLib.SOURCE_REMOVE
            self.list_status.set_text(f"{len(entries)} pozycji")
            for entry in entries:
                row = Gtk.ListBoxRow()
                row.entry = entry
                content = box(False, 9)
                icon = ("folder-symbolic" if entry.is_dir else
                        "image-x-generic-symbolic" if preview_kind(entry.path) == "image" else
                        "text-x-generic-symbolic")
                content.append(Gtk.Image.new_from_icon_name(icon))
                content.append(ellipsized(entry.path.name))
                row.set_child(content)
                self.rows.append(row)
                if select == entry.path:
                    self.rows.select_row(row)
            return GLib.SOURCE_REMOVE

        self.submit(list_directory, (self.directory,), loaded)

    def go_up(self):
        if self.directory.parent != self.directory:
            self.navigate(self.directory.parent, self.directory)

    def activate_row(self, _, row):
        path = row.entry.path
        if row.entry.is_dir:
            self.navigate(path)
        else:
            self.preview(path)

    def open_path(self, path):
        path = Path(path)
        if path.is_dir():
            self.navigate(path)
        else:
            if path.parent != self.directory:
                self.navigate(path.parent, path)
            self.preview(path)

    def reset_preview(self):
        clear(self.preview_actions)
        clear(self.preview_body)
        self.preview_title.set_text("Podgląd")
        self.preview_body.append(label("Wybierz zdjęcie lub plik tekstowy z listy.", "muted", True))

    def close_preview(self):
        self.preview_generation += 1
        self.selected = None
        self.showing_preview = False
        self.reset_preview()
        self.update_layout()
        if selected := self.rows.get_selected_row():
            selected.grab_focus()
        return True

    def preview(self, path):
        self.preview_generation += 1
        self.selected = Path(path)
        self.showing_preview = True
        self.zoom = None
        self.update_layout()
        self.preview_title.set_text(path.name)
        self.preview_title.set_tooltip_text(str(path))
        clear(self.preview_body)
        clear(self.preview_actions)
        self.preview_actions.append(button("W systemie", lambda: self.window.open_external(path)))
        self.preview_actions.append(button("Przypnij", lambda: self.window.edit_shortcut(
            target=path, kind="file", section="archive")))
        self.preview_body.append(label("Ładowanie podglądu…", "muted"))
        kind = preview_kind(path)
        if kind == "text":
            generation = self.preview_generation

            def text_loaded(result, error):
                if self.stopped or generation != self.preview_generation:
                    return GLib.SOURCE_REMOVE
                clear(self.preview_body)
                if error:
                    self.show_error(error)
                else:
                    if result.truncated:
                        self.preview_body.append(label("Podgląd pierwszych 512 KiB. Całość otworzysz w systemie.",
                                                       "warning", True))
                    text = Gtk.TextView(editable=False, cursor_visible=True, monospace=True,
                                        wrap_mode=Gtk.WrapMode.WORD_CHAR,
                                        top_margin=12, bottom_margin=12, left_margin=12, right_margin=12)
                    text.get_buffer().set_text(result.content)
                    self.preview_body.append(scroll(text))
                return GLib.SOURCE_REMOVE

            self.submit(read_text, (path,), text_loaded)
        elif kind == "image":
            self.preview_actions.append(button("Dopasuj", lambda: self.set_zoom(None)))
            self.preview_actions.append(button("−", lambda: self.zoom_by(0.8)))
            self.preview_actions.append(button("+", lambda: self.zoom_by(1.25)))
            self.preview_actions.append(button("100%", lambda: self.set_zoom(1.0)))
            self.set_zoom(None)
        else:
            self.show_error("ZEMOS obsługuje podgląd TXT, LOG, MD, JPG, JPEG i PNG.")

    def show_error(self, error):
        clear(self.preview_body)
        self.preview_body.append(label(f"Podgląd niedostępny. {error}", "error", True))

    def zoom_by(self, factor):
        self.set_zoom(max(0.05, min(4.0, self.image_scale * factor)))

    def set_zoom(self, zoom):
        if self.selected is None:
            return
        self.zoom = zoom
        self.preview_generation += 1
        generation = self.preview_generation
        clear(self.preview_body)
        self.preview_body.append(label("Ładowanie obrazu…", "muted"))
        width = max(400, min(1600, self.preview_panel.get_width() - 24))
        height = max(360, min(1200, self.preview_panel.get_height() - 130))

        def image_loaded(result, error):
            if self.stopped or generation != self.preview_generation:
                return GLib.SOURCE_REMOVE
            clear(self.preview_body)
            if error:
                self.show_error(error)
            else:
                pixbuf, self.image_scale, width, height = result
                self.preview_body.append(label(f"{width} × {height} px  ·  {self.image_scale:.0%}", "muted"))
                picture = Gtk.Picture.new_for_paintable(Gdk.Texture.new_for_pixbuf(pixbuf))
                picture.set_content_fit(Gtk.ContentFit.CONTAIN)
                picture.set_can_shrink(zoom is None)
                if zoom is not None:
                    picture.set_size_request(pixbuf.get_width(), pixbuf.get_height())
                    picture.set_halign(Gtk.Align.CENTER)
                    picture.set_valign(Gtk.Align.CENTER)
                self.preview_body.append(scroll(picture))
            return GLib.SOURCE_REMOVE

        self.submit(load_image, (self.selected, width, height, zoom), image_loaded)

    def shutdown(self):
        self.stopped = True
        self.pool.shutdown(wait=False, cancel_futures=True)
