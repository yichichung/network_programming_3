"""
Base Plugin System for Lobby Client

This module defines the plugin interface and lifecycle management.
"""

import json
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class BasePlugin(ABC):
    """
    Base class for all plugins.

    Plugins must implement the lifecycle methods to integrate with the system.
    """

    def __init__(self, plugin_info: Dict[str, Any]):
        """
        Initialize plugin with metadata.

        Args:
            plugin_info: Dict containing id, name, description, version, min_core_version
        """
        self.id = plugin_info.get('id', '')
        self.name = plugin_info.get('name', 'Unknown Plugin')
        self.description = plugin_info.get('description', '')
        self.version = plugin_info.get('version', '1.0.0')
        self.min_core_version = plugin_info.get('min_core_version', '1.0.0')
        self.enabled = False

    @abstractmethod
    def on_install(self) -> bool:
        """
        Called when plugin is first installed.

        Returns:
            True if installation successful, False otherwise
        """
        pass

    @abstractmethod
    def on_load(self) -> bool:
        """
        Called when plugin is loaded/enabled.

        Returns:
            True if load successful, False otherwise
        """
        pass

    @abstractmethod
    def on_unload(self) -> bool:
        """
        Called when plugin is disabled.

        Returns:
            True if unload successful, False otherwise
        """
        pass

    @abstractmethod
    def on_uninstall(self) -> bool:
        """
        Called when plugin is completely removed.

        Returns:
            True if uninstall successful, False otherwise
        """
        pass

    def get_info(self) -> Dict[str, Any]:
        """Get plugin metadata."""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'version': self.version,
            'min_core_version': self.min_core_version,
            'enabled': self.enabled
        }

    # ==================== Event Hooks (Optional - Override as needed) ====================

    def on_room_enter(self, room_id: int, game_name: str, **kwargs) -> None:
        """
        Called when player enters a room.

        Args:
            room_id: ID of the room
            game_name: Name of the game
            **kwargs: Additional context
        """
        pass

    def on_room_exit(self, room_id: int, **kwargs) -> None:
        """
        Called when player exits a room.

        Args:
            room_id: ID of the room
            **kwargs: Additional context
        """
        pass

    def on_room_update(self, room_data: Dict[str, Any], **kwargs) -> None:
        """
        Called when room state updates (players join/leave).

        Args:
            room_data: Current room state
            **kwargs: Additional context
        """
        pass

    def on_room_input(self, user_input: str, room_id: int, **kwargs) -> Optional[str]:
        """
        Called when user provides input in room.

        Args:
            user_input: What the user typed
            room_id: Current room ID
            **kwargs: Additional context

        Returns:
            Modified input string, or None to suppress it
        """
        return user_input

    def render_room_ui(self, room_data: Dict[str, Any], **kwargs) -> Optional[str]:
        """
        Called to render additional UI in room screen.

        Args:
            room_data: Current room state
            **kwargs: Additional context

        Returns:
            String to display, or None for no output
        """
        return None

    def on_game_start(self, game_name: str, room_id: int, **kwargs) -> None:
        """
        Called when game is about to start.

        Args:
            game_name: Name of the game starting
            room_id: Room ID
            **kwargs: Additional context
        """
        pass

    def on_game_end(self, game_name: str, **kwargs) -> None:
        """
        Called when game ends.

        Args:
            game_name: Name of the game that ended
            **kwargs: Additional context
        """
        pass

    def on_plugin_message(self, plugin_id: str, data: Dict[str, Any], room_id: int, **kwargs) -> None:
        """
        Called when a plugin message is received from the server.

        Args:
            plugin_id: ID of the plugin that sent the message
            data: Message data
            room_id: Room ID
            **kwargs: Additional context
        """
        pass


class PluginManifest:
    """Manages the plugin manifest file that tracks installed plugins."""

    def __init__(self, manifest_path: str):
        self.manifest_path = manifest_path
        self.plugins = {}
        self.load()

    def load(self):
        """Load manifest from file."""
        try:
            with open(self.manifest_path, 'r') as f:
                data = json.load(f)
                self.plugins = data.get('plugins', {})
        except FileNotFoundError:
            # Create new manifest
            self.plugins = {}
            self.save()
        except Exception as e:
            print(f"[Plugin] Error loading manifest: {e}")
            self.plugins = {}

    def save(self):
        """Save manifest to file."""
        try:
            # Ensure directory exists
            import os
            manifest_dir = os.path.dirname(self.manifest_path)
            if manifest_dir:
                os.makedirs(manifest_dir, exist_ok=True)

            with open(self.manifest_path, 'w') as f:
                json.dump({'plugins': self.plugins}, f, indent=2)
        except Exception as e:
            print(f"[Plugin] Error saving manifest: {e}")

    def add_plugin(self, plugin_id: str, plugin_info: Dict[str, Any]):
        """Add or update plugin in manifest."""
        self.plugins[plugin_id] = plugin_info
        self.save()

    def remove_plugin(self, plugin_id: str):
        """Remove plugin from manifest."""
        if plugin_id in self.plugins:
            del self.plugins[plugin_id]
            self.save()

    def get_plugin(self, plugin_id: str) -> Optional[Dict[str, Any]]:
        """Get plugin info from manifest."""
        return self.plugins.get(plugin_id)

    def list_plugins(self) -> Dict[str, Dict[str, Any]]:
        """List all plugins in manifest."""
        return self.plugins.copy()
