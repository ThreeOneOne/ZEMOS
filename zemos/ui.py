"""Main PDA window and shortcut actions."""

from dataclasses import replace
from datetime import datetime
from pathlib import Path

from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from . import integration
from .archive_view import ArchiveView
from .background import BackgroundTasks
from .editor import ShortcutEditor, choose_browser
from .model import ICONS, SECTIONS, local_problem, local_problems
from .settings import Settings
from .widgets import (
    ASSETS, box, button, choose_path, clear, clipboard, ellipsized, escape_controller,
    icon_image, label, quick_button, scroll,
)

PAGES = {
    "desktop": ("Pulpit", "user-desktop-symbolic"),
    "archive": ("Archiwum", "folder-symbolic"),
    "comms": ("Łączność", "network-wireless-symbolic"),
    "programs": ("Programy i gry", "applications-games-symbolic"),
}
ACTION_ERRORS = (GLib.Error, ValueError, OSError, integration.LaunchError)


class ZemosApplication(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="io.github.ThreeOneOne.ZEMOS",
                         flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        provider = Gtk.CssProvider()
        provider.load_from_path(str(Path(__file__).with_name("style.css")))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        window = self.get_active_window()
        if window is None:
            window = ZemosWindow(self)
        window.present()


class ZemosWindow(Gtk.ApplicationWindow):
    def __init__(self, app, settings=None):
        super().__init__(application=app, title="ZEMOS · PDA", default_width=1080, default_height=700)
        self.add_css_class("pda")
        self.settings = settings or Settings()
        result = self.settings.load()
        self.shortcuts = result.shortcuts
        self.tasks = BackgroundTasks()
        self.local_issues = {}
        self.page = "desktop"
        shell = box(spacing=0)
        shell.add_css_class("shell")
        self.set_child(shell)

        header = box(False, 10)
        header.add_css_class("shell-header")
        mark = Gtk.Image.new_from_file(str(ASSETS / "zemos.svg"))
        mark.set_pixel_size(52)
        header.append(mark)
        identity = box(spacing=1)
        identity.set_hexpand(True)
        identity.append(label("ZEMOS", "wordmark"))
        self.section_label = ellipsized("Pulpit", "muted")
        identity.append(self.section_label)
        header.append(identity)
        self.clock = label("", "clock")
        header.append(self.clock)
        shell.append(header)

        screen = box(spacing=0)
        screen.add_css_class("screen")
        screen.set_vexpand(True)
        shell.append(screen)
        tabs = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                           min_children_per_line=2, max_children_per_line=4,
                           row_spacing=6, column_spacing=6)
        tabs.add_css_class("tabs")
        self.tab_buttons = {}
        for number, (key, (title, icon)) in enumerate(PAGES.items(), start=1):
            def activate_page(key=key):
                self.switch(key)

            tab = button(title, activate_page, "tab", icon)
            self.bind_action(f"show-{key}", f"<Alt>{number}", activate_page)
            tab.set_tooltip_text(f"{title} · Alt+{number}")
            self.tab_buttons[key] = tab
            tabs.append(tab)
        screen.append(tabs)

        self.stack = Gtk.Stack(hexpand=True, vexpand=True, hhomogeneous=False, vhomogeneous=False)
        self.stack.add_css_class("pages")
        screen.append(self.stack)
        self.shortcut_lists = {}
        self.stack.add_named(self.make_desktop(), "desktop")
        self.archive = ArchiveView(self)
        self.stack.add_named(self.archive, "archive")
        self.stack.add_named(self.make_collection("comms"), "comms")
        self.stack.add_named(self.make_collection("programs"), "programs")
        self.status = label("Gotowy", "status", True)
        self.status.set_selectable(True)
        self.status.set_max_width_chars(92)
        self.status.set_lines(2)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        shell.append(self.status)
        self.switch("desktop")
        self.refresh_shortcuts()
        self.app_monitor = Gio.AppInfoMonitor.get()
        self.app_monitor_handler = self.app_monitor.connect("changed", lambda *_: self.render_shortcuts())
        self.connect("notify::is-active", self.active_changed)
        self.update_clock()
        self.clock_timer = GLib.timeout_add_seconds(1, self.update_clock)
        escape_controller(self, self.go_back)
        self.connect("close-request", self.close_requested)
        if result.error:
            GLib.idle_add(self.recovery_dialog, result)

    def bind_action(self, name, accelerator, callback):
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", lambda *_: callback())
        self.add_action(action)
        self.get_application().set_accels_for_action(f"win.{name}", [accelerator])

    def make_desktop(self):
        content = box(spacing=14)
        quick = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                            min_children_per_line=2, max_children_per_line=4,
                            row_spacing=8, column_spacing=8)
        for name, title, icon, accelerator, action in (
            ("open-file", "Otwórz plik", "document-open-symbolic", "<Control>o", lambda: self.open_chooser(False)),
            ("open-folder", "Otwórz folder", "folder-open-symbolic", "<Control><Shift>o", lambda: self.open_chooser(True)),
            ("open-browser", "Przeglądarka", "web-browser-symbolic", "<Control>b", self.open_browser),
            ("new-shortcut", "Dodaj skrót", "list-add-symbolic", "<Control>n", self.edit_shortcut),
        ):
            self.bind_action(name, accelerator, action)
            quick.append(quick_button(title, icon, f"win.{name}", accelerator))
        content.append(quick)
        content.append(label("Przypięte skróty", "subheading"))
        content.append(self.make_shortcut_list("desktop"))
        return content

    def make_collection(self, page):
        content = box(spacing=14)
        header = box(False)
        title = ellipsized(SECTIONS[page].upper(), "heading")
        title.set_hexpand(True)
        header.append(title)
        header.append(button("Dodaj skrót", lambda: self.edit_shortcut(section=page),
                             "accent", "list-add-symbolic"))
        content.append(header)
        if page == "comms":
            content.append(button("Przeglądarka", self.open_browser, "quick", "web-browser-symbolic"))
        content.append(self.make_shortcut_list(page))
        return content

    def make_shortcut_list(self, page):
        rows = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE, activate_on_single_click=True)
        rows.add_css_class("shortcut-list")
        rows.connect("row-activated", lambda _, row: self.launch(row.shortcut))
        self.shortcut_lists[page] = rows
        empty_text = "Brak przypiętych skrótów." if page == "desktop" else "Brak zapisanych skrótów."
        rows.set_placeholder(label(empty_text, "empty", True))
        return scroll(rows)

    def switch(self, page):
        self.tasks.cancel("launch")
        self.page = page
        self.stack.set_visible_child_name(page)
        self.section_label.set_text(PAGES[page][0])
        for key, tab in self.tab_buttons.items():
            if key == page:
                tab.add_css_class("active")
            else:
                tab.remove_css_class("active")

    def update_clock(self):
        self.clock.set_text(datetime.now().strftime("%H:%M"))
        return GLib.SOURCE_CONTINUE

    def set_status(self, text, error=False):
        self.status.set_text(text)
        self.status.set_tooltip_text(text)
        if error:
            self.status.add_css_class("error")
        else:
            self.status.remove_css_class("error")

    def go_back(self):
        if self.page != "archive":
            return False
        if self.archive.showing_preview:
            return self.archive.close_preview()
        if self.archive.directory != self.archive.directory.parent:
            self.archive.go_up()
            return True
        return False

    def close_requested(self, *_):
        self.app_monitor.disconnect(self.app_monitor_handler)
        self.archive.shutdown()
        self.tasks.shutdown()
        GLib.source_remove(self.clock_timer)
        return False

    def shortcut_actions(self, item, problem):
        menu = Gtk.MenuButton(icon_name="view-more-symbolic", tooltip_text=f"Opcje skrótu {item.name}")
        menu.add_css_class("item-menu")
        popover = Gtk.Popover()
        actions = box(spacing=4)
        actions.add_css_class("menu-actions")
        entries = [
            ("Wskaż ponownie" if problem else "Edytuj skrót", lambda: self.edit_shortcut(item)),
            ("Odepnij od pulpitu" if item.pinned else "Przypnij do pulpitu", lambda: self.toggle_pin(item)),
        ]
        if item.kind == "steam":
            entries.append(("Kopiuj AppID", lambda: self.copy_appid(item)))
        entries.append(("Usuń skrót", lambda: self.remove_shortcut(item)))
        for text, action in entries:
            def activate(action=action):
                popover.popdown()
                action()
            actions.append(button(text, activate))
        popover.set_child(actions)
        menu.set_popover(popover)
        return menu

    def row_content(self, item, problem, app):
        content = box(False, 10)
        content.add_css_class("shortcut")
        if app and app.get_icon():
            icon = Gtk.Image.new_from_gicon(app.get_icon())
        else:
            icon = icon_image(ICONS[item.kind])
        icon.set_pixel_size(26)
        icon.add_css_class("shortcut-icon")
        content.append(icon)
        titles = box(spacing=3)
        titles.set_hexpand(True)
        titles.append(ellipsized(item.name, "item-title"))
        detail = f"Steam · AppID {item.target}" if item.kind == "steam" else item.target
        titles.append(ellipsized(problem or detail, "warning" if problem else "muted"))
        content.append(titles)
        content.append(self.shortcut_actions(item, problem))
        return content

    def refresh_shortcuts(self):
        self.tasks.cancel("launch")
        self.render_shortcuts()
        self.scan_targets()

    def active_changed(self, *_):
        if self.is_active():
            self.scan_targets()

    def scan_targets(self):
        local = [item for item in self.shortcuts if item.kind in ("file", "folder")]
        if not local:
            self.tasks.cancel("scan")
            self.local_issues.clear()
            return
        self.tasks.submit("scan", local_problems, (local,), self.targets_checked)

    def targets_checked(self, problems, error):
        if error:
            self.set_status(f"Nie można sprawdzić dostępności skrótów. {error}", True)
        elif self.local_issues != problems:
            self.local_issues = problems
            self.render_shortcuts()

    def render_shortcuts(self):
        apps = integration.app_catalog() if any(item.kind == "app" for item in self.shortcuts) else {}
        selected = {}
        for page, rows in self.shortcut_lists.items():
            if row := rows.get_selected_row():
                selected[page] = row.shortcut.id
            clear(rows)
        for item in self.shortcuts:
            problem = self.local_issues.get(item)
            app = None
            if item.kind == "app":
                app = apps.get(item.target)
                problem = integration.unavailable(item, apps)
            pages = [item.section]
            if item.pinned:
                pages.append("desktop")
            for page in pages:
                row = Gtk.ListBoxRow()
                row.shortcut = item
                row.set_child(self.row_content(item, problem, app))
                rows = self.shortcut_lists[page]
                rows.append(row)
                if selected.get(page) == item.id:
                    rows.select_row(row)
        self.archive.saved.set_visible(self.shortcut_lists["archive"].get_row_at_index(0) is not None)

    def commit(self, shortcuts, message):
        try:
            self.settings.save(shortcuts)
        except (OSError, ValueError) as error:
            self.set_status(f"Nie udało się zapisać ustawień. {error}", True)
            return False
        self.shortcuts = shortcuts
        self.refresh_shortcuts()
        self.set_status(message)
        return True

    def save_shortcut(self, item):
        if any(previous.id == item.id for previous in self.shortcuts):
            entries = [item if previous.id == item.id else previous for previous in self.shortcuts]
        else:
            order = max((previous.order for previous in self.shortcuts), default=-1) + 1
            entries = [*self.shortcuts, replace(item, order=order)]
        if not self.commit(entries, f"Zapisano skrót „{item.name}”."):
            raise ValueError(self.status.get_text())
        if item.section == "archive":
            self.archive.saved.set_expanded(True)
        if self.page != item.section and not (self.page == "desktop" and item.pinned):
            self.switch(item.section)
        return True

    def edit_shortcut(self, existing=None, section=None, target=None, kind=None):
        self.tasks.cancel("launch")
        ShortcutEditor(self, self.save_shortcut, existing, section, target, kind)

    def pin_path(self, path, kind):
        for item in self.shortcuts:
            if item.kind == kind and item.target == str(path):
                if item.pinned:
                    self.set_status(f"„{item.name}” jest już na pulpicie.")
                else:
                    self.toggle_pin(item)
                return
        self.edit_shortcut(section="archive", target=path, kind=kind)

    def toggle_pin(self, item):
        entries = [current.with_pin(not item.pinned) if current.id == item.id else current
                   for current in self.shortcuts]
        self.commit(entries, f"{'Odpięto' if item.pinned else 'Przypięto'} skrót „{item.name}”.")

    def remove_shortcut(self, item):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True,
                                   message_type=Gtk.MessageType.QUESTION,
                                   text=f"Usunąć skrót „{item.name}”?")
        dialog.add_button("Anuluj", Gtk.ResponseType.CANCEL)
        dialog.add_button("Usuń skrót", Gtk.ResponseType.YES)

        def response(window, result):
            window.destroy()
            if result == Gtk.ResponseType.YES:
                self.commit([current for current in self.shortcuts if current.id != item.id],
                            f"Usunięto skrót „{item.name}”.")

        dialog.connect("response", response)
        dialog.present()

    def recovery_dialog(self, result):
        explanation = result.error
        if self.settings.path.exists():
            explanation += "\nPrzy odzyskiwaniu ZEMOS zachowa uszkodzony plik."
        dialog = Gtk.MessageDialog(transient_for=self, modal=True,
                                   message_type=Gtk.MessageType.WARNING,
                                   text="Nie można odczytać skrótów.",
                                   secondary_text=explanation)
        dialog.add_button("Użyj pustego pulpitu", Gtk.ResponseType.NO)
        if result.backup_available:
            dialog.add_button("Przywróć kopię", Gtk.ResponseType.YES)

        def response(window, choice):
            window.destroy()
            if choice not in (Gtk.ResponseType.NO, Gtk.ResponseType.YES):
                return
            try:
                self.shortcuts = self.settings.recover(choice == Gtk.ResponseType.YES)
                self.refresh_shortcuts()
                self.set_status("Przywrócono kopię." if choice == Gtk.ResponseType.YES else "Otworzono pusty pulpit.")
            except (OSError, ValueError, TypeError, KeyError) as error:
                self.set_status(f"Nie udało się przywrócić ustawień. {error}", True)

        dialog.connect("response", response)
        dialog.present()
        return GLib.SOURCE_REMOVE

    def open_chooser(self, directory):
        self.tasks.cancel("launch")
        choose_path(self, directory, lambda path: self.open_archive(path, directory),
                    lambda message: self.set_status(message, True), self.archive.directory)

    def open_archive(self, path, directory=None):
        self.switch("archive")
        self.archive.open_path(path, directory)
        self.set_status(f"Archiwum · {path.name or path}")

    def open_external(self, path):
        try:
            integration.open_local(path, self.get_display().get_app_launch_context())
            self.set_status(f"Przekazano do systemu: {path.name or path}")
        except ACTION_ERRORS as error:
            self.set_status(str(error), True)

    def run_app(self, app):
        try:
            integration.launch_app(app, self.get_display().get_app_launch_context())
            self.set_status(f"Przekazano do systemu: {app.get_display_name()}")
            return True
        except ACTION_ERRORS as error:
            self.set_status(str(error), True)
            return False

    def open_browser(self):
        self.tasks.cancel("launch")
        if app := integration.default_browser():
            self.run_app(app)
        else:
            choose_browser(self, self.run_app)

    def copy_appid(self, item):
        clipboard(self, item.target)
        self.set_status(f"Skopiowano AppID {item.target}.")

    def report_unavailable(self, problem):
        self.render_shortcuts()
        self.set_status(f"{problem} Użyj „Wskaż ponownie” w menu skrótu.", True)

    def open_checked(self, item, problem, error):
        if problem or error:
            self.local_issues[item] = problem or str(error)
            self.report_unavailable(self.local_issues[item])
            return
        if self.local_issues.pop(item, None):
            self.render_shortcuts()
        self.open_archive(Path(item.target), item.kind == "folder")

    def launch(self, item):
        self.tasks.cancel("launch")
        try:
            if item.kind in ("file", "folder"):
                self.set_status(f"Otwieranie · {item.name}")
                self.tasks.submit("launch", local_problem, (item,),
                                  lambda problem, error: self.open_checked(item, problem, error))
            elif item.kind == "app":
                app = integration.find_app(item.target)
                if app is None:
                    self.report_unavailable("Brak aplikacji w menu systemu.")
                else:
                    self.run_app(app)
            elif item.kind == "link":
                integration.launch_link(item.target, self.get_display().get_app_launch_context())
                self.set_status(f"Przekazano do przeglądarki: {item.target}")
            elif item.kind == "steam":
                integration.launch_steam(item.target, self.get_display().get_app_launch_context())
                self.set_status("Przekazano do Steam.")
        except ACTION_ERRORS as error:
            self.set_status(str(error), True)
            if item.kind == "steam":
                self.steam_error(item, error)

    def steam_error(self, item, error):
        dialog = Gtk.MessageDialog(transient_for=self, modal=True,
                                   message_type=Gtk.MessageType.ERROR,
                                   text="Nie udało się przekazać gry do Steam.",
                                   secondary_text=str(error))
        dialog.add_button("Zamknij", Gtk.ResponseType.CLOSE)
        dialog.add_button("Kopiuj AppID", Gtk.ResponseType.APPLY)

        def response(window, choice):
            if choice == Gtk.ResponseType.APPLY:
                self.copy_appid(item)
            window.destroy()

        dialog.connect("response", response)
        dialog.present()
