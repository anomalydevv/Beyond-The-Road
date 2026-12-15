"""Dunya icin deterministik tam sayi karistirici.

Python'un `hash()` fonksiyonu oturumlar arasinda degisebilir; dunya seed'i
oyun her acildiginda ayni kaktus/direk/yol duzenini vermelidir. Buradaki
splitmix64 benzeri karistirici yalnizca tam sayi aritmetigi kullanir ve
her platformda ayni sonucu uretir.
"""

from __future__ import annotations

_MASK = (1 << 64) - 1


def mix64(*values: int) -> int:
    """Girdi degerlerini tek bir 64-bit hash'e karistirir (deterministik)."""
    h = 0x9E3779B97F4A7C15
    for value in values:
        h = (h ^ (int(value) & _MASK)) & _MASK
        h = (h * 0xBF58476D1CE4E5B9) & _MASK
        h ^= h >> 30
        h = (h * 0x94D049BB133111EB) & _MASK
        h ^= h >> 27
    return h & _MASK


def unit(seed: int, *values: int) -> float:
    """[0, 1) araliginda deterministik deger dondurur."""
    return (mix64(seed, *values) >> 11) * (1.0 / (1 << 53))


def signed(seed: int, *values: int) -> float:
    """[-1, 1) araliginda deterministik deger dondurur."""
    return unit(seed, *values) * 2.0 - 1.0
