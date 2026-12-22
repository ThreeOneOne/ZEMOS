"""Responsive archive browser; directory, text and image reads run off the GTK thread."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

from .archive import describe_error, list_directory, preview_kind, read_text
from .directory_view import DirectoryView
from .widgets import box, button, clear, ellipsized, label, scroll


def load_image(path, max_width, max_height, zoom=None):
    if not path.is_file():
        raise FileNotFoundError(path)
    image_format, width, height = GdkPixbuf.Pixbuf.get_file_info(str(path))
    if image_format is None or width <= 0 or height <= 0:
        raise ValueError("Nie można rozpoznać formatu obrazu.")
    if image_format.get_name() not in ("jpeg", "png"):
        raise ValueError("Obsługiwane formaty obrazu to JPEG i PNG.")
    if width * height > 120_000_000:
        raise ValueError("Rozdzielczość obrazu przekracza limit podglądu.")
    # Decode at most the source resolution. GTK magnifies the resulting texture.
    if zoom is None:
        scale = min(max(max_width, max_height) / max(width, height), 1.0)
    else:
        scale = min(zoom, 1.0)
    requested_width = max(1, round(width * scale))
    requested_height = max(1, round(height * scale))
    if requested_width * requested_height > 32_000_000 or max(requested_width, requested_height) > 16000:
        raise ValueError("Obraz jest za duży w tej skali. Użyj dopasowania lub otwórz go w systemie.")
    pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), requested_width, requested_height, True)
    if pixbuf.get_option("orientation") in ("5", "6", "7", "8"):
        width, height = height, width
    return pixbuf.apply_embedded_orientation(), width, height


class ArchiveView(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.window = window
        self.directory = Path.home()
        self.selected = None
        self.return_path = None
        self.pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="zemos-archive")
        self.pending = {}
        self.compact = True
        self.zoom = None
        self.fit_timer = None
        self.picture = None
        self.image_scale = 1.0
        self.stopped = False

        header = box(False)
        header.append(Gtk.Image.new_from_icon_name("folder-open-symbolic"))
        self.path_label = ellipsized(str(self.directory), "subheading")
        self.path_label.set_hexpand(True)
        header.append(self.path_label)
        self.append(header)

        divider = Gtk.DrawingArea(content_height=1, hexpand=True)
        divider.add_css_class("divider")
        divider.connect("resize", self.resize_archive)
        self.append(divider)

        self.panes = box(False, 12)
        self.panes.set_vexpand(True)
        self.append(self.panes)
        self.directory_panel = box(spacing=8)
        self.directory_panel.add_css_class("panel")
        self.directory_panel.set_size_request(246, -1)
        self.panes.append(self.directory_panel)
        toolbar = box(False, 6)
        self.up = button("Poziom wyżej", self.go_up, icon="go-up-symbolic")
        toolbar.append(self.up)
        toolbar.append(button("Folder…", lambda: self.window.open_chooser(True)))
        self.directory_panel.append(toolbar)
        self.folder_actions = box(False, 6)
        self.folder_actions.append(button("Otwórz w systemie", lambda: self.window.open_external(self.directory)))
        self.folder_actions.append(button("Przypnij", lambda: self.window.pin_path(self.directory, "folder")))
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
        self.list_status.set_max_width_chars(32)
        self.directory_panel.append(self.list_status)
        self.rows = DirectoryView(self.activate_entry)
        directory_scroll = scroll(self.rows)
        directory_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.directory_panel.append(directory_scroll)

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
                                           min_children_per_line=1, max_children_per_line=6,
                                           column_spacing=6, row_spacing=6)
        self.preview_panel.append(self.preview_actions)
        self.preview_body = box(spacing=8)
        self.preview_body.set_vexpand(True)
        self.preview_panel.append(self.preview_body)
        self.navigate(self.directory)

    @property
    def showing_preview(self):
        return self.selected is not None

    def resize_archive(self, _, width, height):
        compact = width < 710
        if compact != self.compact:
            self.compact = compact
            GLib.idle_add(self.update_layout)

    def update_layout(self):
        if self.stopped:
            return GLib.SOURCE_REMOVE
        self.directory_panel.set_hexpand(self.compact)
        self.directory_panel.set_vexpand(True)
        self.directory_panel.set_visible(not self.compact or not self.showing_preview)
        self.preview_panel.set_visible(not self.compact or self.showing_preview)
        self.back.set_visible(self.showing_preview)
        return GLib.SOURCE_REMOVE

    def cancel(self, channel):
        previous = self.pending.pop(channel, None)
        if previous is not None:
            previous.cancel()

    def submit(self, channel, function, args, callback):
        if self.stopped:
            return
        self.cancel(channel)
        future = self.pool.submit(function, *args)
        self.pending[channel] = future

        def finish(task):
            if self.stopped or self.pending.get(channel) is not task:
                return GLib.SOURCE_REMOVE
            del self.pending[channel]
            try:
                result = task.result()
            except Exception as error:
                callback(None, error)
            else:
                callback(result, None)
            return GLib.SOURCE_REMOVE

        future.add_done_callback(lambda task: GLib.idle_add(finish, task))

    def navigate(self, path, select=None):
        self.reset_preview()
        self.directory = Path(path)
        self.return_path = select
        self.path_label.set_text(str(path))
        self.path_label.set_tooltip_text(str(path))
        self.up.set_sensitive(self.directory.parent != self.directory)
        self.folder_actions.set_sensitive(False)
        self.rows.populate([])
        self.list_status.set_text("Odczyt folderu…")
        self.submit("directory", list_directory, (self.directory,), self.directory_loaded)

    def directory_loaded(self, entries, error):
        if error:
            message = describe_error(error)
            self.list_status.set_text(message)
            if not self.showing_preview:
                self.show_error(message)
            return
        self.folder_actions.set_sensitive(True)
        self.list_status.set_text(f"Pozycje w folderze · {len(entries)}" if entries else "Folder jest pusty.")
        self.rows.populate(entries)
        if self.return_path:
            self.rows.select_path(self.return_path, focus=self.rows.get_mapped() and not self.showing_preview)
        elif self.rows.get_mapped() and not self.showing_preview:
            self.rows.grab_focus()

    def go_up(self):
        if self.directory.parent != self.directory:
            self.navigate(self.directory.parent, self.directory)

    def activate_entry(self, entry):
        try:
            str(entry.path).encode("utf-8")
        except UnicodeEncodeError as error:
            self.window.set_status(describe_error(error), True)
            return
        if entry.is_dir:
            self.navigate(entry.path)
        else:
            self.preview(entry.path)

    def open_path(self, path, directory=None):
        path = Path(path)
        if directory is None:
            directory = path.is_dir()
        if directory:
            self.navigate(path)
            return
        if path.parent != self.directory or not self.rows.select_path(path):
            self.navigate(path.parent, path)
        self.preview(path)

    def cancel_fit(self):
        if self.fit_timer is not None:
            GLib.source_remove(self.fit_timer)
            self.fit_timer = None

    def reset_preview(self):
        self.cancel("preview")
        self.cancel_fit()
        self.selected = None
        self.picture = None
        self.image_scroll = None
        self.image_info = None
        self.zoom = None
        self.image_scale = 1.0
        clear(self.preview_actions)
        clear(self.preview_body)
        self.preview_title.set_text("Podgląd")
        self.preview_title.set_tooltip_text(None)
        self.preview_body.append(label("Wybierz zdjęcie lub plik tekstowy z listy.", "muted", True))
        self.update_layout()

    def close_preview(self):
        self.reset_preview()
        if self.return_path:
            self.rows.select_path(self.return_path, focus=True)
        return True

    def preview(self, path):
        self.reset_preview()
        self.selected = path
        self.return_path = path
        self.rows.select_path(path)
        self.update_layout()
        self.preview_title.set_text(path.name)
        self.preview_title.set_tooltip_text(str(path))
        clear(self.preview_body)
        kind = preview_kind(path)
        if kind is None:
            self.show_error("Wybierz plik TXT, LOG, MD, JPG, JPEG lub PNG.")
            return
        self.preview_actions.append(button("Otwórz w systemie", lambda: self.window.open_external(path)))
        self.preview_actions.append(button("Przypnij", lambda: self.window.pin_path(path, "file")))
        if kind == "text":
            self.preview_body.append(label("Ładowanie podglądu…", "muted"))
            self.submit("preview", read_text, (path,), self.text_loaded)
        else:
            self.preview_image()

    def text_loaded(self, result, error):
        if error:
            self.show_error(describe_error(error))
            return
        clear(self.preview_body)
        if result.truncated:
            self.preview_body.append(label(
                "Podgląd pierwszych 512 KiB. Całość otworzysz w systemie.", "warning", True))
        text = Gtk.TextView(editable=False, cursor_visible=True, monospace=True,
                            wrap_mode=Gtk.WrapMode.WORD_CHAR,
                            top_margin=12, bottom_margin=12, left_margin=12, right_margin=12)
        text.get_buffer().set_text(result.content)
        self.preview_body.append(scroll(text))

    def show_error(self, message):
        clear(self.preview_body)
        self.preview_body.append(label(f"Podgląd niedostępny. {message}", "error", True))

    def preview_image(self):
        self.preview_actions.append(button("Dopasuj", lambda: self.set_zoom(None)))
        smaller = button("−", lambda: self.zoom_by(0.8))
        smaller.set_tooltip_text("Pomniejsz")
        larger = button("+", lambda: self.zoom_by(1.25))
        larger.set_tooltip_text("Powiększ")
        self.preview_actions.append(smaller)
        self.preview_actions.append(larger)
        self.preview_actions.append(button("100%", lambda: self.set_zoom(1.0)))
        self.image_info = label("Ładowanie obrazu…", "muted", True)
        self.preview_body.append(self.image_info)
        self.picture = Gtk.Picture(hexpand=True, vexpand=True)
        self.image_scroll = scroll(self.picture)
        self.preview_body.append(self.image_scroll)
        self.image_scroll.get_hadjustment().connect("notify::page-size", self.resize_image)
        self.image_scroll.get_vadjustment().connect("notify::page-size", self.resize_image)
        self.resize_image()

    def resize_image(self, *_):
        if self.picture is None or self.zoom is not None or self.stopped:
            return
        self.cancel_fit()
        self.fit_timer = GLib.timeout_add(100, self.fit_image)

    def fit_image(self):
        self.fit_timer = None
        self.set_zoom(None)
        return GLib.SOURCE_REMOVE

    def zoom_by(self, factor):
        scale = self.zoom if self.zoom is not None else self.image_scale
        self.set_zoom(max(0.01, min(4.0, scale * factor)))

    def set_zoom(self, zoom):
        if self.picture is None:
            return
        self.cancel_fit()
        self.zoom = zoom
        viewport_width = max(1, self.image_scroll.get_width())
        viewport_height = max(1, self.image_scroll.get_height())
        if zoom is None and min(viewport_width, viewport_height) == 1:
            return
        self.submit("preview", load_image,
                    (self.selected, viewport_width, viewport_height, zoom), self.image_loaded)

    def image_loaded(self, result, error):
        if error:
            self.image_info.set_text(f"Nie można wyświetlić obrazu. {describe_error(error)}")
            self.image_info.add_css_class("error")
            return
        pixbuf, width, height = result
        self.picture.set_paintable(Gdk.Texture.new_for_pixbuf(pixbuf))
        if self.zoom is None:
            self.image_scale = min(self.image_scroll.get_width() / width,
                                   self.image_scroll.get_height() / height, 1.0)
            self.picture.set_can_shrink(True)
            self.picture.set_size_request(-1, -1)
            self.picture.set_halign(Gtk.Align.FILL)
            self.picture.set_valign(Gtk.Align.FILL)
            self.picture.set_content_fit(Gtk.ContentFit.SCALE_DOWN)
        else:
            self.image_scale = self.zoom
            self.picture.set_can_shrink(False)
            self.picture.set_size_request(max(1, round(width * self.zoom)), max(1, round(height * self.zoom)))
            self.picture.set_halign(Gtk.Align.CENTER)
            self.picture.set_valign(Gtk.Align.CENTER)
            self.picture.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.image_info.remove_css_class("error")
        self.image_info.set_text(f"{width} × {height} px  ·  {self.image_scale:.0%}")

    def shutdown(self):
        self.stopped = True
        self.cancel_fit()
        self.pending.clear()
        self.pool.shutdown(wait=False, cancel_futures=True)
