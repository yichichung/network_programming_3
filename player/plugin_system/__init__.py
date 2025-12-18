"""
Plugin System for Lobby Client

Provides extensibility through plugins without affecting core functionality.
"""

from .base_plugin import BasePlugin, PluginManifest
from .plugin_loader import PluginLoader

__all__ = ['BasePlugin', 'PluginManifest', 'PluginLoader']
