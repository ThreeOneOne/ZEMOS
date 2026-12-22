"""Shortcut editor and application picker."""

from pathlib import Path

from gi.repository import Gtk

from . import integration
from .model import DEFAULT_SECTION, KINDS, SECTIONS, Shortcut, ValidationError, local_problem
from .widgets import box, button, choose_path, clear, ellipsized, label, modal, scroll


class AppPicker(Gtk.Box):
    def __init__(self, selection_changed, initial=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.apps = integration.installed_apps()
        self.identity = initial
        self.selection_changed = selection_changed
        self.search = Gtk.SearchEntry(placeholder_text="Szukaj w menu systemu…")
        self.search.connect("changed", lambda *_: self.populate())
        self.search.connect("activate", self.select_first)
        self.search.connect("stop-search", lambda entry: entry.get_root().close())
        self.append(self.search)
        self.rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.rows.set_placeholder(label(
            "Brak wyników. Program musi mieć wpis w menu systemu.", "empty", True))
        self.selection_handler = self.rows.connect("row-selected", self.selected)
        rows_scroll = scroll(self.rows)
        rows_scroll.set_min_content_height(150)
        rows_scroll.set_max_content_height(210)
        rows_scroll.set_propagate_natural_height(True)
        self.append(rows_scroll)
        self.current = label("", "muted", True)
        self.append(self.current)
        self.populate()

    def populate(self):
        self.rows.handler_block(self.selection_handler)
        clear(self.rows)
        query = self.search.get_text().strip().casefold()
        for app in self.apps:
            name, identity = app.get_display_name(), app.get_id()
            if query not in f"{name} {identity}".casefold():
                continue
            row = Gtk.ListBoxRow()
            content = box(False, 8)
            icon = app.get_icon()
            if icon:
                content.append(Gtk.Image.new_from_gicon(icon))
            names = box(spacing=1)
            names.append(ellipsized(name))
            names.append(ellipsized(identity, "muted"))
            content.append(names)
            row.set_child(content)
            row.app = app
            self.rows.append(row)
            if identity == self.identity:
                self.rows.select_row(row)
        self.rows.handler_unblock(self.selection_handler)
        if self.rows.get_selected_row() is None:
            self.identity = None
        self.update_caption()

    def select_first(self, *_):
        self.populate()
        if row := self.rows.get_row_at_index(0):
            self.rows.select_row(row)
            row.grab_focus()

    def selected(self, _, row):
        if row:
            self.identity = row.app.get_id()
            self.update_caption()
            self.selection_changed(row.app)

    def update_caption(self):
        for app in self.apps:
            if app.get_id() == self.identity:
                self.current.set_text(f"Wybrano: {app.get_display_name()}")
                return
        self.current.set_text("Wybierz program. Musi mieć wpis w menu systemowym.")


class ShortcutEditor:
    def __init__(self, parent, save, existing=None, section=None, target=None, kind=None):
        self.save_callback = save
        self.tasks = parent.tasks
        self.existing = existing
        self.initial_target = target
        self.initial_kind = existing.kind if existing else kind or ("link" if section == "comms" else "app")
        self.automatic_section = existing is None and section is None
        self.automatic_name = ""
        self.content = box(spacing=12)
        self.content.add_css_class("dialog-content")
        self.content.append(label("EDYCJA SKRÓTU" if existing else "NOWY SKRÓT", "heading"))
        self.content.append(label("Nazwa"))
        self.name = Gtk.Entry(placeholder_text="np. Discord lub Wyprawa")
        if existing:
            self.name.set_text(existing.name)
        elif target:
            self.suggest_name(Path(target).name or str(target))
        self.content.append(self.name)
        self.content.append(label("Typ celu"))
        self.kind = Gtk.DropDown.new_from_strings(list(KINDS.values()))
        self.kind.set_selected(list(KINDS).index(self.initial_kind))
        self.content.append(self.kind)
        self.target_area = box(spacing=6)
        self.content.append(self.target_area)
        self.content.append(label("Sekcja"))
        self.section = Gtk.DropDown.new_from_strings(list(SECTIONS.values()))
        self.section.set_selected(list(SECTIONS).index(existing.section if existing else
                                                        section or DEFAULT_SECTION[self.initial_kind]))
        self.section_handler = self.section.connect("notify::selected", self.section_changed)
        self.content.append(self.section)
        self.pinned = Gtk.CheckButton(label="Przypnij do pulpitu", active=existing.pinned if existing else True)
        self.content.append(self.pinned)
        self.error = label("", "error", True)
        self.error.set_max_width_chars(48)
        self.error.add_css_class("dialog-error")
        actions = box(False)
        actions.set_halign(Gtk.Align.END)
        actions.append(button("Anuluj", lambda: self.window.close()))
        self.save_button = button("Zapisz skrót", self.save, "accent")
        actions.append(self.save_button)
        actions.add_css_class("dialog-actions")
        layout = box(spacing=0)
        layout.append(scroll(self.content))
        layout.append(self.error)
        layout.append(actions)
        self.window = modal(parent, "ZEMOS · Skrót", layout, 490)
        self.window.set_default_size(490, 640)
        self.window.connect("close-request", self.close_requested)
        self.kind.connect("notify::selected", self.change_kind)
        self.change_kind(initial=True)
        self.window.present()

    @property
    def selected_kind(self):
        return list(KINDS)[self.kind.get_selected()]

    def close_requested(self, *_):
        self.tasks.cancel("editor")
        return False

    def section_changed(self, *_):
        self.automatic_section = False

    def change_kind(self, *_, initial=False):
        kind = self.selected_kind
        self.error.set_text("")
        if not initial and self.automatic_section:
            self.section.handler_block(self.section_handler)
            self.section.set_selected(list(SECTIONS).index(DEFAULT_SECTION[kind]))
            self.section.handler_unblock(self.section_handler)
        if not initial:
            self.suggest_name("")
        clear(self.target_area)
        target = ""
        if self.existing and self.existing.kind == kind:
            target = self.existing.target
        elif self.initial_target and kind == self.initial_kind:
            target = str(self.initial_target)
            self.suggest_name(Path(target).name or target)
        if kind == "app":
            self.picker = AppPicker(self.app_selected, target or None)
            self.target_area.append(self.picker)
        else:
            placeholder = {"steam": "AppID, np. 12345", "link": "https://…",
                           "file": "Ścieżka do pliku", "folder": "Ścieżka do folderu"}[kind]
            self.target = Gtk.Entry(placeholder_text=placeholder, text=target)
            if kind in ("file", "folder"):
                row = box(False)
                self.target.set_hexpand(True)
                row.append(self.target)
                row.append(button("Wybierz…", self.choose_local))
                self.target_area.append(row)
            else:
                self.target_area.append(self.target)
            if kind == "steam":
                self.target_area.append(label(
                    "Z adresu strony gry /app/12345/ przepisz same cyfry, np. 12345.", "muted", True))

    def choose_local(self):
        directory = self.selected_kind == "folder"
        target = Path(self.target.get_text())
        choose_path(self.window, directory, self.path_selected, self.error.set_text,
                    target if directory else target.parent)

    def suggest_name(self, name):
        current = self.name.get_text().strip()
        if not current or current == self.automatic_name:
            self.name.set_text(name)
            self.automatic_name = name

    def app_selected(self, app):
        self.suggest_name(app.get_display_name())
        self.error.set_text("")

    def path_selected(self, path):
        self.target.set_text(str(path))
        self.suggest_name(path.name or str(path))
        self.error.set_text("")

    def save(self):
        try:
            if self.selected_kind == "app":
                target = self.picker.identity
                if not target:
                    raise ValidationError("Wybierz aplikację z listy wyników.")
            else:
                target = self.target.get_text()
            item = Shortcut.create(self.name.get_text(), self.selected_kind, target,
                                   list(SECTIONS)[self.section.get_selected()], self.pinned.get_active(),
                                   self.existing.order if self.existing else 0,
                                   self.existing.id if self.existing else None)
        except ValueError as error:
            self.error.set_text(str(error))
            return
        if item.kind in ("file", "folder"):
            self.error.set_text("")
            self.content.set_sensitive(False)
            self.save_button.set_sensitive(False)
            self.save_button.set_label("Sprawdzanie…")
            self.tasks.submit("editor", local_problem, (item,),
                              lambda problem, error: self.finish_save(item, problem or error))
        else:
            self.finish_save(item, integration.unavailable(item))

    def finish_save(self, item, problem):
        self.content.set_sensitive(True)
        self.save_button.set_sensitive(True)
        self.save_button.set_label("Zapisz skrót")
        if problem:
            self.error.set_text(str(problem))
            return
        try:
            if self.save_callback(item):
                self.window.close()
        except (ValueError, OSError) as error:
            self.error.set_text(str(error))


def choose_browser(parent, callback):
    content = box()
    content.add_css_class("dialog-content")
    content.append(label("WYBIERZ PRZEGLĄDARKĘ", "heading"))
    content.append(label("System nie wskazuje domyślnej przeglądarki.", "muted", True))
    error = label("", "error", True)
    picker = AppPicker(lambda _: error.set_text(""))
    content.append(picker)
    content.append(error)

    def launch():
        if not picker.identity:
            error.set_text("Wybierz przeglądarkę z listy.")
        elif callback(integration.find_app(picker.identity)):
            window.close()
        else:
            error.set_text(parent.status.get_text())

    content.append(button("Uruchom wybraną", launch, "accent"))
    window = modal(parent, "ZEMOS · Przeglądarka", content)
    window.present()
