"""Ana menÃ¼ denetleyicisi: ekranlar, video arka plan ve geÃ§iÅŸ animasyonu."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.settings import Settings
from AnomalyEngine.wrappers import Font, VideoPlayer
from AnomalyEngine.wrappers._raylib import require

from GameCore import ui
from GameCore.character_preview import CharacterPreview
from GameCore.scene_manager import SceneManager
from GameCore.screens.main_screen import MainScreen
from GameCore.screens.settings_screen import SettingsScreen
from GameCore.screens.test_scene import TestScene
from GameCore.screens.together_screen import TogetherScreen
from GameCore.screens.transition import LoadingTransition
from GameCore.screens.worlds_screen import WorldsScreen

_LOG = LogManager.get()


class MainMenu:
    def __init__(self, root: Path, video_enabled: bool = True, settings: Optional[Settings] = None) -> None:
        self._root = Path(root)
        self._settings = settings or Settings.load(self._root)
        self._video_enabled = video_enabled
        self._video: Optional[VideoPlayer] = None
        self._font: Optional[Font] = None
        self._preview: Optional[CharacterPreview] = None
        self._quit = False
        self._transition: Optional[LoadingTransition] = None
        self._pending_world = ""

        self._screens = {
            "main": MainScreen(self._root),
            "settings": SettingsScreen(self._root, self._settings),
            "worlds": WorldsScreen(self._root),
            "together": TogetherScreen(),
        }
        self._scene_manager = SceneManager()
        self._scene_manager.register("test", TestScene(self._root))
        self._current_key = "main"
        self._current = self._screens["main"]

    def load(self) -> None:
        font_path = self._root / "assets" / "fonts" / "ChakraPetch-SemiBold.ttf"
        if font_path.is_file():
            try:
                self._font = Font(str(font_path), base_size=64)
                self._font.load()
                ui.set_font(self._font)
            except Exception as exc:
                _LOG.warning("font yuklenemedi: %s", exc)
                self._font = None
                ui.set_font(None)

        for screen in self._screens.values():
            screen.load()

        self._preview = CharacterPreview(self._root)
        try:
            if not self._preview.load():
                self._preview = None
        except Exception as exc:
            _LOG.warning("karakter on izlemesi yuklenemedi: %s", exc)
            self._preview = None
        video_path = self._root / "assets" / "menu_bg.mp4"
        if self._video_enabled and video_path.is_file():
            try:
                self._video = VideoPlayer(str(video_path), target_height=720, loop=True)
                self._video.load()
            except Exception as exc:
                _LOG.warning("video arka plan yuklenemedi: %s", exc)
                self._video = None
        _LOG.info("MainMenu yuklendi (video=%s)", self._video is not None)

    def unload(self) -> None:
        if self._video is not None:
            self._video.unload()
            self._video = None
        self._scene_manager.unload_all()
        for screen in self._screens.values():
            screen.unload()
        if self._preview is not None:
            self._preview.unload()
            self._preview = None
        ui.set_font(None)
        if self._font is not None:
            self._font.unload()
            self._font = None
        _LOG.info("MainMenu kaldirildi")

    def should_quit(self) -> bool:
        return self._quit

    def update(self) -> None:
        if self._video is not None:
            self._video.update()

        if self._current_key == "game":
            self._scene_manager.update()
            if self._scene_manager.poll_action() == "back":
                self._go("main")
            return

        if self._transition is not None:
            self._transition.update()
            if self._transition.done:
                self._transition = None
                self._start_game(self._pending_world)
            return

        self._current.update()
        action = self._current.poll_action()
        if action is None:
            return

        if isinstance(action, tuple):
            if action[0] == "create":
                self._start_create(action[1])
            elif action[0] == "play":
                self._start_game(action[1])
            return

        if action == "quit":
            self._quit = True
        elif action == "back":
            self._go("main")
        elif action in self._screens:
            self._go(action)

    def draw(self) -> None:
        if self._current_key == "game":
            self._scene_manager.draw()
            return

        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()

        if self._video is not None and self._settings.video_background:
            self._video.draw_cover(width, height)
        else:
            rl.clear_background(rl.Color(9, 11, 15, 255))
        rl.draw_rectangle(0, 0, width, height, rl.Color(6, 8, 12, 110))

        if self._current_key == "main" and self._preview is not None:
            preview_rect = rl.Rectangle(
                width * 0.56, height * 0.06, width * 0.38, height * 0.86
            )
            self._preview.draw(preview_rect, rl.get_time())

        self._current.draw()
        if self._transition is not None:
            self._transition.draw()

    def _start_game(self, name: str) -> None:
        self._pending_world = name
        self._scene_manager.switch("test", world_name=name)
        self._current_key = "game"
        _LOG.info("oyun basladi: %s", name)

    def _start_create(self, name: str) -> None:
        rl = require()
        worlds = self._screens["worlds"]
        if not worlds.create_world(name):
            return
        self._pending_world = name
        rect = worlds.create_button_rect(rl.get_screen_width(), rl.get_screen_height())
        self._transition = LoadingTransition(rect, name)
        self._transition.begin()
        _LOG.info("dunya olusturma gecisi basladi: %s", name)

    def _go(self, key: str) -> None:
        self._current_key = key
        self._current = self._screens[key]
        self._current.on_enter()


