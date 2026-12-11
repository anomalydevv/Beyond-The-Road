"""GLSL shader sarmalayıcısı (yükleme, mod, uniform, kaldırma)."""

from __future__ import annotations

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class Shader:
    def __init__(self, vertex_code: str, fragment_code: str) -> None:
        self._vertex_code = vertex_code
        self._fragment_code = fragment_code
        self._shader = None
        self._locations = {}
        _LOG.debug("Shader.__init__")

    def load(self) -> None:
        rl = require()
        _LOG.info("Shader.load")
        shader = rl.load_shader_from_memory(self._vertex_code, self._fragment_code)
        if not rl.is_shader_valid(shader):
            raise RuntimeError("shader derlenemedi (GLSL hatasi)")
        self._shader = shader
        self._locations.clear()

    def begin(self) -> None:
        self._require_loaded()
        _LOG.debug("Shader.begin")
        require().begin_shader_mode(self._shader)

    def end(self) -> None:
        _LOG.debug("Shader.end")
        require().end_shader_mode()

    def set_float(self, name: str, value: float) -> None:
        rl = require()
        _LOG.debug("Shader.set_float(%s, %s)", name, value)
        pointer = rl.ffi.new("float *", float(value))
        rl.set_shader_value(
            self._shader, self._location(name), pointer, rl.SHADER_UNIFORM_FLOAT
        )

    def set_vec2(self, name: str, x: float, y: float) -> None:
        rl = require()
        _LOG.debug("Shader.set_vec2(%s, %s, %s)", name, x, y)
        rl.set_shader_value(
            self._shader, self._location(name), rl.Vector2(float(x), float(y)), rl.SHADER_UNIFORM_VEC2
        )

    def set_vec3(self, name: str, x: float, y: float, z: float) -> None:
        rl = require()
        _LOG.debug("Shader.set_vec3(%s)", name)
        rl.set_shader_value(
            self._shader,
            self._location(name),
            rl.Vector3(float(x), float(y), float(z)),
            rl.SHADER_UNIFORM_VEC3,
        )

    def set_vec4(self, name: str, x: float, y: float, z: float, w: float) -> None:
        rl = require()
        _LOG.debug("Shader.set_vec4(%s)", name)
        rl.set_shader_value(
            self._shader,
            self._location(name),
            rl.Vector4(float(x), float(y), float(z), float(w)),
            rl.SHADER_UNIFORM_VEC4,
        )

    def unload(self) -> None:
        if self._shader is None:
            return
        _LOG.info("Shader.unload")
        require().unload_shader(self._shader)
        self._shader = None
        self._locations.clear()

    def _location(self, name: str) -> int:
        if name not in self._locations:
            self._locations[name] = require().get_shader_location(self._shader, name)
        return self._locations[name]

    def _require_loaded(self) -> None:
        if self._shader is None:
            raise RuntimeError("shader yuklenmedi; once load() cagirin")

    @property
    def raw(self):
        self._require_loaded()
        return self._shader
