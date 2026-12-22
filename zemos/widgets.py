"""GTK widgets shared by the PDA screens."""

from pathlib import Path

from gi.repository import Gdk, Gio, Gtk, Pango

ASSETS = Path(__file__).with_name("assets")
CUSTOM_ICONS = {
    "user-desktop-symbolic": "desktop.svg",
    "folder-symbolic": "archive.svg",
    "network-wireless-symbolic": "comms.svg",
    "applications-games-symbolic": "programs.svg",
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
    widget.get_clipboard().set_text(text)


def choose_path(parent, directory, callback, initial=None):
    action = Gtk.FileChooserAction.SELECT_FOLDER if directory else Gtk.FileChooserAction.OPEN
    title = "Wybierz folder" if directory else "Wybierz plik"
    chooser = Gtk.FileChooserNative.new(title, parent, action, "Wybierz", "Anuluj")
    if initial:
        path = Path(initial)
        start = path if path.is_dir() else path.parent
        if start.is_dir():
            chooser.set_current_folder(Gio.File.new_for_path(str(start)))

    def response(dialog, result):
        if result == Gtk.ResponseType.ACCEPT:
            file = dialog.get_file()
            if file and file.get_path():
                callback(Path(file.get_path()))
        dialog.destroy()

    chooser.connect("response", response)
    chooser.show()


def escape_controller(widget, callback):
    controller = Gtk.EventControllerKey()
    controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    controller.connect("key-pressed", lambda _, key, *args: bool(callback()) if key == Gdk.KEY_Escape else False)
    widget.add_controller(controller)


def modal(parent, title, content, width=480):
    window = Gtk.Window(title=title, transient_for=parent, modal=True,
                        default_width=width, resizable=True)
    window.add_css_class("dialog-shell")
    window.set_child(content)
    escape_controller(window, lambda: (window.close(), True)[1])
    return window
