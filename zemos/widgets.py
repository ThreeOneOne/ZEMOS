"""GTK widgets shared by the PDA screens."""

from pathlib import Path

from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from .archive import IMAGE_TYPES, TEXT_TYPES

ASSETS = Path(__file__).with_name("assets")
CUSTOM_ICONS = {
    "user-desktop-symbolic": "desktop.svg",
    "folder-symbolic": "archive.svg",
    "network-wireless-symbolic": "comms.svg",
    "applications-games-symbolic": "programs.svg",
    "document-open-symbolic": "document.svg",
    "folder-open-symbolic": "open-folder.svg",
    "web-browser-symbolic": "browser.svg",
    "list-add-symbolic": "add.svg",
}


def icon_image(name):
    if name in CUSTOM_ICONS:
        image = Gtk.Image.new_from_file(str(ASSETS / CUSTOM_ICONS[name]))
        image.set_pixel_size(24)
        return image
    return Gtk.Image.new_from_icon_name(name)


def box(vertical=True, spacing=10):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=spacing)


def label(text="", css=None, wrap=False):
    widget = Gtk.Label(label=text, xalign=0, wrap=wrap)
    if wrap:
        widget.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if css:
        widget.add_css_class(css)
    return widget


def ellipsized(text, css=None):
    widget = label(text, css)
    widget.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
    widget.set_tooltip_text(text)
    return widget


def button(text, callback, css=None, icon=None):
    widget = Gtk.Button()
    if icon:
        content = box(False, 7)
        content.append(icon_image(icon))
        content.append(label(text))
        widget.set_child(content)
    else:
        widget.set_label(text)
    if css:
        widget.add_css_class(css)
    widget.connect("clicked", lambda *_: callback())
    return widget


def quick_button(title, icon, action_name, accelerator):
    widget = Gtk.Button(action_name=action_name)
    widget.add_css_class("quick")
    content = box(False, 10)
    image = icon_image(icon)
    image.set_pixel_size(36)
    content.append(image)
    caption = box(spacing=4)
    caption.append(label(title, "item-title", True))
    _, key, modifiers = Gtk.accelerator_parse(accelerator)
    caption.append(label(Gtk.accelerator_get_label(key, modifiers), "key-hint"))
    content.append(caption)
    widget.set_child(content)
    return widget


def clear(widget):
    if isinstance(widget, Gtk.ListBox):
        while row := widget.get_row_at_index(0):
            widget.remove(row)
        return
    while child := widget.get_first_child():
        widget.remove(child)


def scroll(child):
    widget = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
    widget.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    widget.set_child(child)
    return widget


def clipboard(widget, text):
    widget.get_clipboard().set(text)


def choose_path(parent, directory, callback, on_error, initial_folder=None):
    if getattr(parent, "path_chooser", None) is not None:
        return
    action = Gtk.FileChooserAction.SELECT_FOLDER if directory else Gtk.FileChooserAction.OPEN
    title = "Wybierz folder" if directory else "Wybierz plik"
    chooser = Gtk.FileChooserNative.new(title, parent, action, "Wybierz", "Anuluj")
    parent.path_chooser = chooser
    chooser.set_modal(True)
    if not directory:
        supported = Gtk.FileFilter()
        supported.set_name("Tekst i zdjęcia")
        for extension in sorted(TEXT_TYPES | IMAGE_TYPES):
            supported.add_suffix(extension[1:])
        chooser.add_filter(supported)
    if initial_folder and initial_folder.is_absolute():
        try:
            chooser.set_current_folder(Gio.File.new_for_path(str(initial_folder)))
        except GLib.Error:
            # A moved file can still be replaced from the chooser's default folder.
            pass

    def response(dialog, result):
        file = dialog.get_file() if result == Gtk.ResponseType.ACCEPT else None
        parent.path_chooser = None
        dialog.destroy()
        if file:
            path = file.get_path()
            if path is None:
                on_error("Wybierz plik lub folder dostępny na lokalnym dysku.")
            else:
                callback(Path(path))

    chooser.connect("response", response)
    chooser.show()


def escape_controller(widget, callback):
    controller = Gtk.EventControllerKey()

    def key_pressed(_, key, *args):
        if key != Gdk.KEY_Escape:
            return False
        return callback()

    controller.connect("key-pressed", key_pressed)
    widget.add_controller(controller)


def modal(parent, title, content, width=480):
    window = Gtk.Window(title=title, transient_for=parent, modal=True,
                        default_width=width, resizable=True, destroy_with_parent=True)
    window.add_css_class("dialog-shell")
    window.set_child(content)

    def dismiss():
        window.close()
        return True

    escape_controller(window, dismiss)
    return window
